#!/usr/bin/env python3
"""Acceptance check for the swarm experiment (SPEC.md, "Acceptance").

Copies the project's src/ into a fresh directory, gives every voswarm process a directory of its own with a
data/ folder, starts the tracker (port 18480), and plays peers of its own (ports 18481 to 18489) against voswarm
peers through the steps below: make, the tracker API, a voswarm seeder, a voswarm getter, rarest first, a lying
peer, a stalled peer, a kill -9 and a restart, a swarm whose only seeder uploads each piece once, and a load step.
Then it checks the project itself: `vo check` clean, `vo fmt --check`, `vo test` (at least 10 tests of its own,
3 of them properties), and main's grant.

  python3 docs/acceptance/check.py [PROJECT_DIR]   (default: the directory above docs/)

VO selects the vo binary (default: `vo` on PATH). Exit 0 when every step passes.
"""
import glob
import hashlib
import http.client
import json
import os
import random
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(HERE))
VO = os.environ.get("VO", "vo")
TRACKER = 18480
ANNOUNCE_MS = 500
TIMEOUT_MS = 1500
ENV = dict(os.environ, SWARM_ANNOUNCE_MS=str(ANNOUNCE_MS), SWARM_REQUEST_TIMEOUT_MS=str(TIMEOUT_MS))
HELLO, BITFIELD, HAVE, REQUEST, PIECE, BUSY = range(6)

fails = 0
steps = 0
TMP = ""
procs = []


def report(ok, what, detail=""):
    global fails, steps
    steps += 1
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1
        if detail:
            print("  " + str(detail).strip().replace("\n", "\n  "), flush=True)
    return ok


def wait_until(pred, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.05)
    return pred()


# ---------------------------------------------------------------- files and swarms

def content(seed, size):
    return random.Random(seed).randbytes(size)


def manifest(name, data, ps):
    pieces = [hashlib.sha256(data[i:i + ps]).hexdigest() for i in range(0, len(data), ps)]
    return {"name": name, "size": len(data), "piece_size": ps, "pieces": pieces,
            "tracker": f"http://127.0.0.1:{TRACKER}",
            "id": hashlib.sha256(b"".join(bytes.fromhex(h) for h in pieces)).hexdigest()}


class Swarm:
    def __init__(self, name, seed, size, ps=16384):
        self.name, self.data = name, content(seed, size)
        self.m = manifest(name, self.data, ps)
        self.id, self.ps, self.n = self.m["id"], ps, len(self.m["pieces"])
        self.idb = bytes.fromhex(self.id)

    def piece(self, i):
        return self.data[i * self.ps:(i + 1) * self.ps]

    def place(self, label, with_file=False):
        """A fresh directory with data/NAME.swarm (and data/NAME when with_file)."""
        d = os.path.join(TMP, label)
        os.makedirs(os.path.join(d, "data"))
        with open(os.path.join(d, "data", self.name + ".swarm"), "w") as f:
            json.dump(self.m, f)
        if with_file:
            with open(os.path.join(d, "data", self.name), "wb") as f:
                f.write(self.data)
        return d

    def got(self, d):
        try:
            return open(os.path.join(d, "data", self.name), "rb").read() == self.data
        except OSError:
            return False


