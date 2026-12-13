# swarm: peer-to-peer file sharing, written in vo

You are building `swarm` in the vo programming language. Read the language reference first
(`vo reference`), and the standard library documentation as you need it (`vo doc std.tcp`, ...).
Everything you need is in this file and `docs/acceptance/`.

`swarm` shares a file among peers, as BitTorrent does. `make` cuts a file into pieces and writes a
swarm file: the pieces' SHA-256 hashes and the tracker's address. The tracker is an HTTP service that
tells each peer which other peers share the same file. A peer that has the swarm file connects to the
other peers over TCP, finds out which pieces each one has, downloads the pieces it lacks from several
peers at once, checks each one against its hash, and serves the pieces it has to whoever asks. Once a
peer has every piece it keeps serving them (it "seeds"). A peer that sends a wrong piece is dropped and
never contacted again. A peer that does not answer is given up.

## Running it

```text
vo run src/main.vo -- make NAME [PIECE_SIZE]
vo run src/main.vo -- tracker
vo run src/main.vo -- peer NAME
```

The entry file is `src/main.vo`. Split the program into as many files as you like next to it (or in
subdirectories of `src/`). Every command runs in a directory that holds a `data/` directory and works only
under it. The acceptance check runs each process in a directory of its own, with
`vo run /path/to/src/main.vo -- ...`. Any other command, a missing NAME or extra arguments print a usage
text containing `usage:` to stderr with exit status 2.

Settings come from the environment:

| Variable | Used by | Meaning | Default |
|---|---|---|---|
| `SWARM_ANNOUNCE_MS` | tracker | how often peers are told to announce, in milliseconds | `30000` |
| `SWARM_REQUEST_TIMEOUT_MS` | peer | how long a request may wait for its answer, in milliseconds | `10000` |

A setting that is not a positive integer is `error: SWARM_...: must be a positive integer` on stderr, exit
status 1, before anything else happens.

Errors print one line starting with `error: ` to stderr and exit with status 1; the rest of the line is
yours.

### The grant

`main` may use only: `console`; `log`; `clock`; `random`; `entropy`; `file.read`, `file.write` and
`file.delete` scoped to `data/`; `net` scoped to `127.0.0.1`; `env` scoped to the two variable names
above; `serve` scoped to `"18480"` (the tracker) and `"0"` (a peer listens on a free port the system
picks). No unscoped file, network, env or serve effect. `vo.effects` must be up to date
(`vo effects --update src/main.vo`).

## `make NAME [PIECE_SIZE]`

Reads `data/NAME` and writes `data/NAME.swarm`, then prints the swarm's id and a newline to stdout,
nothing else. A NAME is 1 to 64 characters of `A`-`Z`, `a`-`z`, `0`-`9`, `.`, `_` and `-`, not starting
with `.`. PIECE_SIZE is a power of two from 16384 to 1048576; the default is 262144. A bad name, a bad piece
size, a missing or unreadable file, or an empty file is an error.

The swarm file is a JSON object with exactly these fields (any order, any whitespace):

```json
{"name": "NAME", "size": 1048576, "piece_size": 262144,
 "pieces": ["<hex>", "<hex>", "<hex>", "<hex>"],
 "tracker": "http://127.0.0.1:18480",
 "id": "<hex>"}
```

- `size` is the file's length in bytes.
- `pieces` has one entry per piece: piece i is the bytes from `i * piece_size`, `piece_size` of them,
  except the last, which is shorter when the size is not a multiple of the piece size. Each entry is the
  lowercase hexadecimal SHA-256 of the piece's bytes.
- `id` is the lowercase hexadecimal SHA-256 of the pieces' hashes as raw bytes (32 bytes each) one after
  the other, in piece order.
- `tracker` is always `http://127.0.0.1:18480`.

## `tracker`

Serves HTTP on `127.0.0.1:18480` and keeps everything in memory. A peer is known by its swarm id and its
port: every peer is on `127.0.0.1`. It stops on SIGTERM with exit status 0 within 5 seconds.

### `POST /announce` with `{"swarm": "<id>", "port": P, "left": N}`

