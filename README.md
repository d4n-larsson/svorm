<img src="icon.svg" alt="" width="96" align="right">

# svorm

svorm (a swarm with vo in it) is peer-to-peer file sharing in the [vo](https://github.com/d4n-larsson/volang) language, in the style of
BitTorrent. `make` cuts a file into pieces and writes a swarm file with their SHA-256 hashes. A tracker
tells peers about each other. Peers download the pieces they lack in 16 KiB blocks from several peers
at once (rarest first, and from every peer that has them at the end), check every piece against its
hash, ban peers that send bad data, and keep serving once they have the whole file. Each uploads to
4 peers at a time: the 3 that send it the most, and one chosen at random (tit-for-tat). Peers talk
over TLS, each known by its certificate's fingerprint, which the tracker lists.

A **share** is a folder kept in step on every machine that follows it: its owner's peer notices
files that are added, changed or removed, signs a new version of the folder's index, and the
followers' peers fetch what changed. A follower never overwrites or deletes a file it did not put
there itself.

The documentation is at [d4n-larsson.github.io/svorm](https://d4n-larsson.github.io/svorm/).
What it must do, wire protocol included, is in [src/vo.spec](src/vo.spec): one requirement per line,
each proven by the tests that name it.

## Installing

Each [release](https://github.com/d4n-larsson/svorm/releases) has `svorm-linux-x86_64`,
`svorm-linux-aarch64` and `svorm-linux-riscv64`, static files with nothing else to install, and
`SHA256SUMS`:

```sh
gh release download -R d4n-larsson/svorm -p svorm-linux-x86_64 -p SHA256SUMS
sha256sum --check --ignore-missing SHA256SUMS && install -m 755 svorm-linux-x86_64 ~/.local/bin/svorm
```

The examples below run svorm from source with `vo run src/main.vo --`; with a release, write `svorm`
instead. What changed in each release is in [CHANGELOG.md](CHANGELOG.md).

## Usage

Run `svorm`. It is a full-screen app that shares everything in `~/svorm/` and keeps watching it:

```
 svorm   Files  [Browse]  Shares   Settings                             ↓ 10.4 MiB/s  ↑ 0 B/s

  NAME                                    SIZE  PEERS  HERE
▸ holiday.mp4                          2.9 MiB      1  ✓

 getting holiday.mp4: it shows in Files

 ↑↓ select   Enter get   / filter   Ctrl-R refresh   Tab views   ? keys   q quit
```

- **To share a file, put it in `~/svorm/`.** svorm hashes it once it has not changed for 5 seconds,
  writes its swarm file next to it and offers it to the tracker's catalog. A changed file is shared as
  its new content; a deleted one stops being shared.
- **To get a file, find it in Browse** (`/` filters by name) and press Enter. It shows in Files, and
  appears in `~/svorm/` once whole and checked.
- **Shares** keeps folders in step across machines: `n` makes one of a folder in `~/svorm/` and shows
  its link, `f` follows one from a link.
- **Settings** has the tracker every machine uses, the port, and *run a tracker here*: switch it on
  on one machine and give the others its address (`http://ITS-ADDRESS:18480`). Settings are kept in
  `~/svorm/.svorm/settings.json`.

`?` shows the keys, `q` quits. Without a terminal (`svorm > log`, a service), `svorm` runs as
`svorm peer`. Everything is in `~/svorm/` under `$HOME`; to run several peers on one machine, give each
its own `HOME`.

### Commands, for scripts and servers

```sh
svorm tracker                  # HTTP tracker on port 18480, every interface
svorm peer                     # the app's peer without a screen: shares ~/svorm/ and watches it
svorm files                    # the files the tracker's catalog offers
svorm get NAME                 # ~/svorm/NAME.swarm from the catalog, for a running peer
svorm make NAME [PIECE_SIZE]   # a swarm file by hand, to hand to someone without the catalog
svorm peer NAME...             # share only these: ~/svorm/NAME.swarm or shares
svorm share NAME               # make ~/svorm/NAME/ a share owned here; prints its link
svorm follow LINK NAME         # make ~/svorm/NAME/ follow the share of LINK
```

From the source, write `vo run src/main.vo --` for `svorm`. A share's link is `svorm:KEY@TRACKER`: the
owner's public key and the tracker.

`PIECE_SIZE` is a power of two from 16384 to 1048576 (default 262144). These come from the
environment, before the app's settings:

| Variable | Used by | Default |
|---|---|---|
| `SWARM_ANNOUNCE_MS` | tracker: how often peers announce | `30000` |
| `SWARM_BEHIND_PROXY` | tracker: `1` behind a reverse proxy, to take peers' addresses from `X-Forwarded-For` | `0` |
| `SWARM_REQUEST_TIMEOUT_MS` | peer: how long a request may wait | `10000` |
| `SWARM_PORT` | peer: the port to listen on, for port forwarding | the app's setting, or a free port |
| `SWARM_TRACKER` | the tracker URL (`http(s)://HOST[:PORT][/PATH]`) written in swarm files and asked by files and get | the app's setting, or `http://127.0.0.1:18480` |

### On a network

The tracker listens on port 18480 and each peer on `SWARM_PORT` or a free port, both on every
network interface.
The tracker lists peers by IP and port, at most 50 at a time, and holds at most 100000 peers, 64 per
IP. To share across machines, run `make` with `SWARM_TRACKER` set to an address the other machines
can reach, for example `SWARM_TRACKER=http://192.168.1.10:18480`. The tracker
takes each peer's IP from its connection: a peer that reaches it at 127.0.0.1 is listed as
127.0.0.1, so give `SWARM_TRACKER` the tracker's network address, never 127.0.0.1, when other
machines join. A peer behind NAT can download, but others can only reach it if its port is
forwarded: set `SWARM_PORT` and forward that port to the machine.

A tracker for others to use runs from the container image `ghcr.io/d4n-larsson/svorm`, published with
each release: `docker run -d -p 18480:18480 ghcr.io/d4n-larsson/svorm`. Behind HTTPS, see
[Running a tracker](https://d4n-larsson.github.io/svorm/guide/tracker/).

## Building a binary

With [voke](https://github.com/d4n-larsson/voke):

```sh
voke build        # build/svorm, rebuilt only when a source changes
./build/svorm peer NAME
voke build site   # the documentation site in build/site (site/), with its tools in build/site-venv
```

A tracker for development runs in a container from that build (`compose.yaml`), at the default
`http://127.0.0.1:18480`:

```sh
voke build && docker compose up -d   # start it; `docker compose restart` after a new build
docker compose logs -f               # its log; `docker compose down` stops it
```

## Layout

| File | What |
|---|---|
| `src/main.vo` | command line, settings, `make` |
| `src/app.vo` | the app: its loop, keys done, the tracker it runs |
| `src/ui.vo`, `src/views.vo`, `src/hints.vo` | the app's state and keys; its screen; its key hints |
| `src/prefs.vo` | the app's settings in `~/svorm/.svorm/settings.json` |
| `src/manifest.vo` | swarm files: build, encode, parse and check |
| `src/wire.vo` | frames and BITFIELDs |
| `src/rarest.vo` | rarest-first piece choice |
| `src/core.vo` | the peer protocol's rules, pure: frames in, actions out |
| `src/requests.vo` | which blocks to ask each peer for, timeouts and the endgame |
| `src/choke.vo` | which peers to upload to |
| `src/peer.vo` | the peer's port, connections and loop over its swarms |
| `src/swarm.vo` | one shared file: its pieces on disk and its tracker announces |
| `src/screen.vo` | the peer's live screen (drawn only on a terminal), a line per file |
| `src/item.vo` | a line of that screen: a file, or a share with all its files |
| `src/detail.vo` | the screen of one file, and the colors and rows the screens share |
| `src/meter.vo` | bytes moved, speeds and the tracker's last answer, for the screen |
| `src/state.vo` | the protocol's state: links, requests, pieces being put together, actions |
| `src/paint.vo`, `src/units.vo` | colored text cut to a width; sizes, times and percentages |
| `src/store.vo` | where pieces live on disk |
| `src/share.vo` | a share's link, paths and signed index |
| `src/folder.vo` | a share in a peer: its folder, what `.svorm/` keeps, the tracker's copy |
| `src/owner.vo`, `src/follower.vo` | the owner's scan and new versions; a follower taking them |
| `src/shares.vo` | what the peer loop does for its shares |
| `src/link.vo` | a connection and reading whole frames |
| `src/identity.vo` | the peer's certificate: made once, its pin announced |
| `src/watch.vo`, `src/auto.vo` | what a peer does about `~/svorm/`, and making and opening swarm files |
| `src/fetch.vo` | `svorm files` and `svorm get` |
| `src/tracker.vo` | the tracker's HTTP routes |
| `src/catalog.vo` | the tracker's catalog of swarm files |
| `src/announce.vo`, `src/shelf.vo` | an announce, read and checked; the shares' signed indexes |
| `site/` | the documentation site (MkDocs), published by `.github/workflows/pages.yml` |

## Releasing

Set `version` in `src/main.vo`, add its section to CHANGELOG.md, then tag and push:
`git tag v0.2.0 && git push origin v0.2.0`. `.github/workflows/release.yml` checks svorm, builds the
three architectures, tries each with a file transfer (`tools/smoke.sh`, the others under qemu) and
publishes them with `SHA256SUMS` and the CHANGELOG section as notes. It stops when the tag is not
`v` + `svorm version`.

## Checks

```sh
vo check src/main.vo                       # no errors, no warnings
vo fmt --check src
vo test src/main.vo                        # add --mutate for mutation testing
vo spec status src/main.vo                 # every requirement in src/vo.spec, and the tests proving it
```