def bitfield(n, has):
    b = bytearray((n + 7) // 8)
    for i in has:
        b[i // 8] |= 0x80 >> (i % 8)
    return bytes(b)


def bits(n, b):
    return {i for i in range(n) if b[i // 8] & (0x80 >> (i % 8))}


# ---------------------------------------------------------------- voswarm processes

class Proc:
    def __init__(self, cwd, args, env=None):
        self.cwd, self.args, self.log = cwd, args, os.path.join(cwd, "out.log")
        self.proc = None
        self.env = env or ENV

    def start(self):
        out = open(self.log, "ab")
        self.proc = subprocess.Popen([VO, "run", os.path.join(TMP, "src", "main.vo"), "--"] + self.args,
                                     cwd=self.cwd, env=self.env, stdout=out, stderr=out, start_new_session=True)
        procs.append(self)
        return self

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def pids(self):
        kids = {}
        for stat in glob.glob("/proc/[0-9]*/stat"):
            try:
                fields = open(stat).read().rsplit(")", 1)[1].split()
                kids.setdefault(int(fields[1]), []).append(int(stat.split("/")[2]))
            except (OSError, IndexError, ValueError):
                pass
        todo, seen = [self.proc.pid], []
        while todo:
            p = todo.pop()
            seen.append(p)
            todo.extend(kids.get(p, []))
        return seen

    def pss_kb(self):
        total = 0
        for p in self.pids():
            try:
                m = re.search(r"Pss:\s+(\d+)", open(f"/proc/{p}/smaps_rollup").read())
                total += int(m.group(1)) if m else 0
            except OSError:
                pass
        return total

    def kill9(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if self.proc:
            self.proc.wait()

    def term(self, seconds):
        """SIGTERM; the exit status, or None if still running after seconds (then it is killed)."""
        self.proc.send_signal(signal.SIGTERM)
        try:
            return self.proc.wait(seconds)
        except subprocess.TimeoutExpired:
            self.kill9()
            return None

    def tail(self):
        try:
            return open(self.log, encoding="utf-8", errors="replace").read()[-1500:]
        except OSError:
            return ""


def cli(cwd, args, env=None):
    """(exit status, stdout, stderr) of a run that must end by itself."""
    p = subprocess.Popen([VO, "run", os.path.join(TMP, "src", "main.vo"), "--"] + args, cwd=cwd,
                         env=env or ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        out, err = p.communicate(timeout=60)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, err = p.communicate()
        return "still running after 60 s", out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
    return p.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


# ---------------------------------------------------------------- the tracker over HTTP

def call(method, path, body=None, timeout=5):
    try:
        c = http.client.HTTPConnection("127.0.0.1", TRACKER, timeout=timeout)
        data = body if isinstance(body, bytes) else (json.dumps(body).encode() if body is not None else None)
        c.request(method, path, data, {"Content-Type": "application/json"} if data is not None else {})
        r = c.getresponse()
        raw = r.read()
        try:
            return r.status, json.loads(raw) if raw else None
        except ValueError:
            return r.status, raw
    except OSError as e:
        return 0, str(e)


def listed(sid):
    """{port: left} of the swarm's peers at the tracker."""
    status, body = call("GET", f"/swarms/{sid}")
    try:
        return {p["port"]: p["left"] for p in body["peers"]} if status == 200 else {}
    except (TypeError, KeyError):
        return {}


def ours(port):
    return 18480 <= port <= 18490


def new_peer(sid, known, seconds=60):
    """The port of a voswarm peer that shows up at the tracker for sid, not in known; None if none came."""
    found = []

    def look():
        found[:] = [p for p in listed(sid) if p not in known and not ours(p)]
        return bool(found)
    return found[0] if wait_until(look, seconds) else None


# ---------------------------------------------------------------- the wire

def frame(kind, payload=b""):
    return struct.pack(">IB", 1 + len(payload), kind) + payload


def u32(i):
    return struct.pack(">I", i)


def recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


def recv_frame(sock, limit=2 ** 21):
    """(kind, payload); None when the other side closed; raises socket.timeout."""
    head = recv_exact(sock, 4)
    if head is None:
        return None
    (n,) = struct.unpack(">I", head)
    if n < 1 or n > limit:
        return ("bad frame", n)
    body = recv_exact(sock, n)
    return None if body is None else (body[0], body[1:])


def closes(sock, seconds):
    """Whether the other side closes sock within seconds (frames before that are read and dropped)."""
    sock.settimeout(0.2)
    end = time.time() + seconds
    while time.time() < end:
        try:
            if recv_frame(sock) is None:
                return True
        except socket.timeout:
            pass
        except OSError:
            return True
    return False


class Link:
    """One connection of a check peer: what the other side sent, and when."""

    def __init__(self, sock, incoming):
        self.sock, self.incoming = sock, incoming
        self.hello = None
        self.bitfield = None
        self.first = None          # kind of the first frame, and of the second
        self.second = None
        self.requests, self.haves, self.sent = [], [], []
        self.outstanding = self.max_outstanding = 0
        self.closed_at = None
        self.errors = []
        self.wlock = threading.Lock()
        self.queue, self.cv = [], threading.Condition()

    def send(self, kind, payload=b""):
        with self.wlock:
            self.sock.sendall(frame(kind, payload))


class CheckPeer:
    """A peer played by the check, on a fixed port. mode says how it answers a REQUEST: honest (after delay
    seconds), liar (a piece with one byte changed), stall (never), once (each piece at most once in all; BUSY
    for the rest)."""

    def __init__(self, swarm, port, has=None, mode="honest", delay=0.0):
        self.s, self.port, self.mode, self.delay = swarm, port, mode, delay
        self.has = set(range(swarm.n)) if has is None else set(has)
        self.links, self.lock = [], threading.Lock()
        self.served, self.uploaded = set(), 0
        self.lsock = None
        self.stopped = False

    def listen(self):
        self.lsock = socket.socket()
        self.lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.lsock.bind(("127.0.0.1", self.port))
        self.lsock.listen(64)

        def loop():
            while not self.stopped:
                try:
                    s, _ = self.lsock.accept()
                except OSError:
                    return
                self.run(s, True)
        threading.Thread(target=loop, daemon=True).start()
        return self

    def announce(self):
        def loop():
            while not self.stopped:
                call("POST", "/announce", {"swarm": self.s.id, "port": self.port, "left": 0})
                time.sleep(ANNOUNCE_MS / 1000 * 0.6)
        threading.Thread(target=loop, daemon=True).start()
        return self

    def dial(self, port):
        s = socket.create_connection(("127.0.0.1", port), timeout=5)
        return self.run(s, False)

    def run(self, sock, incoming):
        link = Link(sock, incoming)
        with self.lock:
            self.links.append(link)
        sock.settimeout(None)
        try:
            link.send(HELLO, self.s.idb + struct.pack(">H", self.port))
            link.send(BITFIELD, bitfield(self.s.n, self.has))
        except OSError:
            pass
        threading.Thread(target=self.reader, args=(link,), daemon=True).start()
        threading.Thread(target=self.answerer, args=(link,), daemon=True).start()
        return link

    def reader(self, link):
        try:
            while True:
                f = recv_frame(link.sock, 5 + self.s.ps)
                if f is None:
                    break
                kind, p = f
                now = time.time()
                if link.first is None:
                    link.first = kind
                elif link.second is None:
                    link.second = kind
                if kind == HELLO and len(p) == 34:
                    link.hello = (p[:32], struct.unpack(">H", p[32:])[0])
                elif kind == BITFIELD:
                    link.bitfield = p
                elif kind == HAVE and len(p) == 4:
                    link.haves.append((now, struct.unpack(">I", p)[0]))
                elif kind == REQUEST and len(p) == 4:
                    i = struct.unpack(">I", p)[0]
                    link.requests.append((now, i))
                    with link.cv:
                        link.outstanding += 1
                        link.max_outstanding = max(link.max_outstanding, link.outstanding)
                        link.queue.append(i)
                        link.cv.notify()
                else:
                    link.errors.append(f"unexpected frame {kind!r} of {len(p) if isinstance(p, bytes) else p} bytes")
        except OSError:
            pass
        link.closed_at = time.time()
        with link.cv:
            link.cv.notify()

    def answerer(self, link):
        while True:
            with link.cv:
                while not link.queue and link.closed_at is None:
                    link.cv.wait()
                if not link.queue:
                    return
                i = link.queue.pop(0)
            if self.mode == "stall":
                continue
            if i not in self.has:
                link.errors.append(f"REQUEST for piece {i}, which this peer does not have")
                continue
            if self.delay:
                time.sleep(self.delay)
            data = self.s.piece(i)
            kind = PIECE
            with self.lock:
                if self.mode == "once":
                    if i in self.served:
                        kind = BUSY
                    self.served.add(i)
                if kind == PIECE:
                    self.uploaded += len(data)
            if self.mode == "liar":
                data = bytes([data[0] ^ 0xFF]) + data[1:]
            try:
                link.send(kind, u32(i) + (data if kind == PIECE else b""))
                link.sent.append((time.time(), i))
            except OSError:
                return
            with link.cv:
                link.outstanding -= 1

    def stop(self):
        self.stopped = True
        if self.lsock:
            try:
                self.lsock.shutdown(socket.SHUT_RDWR)  # wakes the accept, which close alone does not
            except OSError:
                pass
            self.lsock.close()
        with self.lock:
            for link in self.links:
                try:
                    link.sock.shutdown(socket.SHUT_RDWR)
                    link.sock.close()
                except OSError:
                    pass
        call("POST", "/announce", {"swarm": self.s.id, "port": self.port, "left": 0, "stopped": True})

    def errors(self):
        return [e for link in self.links for e in link.errors]


def leech(s, port, label=18490):
    """Fetches every piece from a voswarm seeder: (problems, the frames' first kinds)."""
    problems = []
    sock = socket.create_connection(("127.0.0.1", port), timeout=10)
    sock.sendall(frame(HELLO, s.idb + struct.pack(">H", label)) + frame(BITFIELD, bitfield(s.n, [])))
    hello, bf = recv_frame(sock), recv_frame(sock)
    if not hello or hello[0] != HELLO or len(hello[1]) != 34 or hello[1][:32] != s.idb:
        problems.append(f"first frame not a HELLO with the swarm id: {hello!r:.120}")
    elif struct.unpack(">H", hello[1][32:])[0] != port:
        problems.append(f"HELLO port {struct.unpack('>H', hello[1][32:])[0]}, listening on {port}")
    if not bf or bf[0] != BITFIELD or bf[1] != bitfield(s.n, range(s.n)):
        problems.append(f"second frame not a BITFIELD with every piece: {bf!r:.120}")
    asked, wrong = [], 0
    for i in range(s.n):
        sock.sendall(frame(REQUEST, u32(i)))
        asked.append(i)
        while len(asked) >= 4 or (i == s.n - 1 and asked):
            f = recv_frame(sock, 5 + s.ps)
            if f is None:
                problems.append("closed while answering requests")
                return problems
            if f[0] == HAVE:
                continue
            if f[0] != PIECE or f[1][:4] != u32(asked[0]) or f[1][4:] != s.piece(asked[0]):
                wrong += 1
            asked.pop(0)
    if wrong:
        problems.append(f"{wrong} of {s.n} answers not the requested piece, in order")
    sock.close()
    return problems


# ---------------------------------------------------------------- the steps

def step_cli():
    d = os.path.join(TMP, "make")
    os.makedirs(os.path.join(d, "data"))
    data = content(1, 300000)
    open(os.path.join(d, "data", "a.bin"), "wb").write(data)
    open(os.path.join(d, "data", "empty.bin"), "wb").close()
    for args in ([], ["frobnicate"], ["make"], ["peer"]):
        r = cli(d, args)
        report(r[0] == 2 and "usage:" in r[2], f"voswarm {' '.join(args) or '(no command)'}: usage",
               f"exit {r[0]}, stderr {r[2][:300]!r}")
    r = cli(d, ["make", "a.bin", "16384"])
    want = manifest("a.bin", data, 16384)
    try:
        got = json.load(open(os.path.join(d, "data", "a.bin.swarm")))
    except (OSError, ValueError) as e:
        got = str(e)
    report(r[0] == 0 and got == want and r[1].strip() == want["id"],
           "make a.bin 16384: the swarm file, and the id on stdout",
           f"exit {r[0]}, stdout {r[1][:100]!r}, stderr {r[2][:200]!r}\ngot {str(got)[:300]}\nwant {str(want)[:300]}")
    r = cli(d, ["make", "a.bin"])
    try:
        got = json.load(open(os.path.join(d, "data", "a.bin.swarm")))
    except (OSError, ValueError) as e:
        got = str(e)
    report(r[0] == 0 and got == manifest("a.bin", data, 262144), "make a.bin: 262144-byte pieces, a short last one",
           f"exit {r[0]}, stderr {r[2][:200]!r}, got {str(got)[:300]}")
    for args, what in ((["make", "a.bin", "1000"], "a piece size that is not a power of two"),
                       (["make", "a.bin", "8192"], "a piece size below 16384"),
                       (["make", "a.bin", "big"], "a piece size that is not a number"),
                       (["make", "missing.bin"], "a missing file"),
                       (["make", "empty.bin"], "an empty file"),
                       (["make", "../a.bin"], "a name with a slash"),
                       (["make", ".hidden"], "a name starting with a dot")):
        r = cli(d, args)
        report(r[0] == 1 and r[2].startswith("error: "), f"make: {what} is an error",
               f"exit {r[0]}, stderr {r[2][:300]!r}")
    for setting in ("SWARM_REQUEST_TIMEOUT_MS", "SWARM_ANNOUNCE_MS"):
        cmd = ["peer", "a.bin"] if setting == "SWARM_REQUEST_TIMEOUT_MS" else ["tracker"]
        for bad in ("soon", "0", "-5"):
            r = cli(d, cmd, dict(ENV, **{setting: bad}))
            report(r[0] == 1 and r[2].startswith(f"error: {setting}: must be a positive integer"),
                   f"{' '.join(cmd)} with {setting}={bad}", f"exit {r[0]}, stderr {r[2][:300]!r}")
    m = manifest("a.bin", data, 16384)
    for change, what in (({"id": "0" * 64}, "the wrong id"), ({"size": 400000}, "a size that does not fit the pieces"),
                         ({"name": "b.bin"}, "another name")):
        open(os.path.join(d, "data", "a.bin.swarm"), "w").write(json.dumps(dict(m, **change)))
        r = cli(d, ["peer", "a.bin"])
        report(r[0] == 1 and r[2].startswith("error: "), f"peer: a swarm file with {what} is an error",
               f"exit {r[0]}, stderr {r[2][:300]!r}")
    os.remove(os.path.join(d, "data", "a.bin.swarm"))
    r = cli(d, ["peer", "a.bin"])
    report(r[0] == 1 and r[2].startswith("error: "), "peer: a missing swarm file is an error",
           f"exit {r[0]}, stderr {r[2][:300]!r}")


def step_tracker():
    sid, other = hashlib.sha256(b"t1").hexdigest(), hashlib.sha256(b"t2").hexdigest()
    bad = (b"{", "not JSON"), ({"port": 18481, "left": 0}, "no swarm"), ({"swarm": sid, "left": 0}, "no port"), \
          ({"swarm": sid, "port": 18481}, "no left"), ({"swarm": sid, "port": "18481", "left": 0}, "a port that is text"), \
          ([1, 2], "not an object")
    for body, what in bad:
        st, _ = call("POST", "/announce", body)
        report(st == 400, f"announce with {what}: 400", f"status {st}")
    for body, what in (({"swarm": "ABC", "port": 18481, "left": 0}, "a bad swarm id"),
                       ({"swarm": sid.upper(), "port": 18481, "left": 0}, "an uppercase swarm id"),
                       ({"swarm": sid, "port": 0, "left": 0}, "port 0"),
                       ({"swarm": sid, "port": 65536, "left": 0}, "port 65536"),
                       ({"swarm": sid, "port": 18481, "left": -1}, "a negative left")):
        st, _ = call("POST", "/announce", body)
        report(st == 422, f"announce with {what}: 422", f"status {st}")
    st, a = call("POST", "/announce", {"swarm": sid, "port": 18481, "left": 100})
    report(st == 200 and a == {"interval_ms": ANNOUNCE_MS, "peers": []}, "the first announce: no peers, the interval",
           f"{st} {a}")
    st, b = call("POST", "/announce", {"swarm": sid, "port": 18482, "left": 0})
    report(st == 200 and b == {"interval_ms": ANNOUNCE_MS, "peers": [{"port": 18481, "left": 100}]},
           "the second peer gets the first", f"{st} {b}")
    call("POST", "/announce", {"swarm": other, "port": 18483, "left": 5})
    st, a = call("POST", "/announce", {"swarm": sid, "port": 18481, "left": 50})
    report(st == 200 and a == {"interval_ms": ANNOUNCE_MS, "peers": [{"port": 18482, "left": 0}]},
           "a peer gets the others of its swarm, never itself", f"{st} {a}")
    st, g = call("GET", f"/swarms/{sid}")
    report(st == 200 and g == {"peers": [{"port": 18481, "left": 50}, {"port": 18482, "left": 0}]},
           "GET /swarms/ID: every peer, by port", f"{st} {g}")
    st, _ = call("POST", "/announce", {"swarm": sid, "port": 18482, "left": 0, "stopped": True})
    report(st == 200 and listed(sid) == {18481: 50}, "stopped: the peer is gone", f"{st} {listed(sid)}")
    st, g = call("GET", f"/swarms/{hashlib.sha256(b'none').hexdigest()}")
    report(st == 200 and g == {"peers": []}, "GET /swarms/ID of an unknown swarm: no peers", f"{st} {g}")
    t = time.time()
    gone = wait_until(lambda: not listed(sid), 3 * ANNOUNCE_MS / 1000 + 1.5)
    report(gone and time.time() - t >= 3 * ANNOUNCE_MS / 1000 - 0.6,
           f"a peer that stops announcing is gone after 3 intervals ({time.time() - t:.1f} s)", listed(sid))
    st, _ = call("GET", "/nothing")
    report(st == 404, "an unknown path: 404", f"status {st}")


def step_seeder():
    """A voswarm peer with the whole file serves it; with a corrupted piece it does not offer that piece."""
    s = Swarm("bad.bin", 2, 65 * 16384 - 999)
    d = s.place("seed-bad", with_file=True)
    path = os.path.join(d, "data", s.name)
    raw = bytearray(open(path, "rb").read())
    raw[3 * 16384 + 17] ^= 0xFF
    open(path, "wb").write(raw)
    p = Proc(d, ["peer", s.name]).start()
    port = new_peer(s.id, set())
    if report(port is not None, "a peer with a corrupted piece announces itself", p.tail()):
        report(wait_until(lambda: listed(s.id).get(port) == 16384, 3),
               "... with left = the size of that piece", listed(s.id))
        sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        sock.sendall(frame(HELLO, s.idb + struct.pack(">H", 18490)) + frame(BITFIELD, bitfield(s.n, [])))
        recv_frame(sock)
        bf = recv_frame(sock)
        report(bf is not None and bf[0] == BITFIELD and bf[1] == bitfield(s.n, set(range(s.n)) - {3}),
               "... and a BITFIELD without that piece", repr(bf)[:200])
        sock.close()
    p.kill9()

    s = Swarm("seed.bin", 3, 65 * 16384 - 1234)
    d = s.place("seed", with_file=True)
    p = Proc(d, ["peer", s.name]).start()
    port = new_peer(s.id, set())
    if not report(port is not None and listed(s.id).get(port) == 0, "a seeder announces itself with left 0",
                  p.tail()):
        p.kill9()
        return
    problems = leech(s, port)
    report(not problems, "a seeder: HELLO, a full BITFIELD, every piece answered in order", "\n".join(problems))
    t = threading.Thread(target=lambda: leech(s, port, 18491))
    t2 = threading.Thread(target=lambda: leech(s, port, 18492))
    t.start(), t2.start()
    problems = leech(s, port)
    t.join(30), t2.join(30)
    report(not problems, "a seeder serves three peers at once", "\n".join(problems))
    for what, frames in (("a HELLO with another swarm id", [frame(HELLO, bytes(32) + struct.pack(">H", 18490))]),
                         ("a REQUEST before the HELLO", [frame(REQUEST, u32(0))]),
                         ("a REQUEST for a piece past the last", [frame(HELLO, s.idb + struct.pack(">H", 18490)),
                                                                  frame(BITFIELD, bitfield(s.n, [])),
                                                                  frame(REQUEST, u32(s.n))]),
                         ("a frame of an unknown kind", [frame(HELLO, s.idb + struct.pack(">H", 18490)),
                                                         frame(BITFIELD, bitfield(s.n, [])), frame(9, b"x")]),
                         ("a frame longer than a piece allows", [frame(HELLO, s.idb + struct.pack(">H", 18490)),
                                                                 struct.pack(">I", 6 + s.ps)])):
        sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        sock.sendall(b"".join(frames))
        report(closes(sock, 3), f"a seeder closes a connection after {what}")
        sock.close()
    report(p.running(), "... and goes on serving", p.tail())
    report(not leech(s, port), "... a peer after them is served")
    st = p.term(5)
    report(st is not None, f"a seeder stops within 5 s of SIGTERM (exit status {st})", p.tail())


def step_getter():
    """A voswarm peer with only the swarm file downloads it from a check peer it finds at the tracker."""
    s = Swarm("get.bin", 4, 65 * 16384 - 4321)
    h = CheckPeer(s, 18481, delay=0.01).listen().announce()
    wait_until(lambda: 18481 in listed(s.id), 3)
    d = s.place("get")
    p = Proc(d, ["peer", s.name]).start()
    t = time.time()
    done = wait_until(lambda: s.got(d), 60)
    report(done, f"a getter downloads the file from a peer at the tracker ({time.time() - t:.1f} s from start)",
           p.tail())
    port = new_peer(s.id, {18481}, 5)
    links = [l for l in h.links if l.hello]
    link = links[0] if links else None
    report(link is not None and link.incoming and link.hello == (s.idb, port),
           "... it dialed the peer, with a HELLO naming its own listening port",
           f"links {[(l.incoming, l.hello and l.hello[1]) for l in h.links]}, tracker port {port}")
    if link:
        report(link.first == HELLO and link.second == BITFIELD and link.bitfield == bitfield(s.n, []),
               "... then an empty BITFIELD", f"{link.first} {link.second} {link.bitfield!r:.100}")
        report(link.max_outstanding <= 4 and link.max_outstanding >= 2,
               f"... at most 4 requests outstanding (at most {link.max_outstanding})")
        report(len({i for _, i in link.requests}) == len(link.requests),
               "... no piece requested twice", sorted(i for _, i in link.requests))
        report(wait_until(lambda: {i for _, i in link.haves} == set(range(s.n)), 2),
               "... a HAVE for every piece", sorted({i for _, i in link.haves}))
    report(not h.errors(), "... no protocol errors", h.errors())
    report(port is not None and wait_until(lambda: listed(s.id).get(port) == 0, 2 * ANNOUNCE_MS / 1000 + 1),
           "... announces left 0 once complete", listed(s.id))
    h.stop()
    report(p.running(), "... and goes on running as a seeder", p.tail())
    if port:
        report(not leech(s, port), "... and serves the file")
    p.kill9()


def step_rarest():
    """Pieces only one peer has are requested from it first."""
    s = Swarm("rare.bin", 5, 65 * 16384)
    d = s.place("rare")
    p = Proc(d, ["peer", s.name]).start()
    port = new_peer(s.id, set())
    if not report(port is not None, "a getter with no peers announces itself", p.tail()):
        return p.kill9()
    rare = set(range(s.n - 10, s.n))  # the last ones: a getter that asks in order would ask for them last
    b = CheckPeer(s, 18482, has=set(range(s.n)) - rare, delay=0.1)
    b.dial(port)
    time.sleep(0.5)
    a = CheckPeer(s, 18483, delay=0.05)
    la = a.dial(port)
    report(wait_until(lambda: len(la.requests) >= 10, 15), "the getter requests from the second peer", p.tail())
    first = [i for _, i in la.requests[:10]]
    report(set(first) == rare,
           f"rarest first: its first 10 requests to the peer that alone has pieces {min(rare)}-{max(rare)} "
           f"are for them", first)
    report(wait_until(lambda: s.got(d), 30), "... and it completes", p.tail())
    report(not a.errors() + b.errors(), "... no protocol errors", a.errors() + b.errors())
    a.stop(), b.stop()
    p.kill9()


def step_liar():
    """A peer whose pieces do not match the swarm file is dropped and never contacted again."""
    s = Swarm("liar.bin", 6, 65 * 16384 - 77)
    d = s.place("liar")
    p = Proc(d, ["peer", s.name]).start()
    port = new_peer(s.id, set())
    if not report(port is not None, "a getter announces itself", p.tail()):
        return p.kill9()
    liar = CheckPeer(s, 18484, mode="liar").listen()
    link = liar.dial(port)
    report(wait_until(lambda: link.sent, 10), "the getter requests from a lying peer", p.tail())
    sent = link.sent[0][0] if link.sent else time.time()
    report(wait_until(lambda: link.closed_at is not None, 3) and link.closed_at - sent < 2.5,
           "... and closes the connection after its first bad piece")
    link2 = liar.dial(port)
    report(wait_until(lambda: link2.closed_at is not None, 3) and not link2.requests,
           "... closes its next connection after the HELLO, with no request", link2.requests)
    liar.announce()
    before = len(liar.links)
    time.sleep(4 * ANNOUNCE_MS / 1000 + 0.5)
    report(len(liar.links) == before, "... and never dials it, though the tracker lists it",
           f"{len(liar.links) - before} connections from the getter")
    honest = CheckPeer(s, 18485)
    honest.dial(port)
    report(wait_until(lambda: s.got(d), 30), "... and completes from an honest peer, with the right bytes", p.tail())
    liar.stop(), honest.stop()
    p.kill9()


def step_stall():
    """A peer that never answers is given up after SWARM_REQUEST_TIMEOUT_MS."""
    s = Swarm("stall.bin", 7, 65 * 16384 - 5)
    d = s.place("stall")
    p = Proc(d, ["peer", s.name]).start()
    port = new_peer(s.id, set())
    if not report(port is not None, "a getter announces itself", p.tail()):
        return p.kill9()
    stall = CheckPeer(s, 18486, mode="stall")
    link = stall.dial(port)
    report(wait_until(lambda: link.requests, 10), "the getter requests from a peer that never answers", p.tail())
    first = link.requests[0][0] if link.requests else time.time()
    closed = wait_until(lambda: link.closed_at is not None, TIMEOUT_MS / 1000 + 3)
    report(closed and TIMEOUT_MS / 1000 - 0.3 <= link.closed_at - first,
           f"... and closes it after the request timeout "
           f"({(link.closed_at or time.time()) - first:.1f} s after the first request, the timeout {TIMEOUT_MS / 1000} s)")
    report(link.max_outstanding <= 4, f"... with at most 4 requests outstanding ({link.max_outstanding})")
    honest = CheckPeer(s, 18487)
    honest.dial(port)
    report(wait_until(lambda: s.got(d), 30), "... and completes from another peer", p.tail())
    stall.stop(), honest.stop()
    p.kill9()


def step_resume():
    """After a kill -9 a peer keeps the pieces it announced, and asks for none of them again."""
    s = Swarm("resume.bin", 8, 65 * 16384 - 3)
    w = CheckPeer(s, 18488, delay=0.05).listen().announce()
    wait_until(lambda: 18488 in listed(s.id), 3)
    d = s.place("resume")
    p = Proc(d, ["peer", s.name]).start()
    report(wait_until(lambda: sum(len(l.haves) for l in w.links) >= 20, 60), "a getter is under way", p.tail())
    p.kill9()
    had = {i for l in w.links for _, i in l.haves}
    links = len(w.links)
    p2 = Proc(d, ["peer", s.name]).start()
    report(wait_until(lambda: len(w.links) > links and w.links[-1].bitfield is not None, 60),
           f"after a kill -9 ({len(had)} pieces announced) and a restart it dials the seeder again", p2.tail())
    new = w.links[links:]
    shown = bits(s.n, new[0].bitfield) if new and new[0].bitfield else set()
    report(had <= shown, "... its BITFIELD has every piece it announced before", sorted(had - shown))
    done = wait_until(lambda: s.got(d), 30)
    again = sorted({i for l in new for _, i in l.requests} & had)
    report(done and not again, "... it completes, asking for none of them again", again or p2.tail())
    w.stop()
    p2.kill9()


def step_swarm():
    """Getters complete from each other: the only seeder uploads each piece once."""
    s = Swarm("swarm.bin", 9, 257 * 16384 - 777)
    x = CheckPeer(s, 18489, mode="once", delay=0.005).listen().announce()
    wait_until(lambda: 18489 in listed(s.id), 3)
    dirs = [s.place(f"swarm{k}") for k in range(4)]
    t = time.time()
    ps = [Proc(d, ["peer", s.name]).start() for d in dirs]
    done = wait_until(lambda: all(s.got(d) for d in dirs), 90)
    took = time.time() - t
    report(done, f"4 getters and a seeder that uploads each piece once: all complete ({took:.1f} s)",
           "\n".join(f"{d}: {'done' if s.got(d) else 'not done'}" for d in dirs) + "\n" + ps[0].tail())
    print(f"     the seeder uploaded {x.uploaded} bytes for a {len(s.data)}-byte file", flush=True)
    report(not x.errors(), "... no protocol errors", x.errors()[:5])
    x.stop()
    d = s.place("swarm-late")
    late = Proc(d, ["peer", s.name]).start()
    t = time.time()
    report(wait_until(lambda: s.got(d), 60), f"a fifth getter completes from them alone ({time.time() - t:.1f} s)",
           late.tail())
    for q in ps + [late]:
        q.kill9()


def step_load():
    """A bigger file to 6 getters; prints the time, the throughput and the peers' memory."""
    s = Swarm("load.bin", 10, 16 * 1024 * 1024, 262144)
    y = CheckPeer(s, 18481).listen().announce()
    wait_until(lambda: 18481 in listed(s.id), 3)
    dirs = [s.place(f"load{k}") for k in range(6)]
    t = time.time()
    ps = [Proc(d, ["peer", s.name]).start() for d in dirs]
    peak = 0

    def sample():
        nonlocal peak
        while any(q.running() for q in ps) and not all(s.got(d) for d in dirs):
            peak = max(peak, sum(q.pss_kb() for q in ps if q.running()))
            time.sleep(0.25)
    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    done = wait_until(lambda: all(s.got(d) for d in dirs), 120)
    took = time.time() - t
    sampler.join(1)
    report(done, f"16 MiB to 6 getters within 120 s ({took:.1f} s from start, compile included)",
           "\n".join(f"{d}: {'done' if s.got(d) else 'not done'}" for d in dirs) + "\n" + ps[0].tail())
    mib = 6 * len(s.data) / 2 ** 20
    print(f"     {mib / took:.1f} MiB/s delivered in all; the seeder uploaded {y.uploaded / 2 ** 20:.1f} MiB; "
          f"peak memory of the 6 peers {peak / 1024:.0f} MiB (PSS)", flush=True)
    y.stop()
    for q in ps:
        q.kill9()


# ---------------------------------------------------------------- the project itself

def vo(args, cwd):
    r = subprocess.run([VO] + args, cwd=cwd, capture_output=True, timeout=600)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


ALLOWED = re.compile(r'console|log|clock|random|entropy|file\.(read|write|delete)\("data/"\)|net\("127\.0\.0\.1"\)'
                     r'|serve\((?:"(?:0|18480)"(?:, )?)+\)|env\((?:"SWARM_(?:ANNOUNCE_MS|REQUEST_TIMEOUT_MS)"(?:, )?)+\)')


def project(tmp):
    code, out, err = vo(["check", "src/main.vo"], tmp)
    report(code == 0 and "0 errors, 0 warnings" in out + err, "vo check: no errors, no warnings", out + err)
    files = [os.path.relpath(f, tmp) for f in glob.glob(os.path.join(tmp, "src", "**/*.vo"), recursive=True)
             if "/packages/" not in f]
    code, out, err = vo(["fmt", "--check"] + files, tmp)
    report(code == 0, "vo fmt --check", out + err)
    code, out, err = vo(["test", "--json", "src/main.vo"], tmp)
    records = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
    summary = next((r for r in records if r.get("kind") == "summary"), {})
    own = [r for r in records if r.get("kind") == "test" and "/packages/" not in r.get("file", "")]
    passed = sum(1 for r in own if r.get("status") == "pass")
    props = sum(1 for r in own if r.get("prop"))
    report(code == 0 and passed >= 10 and props >= 3 and not summary.get("failed"),
           f"vo test: {passed} of its own passed ({props} properties), "
           f"{summary.get('failed', 0)} failed, {summary.get('errored', 0)} errored", err)
    code, out, err = vo(["effects", "src/main.vo"], tmp)
    line = next((l for l in out.splitlines() if l.startswith("main uses ")), "")
    grant = line[len("main uses "):]
    bad = [e for e in re.split(r",\s*(?![^()]*\))", grant) if e and not ALLOWED.fullmatch(e)]
    report(bool(grant) and not bad, f"main's grant: {grant or '(not found)'}", f"not allowed: {bad}\n{out}{err}")


def main():
    global TMP
    if not os.path.exists(os.path.join(PROJECT, "src", "main.vo")):
        print(f"FAIL no src/main.vo in {PROJECT}")
        return 1
    busy = []
    for p in range(18480, 18493):
        try:
            socket.create_connection(("127.0.0.1", p), timeout=0.5).close()
            busy.append(p)
        except OSError:
            pass
    if busy:
        print(f"FAIL ports {busy} are in use: stop what holds them")
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        TMP = tmp
        shutil.copytree(os.path.join(PROJECT, "src"), os.path.join(tmp, "src"))
        try:
            step_cli()
            td = os.path.join(tmp, "tracker")
            os.makedirs(os.path.join(td, "data"))
            tracker = Proc(td, ["tracker"]).start()
            if report(wait_until(lambda: call("GET", "/health/live")[0] == 200, 60),
                      "the tracker answers GET /health/live", tracker.tail()):
                for step in (step_tracker, step_seeder, step_getter, step_rarest, step_liar, step_stall,
                             step_resume, step_swarm, step_load):
                    try:
                        step()
                    except Exception as e:  # a step that breaks is a failure, the others still run
                        report(False, f"{step.__name__} broke: {type(e).__name__}: {e}")
                st = tracker.term(5)
                report(st == 0, f"the tracker stops with status 0 within 5 s of SIGTERM (got {st})", tracker.tail())
        finally:
            for p in procs:
                p.kill9()
        project(tmp)
    print(f"{steps - fails} of {steps} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