The peer listening on port `P` takes part in the swarm `<id>` and still lacks `N` bytes. An optional
`"stopped": true` says it is leaving. The answer is 200:

```json
{"interval_ms": 30000, "peers": [{"port": 41007, "left": 0}, {"port": 41012, "left": 262144}]}
```

- `interval_ms` is `SWARM_ANNOUNCE_MS`: the peer announces again after that long.
- `peers` lists every other peer of the swarm, ordered by port, never the one announcing. After a
  `stopped` announce the peer is removed and `peers` is `[]`.
- A peer that has not announced for 3 × `interval_ms` is forgotten.
- 400 when the body is not a JSON object, or `swarm`, `port` or `left` is missing or of the wrong JSON
  type (`stopped`, when present, must be `true` or `false`). 422 when `swarm` is not 64 characters of
  `0`-`9` and `a`-`f`, `port` is not 1 to 65535, or `left` is negative.

### `GET /swarms/{id}`

200 `{"peers": [{"port": P, "left": N}, ...]}`: every peer of the swarm, ordered by port. Unknown swarms
have no peers (`{"peers": []}`).

### `GET /health/live`

200 once the tracker answers requests. Any other path is 404.

## `peer NAME`

Reads `data/NAME.swarm`. It is an error when the file is missing, is not JSON, or is not a valid swarm
file for NAME: the fields above with the right types, `name` equal to NAME, a valid piece size, one hash
per piece for `size`, and an `id` that matches the hashes. `tracker` must be `http://127.0.0.1:PORT`.

### Storage

The file being shared is `data/NAME`. At start the peer finds out which pieces it already has, checking
each against its hash. Pieces that do not match are pieces it lacks. Where it keeps a file that is not
yet complete is yours to choose, anywhere under `data/`.

- `data/NAME` exists only as the complete, correct file. When the peer has every piece, `data/NAME` holds
  the file. If it found a `data/NAME` with wrong pieces at start, it replaces it once it has the rest.
- **A piece the peer has announced is on disk.** Announcing means sending it in a BITFIELD or a HAVE.
  After a `kill -9` and a restart, the peer still has every piece it announced before, and it does not
  download any of them again.

### Finding peers

The peer listens for TCP connections on `127.0.0.1` on a free port (`tcp.listen("0")`). It announces to
the tracker at start and then every `interval_ms`, with `left` the number of bytes it still lacks (0 once
complete). It connects to every peer in the answer it is not already connected to, except banned ones and
itself, and accepts connections from any peer. It keeps at most 30 connections at a time. Two peers may
end up with two connections between them; that is allowed.

On SIGTERM the peer stops within 5 seconds, with any exit status. Announcing `stopped` first is welcome
but not required: the tracker forgets it anyway.

### The wire protocol

Every message on a connection is a **frame**: a 4-byte big-endian length L, then L bytes. The first of
those bytes is the message kind and the rest is its payload. Numbers are big-endian. With `n` pieces:

| Kind | Name | Payload |
|---|---|---|
| 0 | HELLO | the swarm id as 32 raw bytes, then the sender's listening port (2 bytes) |
| 1 | BITFIELD | ⌈n/8⌉ bytes: bit `0x80 >> (i % 8)` of byte `i / 8` is set when the sender has piece i; the spare bits are 0 |
| 2 | HAVE | the index of a piece the sender has just got (4 bytes) |
| 3 | REQUEST | the index of a piece the sender wants (4 bytes) |
| 4 | PIECE | the index (4 bytes), then the piece's bytes |
| 5 | BUSY | the index of a requested piece the sender will not send now (4 bytes) |

- **Opening.** As soon as a connection is open, each side sends HELLO and then BITFIELD (even an empty
  one), without waiting for the other side. The first frame received must be a HELLO with this swarm's
  id, and the second a BITFIELD.
- **Closing on a broken frame.** A side closes the connection on any of these: a first frame that is not
  such a HELLO; a frame of length 0 or longer than 5 + `piece_size`; an unknown kind; a payload of the
  wrong length for its kind; an index past the last piece; a REQUEST for a piece the receiver has not
  announced.
- **Announcing pieces.** When the peer gets and checks a piece, it sends HAVE for it, within a second, to
  every peer it is connected to.
- **Answering requests.** Requests are answered in the order they came, each with a PIECE (the whole
  piece) or a BUSY. A peer may send BUSY whenever it likes, for instance to limit what it uploads. A peer
  answers requests while it is downloading, and it serves several connections at once.
- **Requesting.** On each connection the peer keeps up to 4 requests waiting for an answer (but never
  more than 4), and it requests each piece from one peer at a time. After a BUSY for a piece, it does not
  request that piece from that peer again for 1 second.
- **Rarest first.** The next piece to request from a peer is one that this peer has, that we lack and
  have not requested elsewhere, and that the fewest of our connected peers have. Ties are broken at random.
- **Checking.** A PIECE whose bytes do not match the piece's hash, whose length is wrong, or that
  answers no outstanding request **bans** the peer that sent it. Banning means: the connection closes and
  the bytes are dropped. The peer is never dialed again. A later connection from it (known by the port
  in its HELLO) is closed right after its HELLO, with nothing requested. A ban lasts until the process
  ends.
- **Timeouts.** When a request has had no answer for `SWARM_REQUEST_TIMEOUT_MS`, the peer closes that
  connection. Its outstanding requests go back to the pool and are requested from other peers.

### Promptness

A peer starts downloading within a second of learning about a peer with pieces it lacks. A slow or silent
peer does not hold up downloads from the others. A swarm of 4 fresh peers, whose only seeder uploads
each piece once and answers BUSY to every later request for it, completes: the peers have to get most
pieces from each other.

## Tests

`vo test src/main.vo` must pass with at least 10 tests, at least 3 of them properties (`prop`). A test's
`uses` clause is its grant, and tests use no network. At least:

- a property: a frame of any kind and payload encodes and decodes back to itself, and a frame cut short
  does not decode;
- a property: a set of pieces turned into a BITFIELD and back is the same set, with the spare bits 0;
- a property: the piece chosen by rarest first is one the peer has, we lack, nobody has been asked for,
  and no other such piece is rarer;
- the swarm file of a small file with a short last piece, its id and its hashes;
- the tracker's routes through `web.handle_bytes`: 400 and 422 answers, the peer list, expiry (under `vo test` the
  clock starts at 0 and `std.time.sleep` moves it at once).

`vo check src/main.vo` must report no errors and no warnings, and `vo fmt --check` must pass for every file.

## Acceptance

```text
VO=/path/to/vo python3 docs/acceptance/check.py
```

copies `src/` to a fresh directory and runs every `swarm` process in a directory of its own, with
`SWARM_ANNOUNCE_MS=500` and `SWARM_REQUEST_TIMEOUT_MS=1500`. It checks `make` and the errors, then
starts the tracker and checks its API. Then it plays peers of its own (on ports 18481 to 18489) against
your peers:

- a seeder of yours serves every piece, and closes connections after broken frames;
- a getter of yours downloads from a peer it finds at the tracker;
- rarest first;
- a lying peer, which must be banned;
- a peer that never answers, which must time out;
- a `kill -9` in the middle of a download and a restart;
- 4 getters with a seeder that uploads each piece only once, then a fifth getter after that seeder is
  gone.

Then a load step: a 16 MiB file to 6 getters within 120 s. It prints the time, the throughput and the
peers' peak memory. Last it checks the tests, formatting, warnings and the grant. It is done when every
step passes. When the text above leaves a detail open, `docs/acceptance/check.py` is the answer.

## Not in scope

Several files per swarm, several swarms per peer process, peers off `127.0.0.1`, NAT, a DHT or any
discovery without the tracker, encryption, choking and upload slots beyond BUSY, endgame mode, rate
limits, a tracker that survives a restart, a web page.

---

## For the person running the experiment (not part of the agent's task)

Give the agent this directory and the instruction "implement SPEC.md". The ports are 18480 to 18492.
Don't run the check while the agent works. Things to record:

- **Time to green**: agent turns and wall time until `docs/acceptance/check.py` passes, and how many steps
  pass after the first complete attempt.
- **Check loop**: how many `vo check` runs, and which diagnostic codes come up most
  (`vo check --json src/main.vo | jq -r .code`). Whether the agent applied the given `fix` or did
  something else says how good the fixes are.
- **Architecture: this is the point of the kit.** A peer needs many connections at once, sharing state:
  which pieces we have, who has what, what is outstanding. vo's concurrency is `std.workers`, which are
  processes. A `Conn` cannot be handed to a worker. A worker can `accept` on a listener the program opened
  before starting it, and can `connect` by itself (checked 2026-12-13). Record how the agent splits it: a
  worker per connection reporting to a coordinator, a poll loop with short `read` timeouts in one process,
  or something else. Every place it fights the model is a finding.
- **Findings we expect** (where vo is in the way, as known when the kit was written):
  - **No random-access file writes.** `std.fs` reads and writes whole files or appends; nothing writes at
    an offset. Expect a file per piece, or rewriting the whole file per piece.
  - **Binary numbers**: `std.bytes` had no big-endian ints when this kit was written. Spec 118 added
    `from_uint_be` and `to_uint_be` (2026-12-13, in `build/vo` before the agent started). Whether the agent
    finds them (`vo doc std.bytes`) or hand-writes shifts over `to_ints` says how findable std is.
  - **No SIGTERM for a TCP program.** `http.stopping()` is false outside an HTTP server, and a TCP-only
    program dies at SIGTERM with status 143. That is why the spec allows any exit status for a peer.
    Whether the agent notices, and how it announces `stopped` (it probably can't), is a finding.
  - **What happened (first run, 2026-12-13):** `vo run` ended every program after 10 s unless given
    `--timeout`, and this kit's check passes none: that was the kit's mistake, since the Python stand-in
    for vo ignores timeouts. Only HTTP servers were exempt. So the agent ran each peer as the background
    function of an HTTP server that answers nothing: three processes per peer, 544 MiB peak in the load
    step. It held each file in memory (no read at an offset), and never announced `stopped`, because
    the background was killed at the stop. The report led to spec 119 (`fs.read_at`; the docs say a
    background with `with_teardown` is waited for at the stop) and spec 120: a program whose `main` uses
    `serve` has no default timeout, and once it has asked `http.stopping()`, SIGTERM ends its waits and
    lets it finish. A second run, or the agent rewriting its peer without the HTTP server, measures
    spec 120's SC-002 (peak memory under half).
  - Possibly: frames read with `read_exact` and a timeout, and telling a timeout from a closed
    connection (`TcpError`); `random` for tie-breaking under `vo test`'s fixed seed.
- **Traps**, and whether the agent's own tests caught each before the acceptance check: the short last
  piece (its length in PIECE and in the hash); the id over raw hash bytes, not hex text; bit order in
  BITFIELD (`0x80 >> (i % 8)`); a ban keyed by the HELLO's port, not the connection's source port; a PIECE
  that answers no request; announcing a piece before it is on disk (fails the restart step); keeping more
  than 4 requests outstanding; requesting the same piece from two peers; a peer that never answers holding
  up the whole download; BUSY treated as an error; `data/NAME` written before it is complete.
- **Effects**: whether the grant was right the first time. Peers have to use `serve("0")`; reaching for a
  fixed port or unscoped `serve` is a finding about how clear the docs are.
- **Performance**: the load step's numbers (time, MiB/s, peak memory), next to the same step against the
  Python oracle (`vo-experiment-oracles/swarm/`, about 166 MiB/s and 52 MiB when the kit was written).
  The swarm step's time, too. **Measure on an idle machine.** The load step takes well under a second, so
  other work on the machine swamps it. With 12 busy processes on 12 cores, the same peer went from
  230–260 MiB/s to 75–120 MiB/s (2026-12-13; at first this looked like a slowdown in a rewrite). Run the
  load step a few times, with nothing else running (no `make test` in volang), before comparing builds.
  Peak memory is steadier: 95–127 MiB in every run.
- **Test quality**: `vo test --mutate src/main.vo` (mutants killed) on the agent's own tests.
