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

Every command works in the current directory's `data/`. The usual way: leave a peer running, and

- **to share a file, put it in `data/`.** The peer hashes it, writes `data/NAME.swarm` and offers it to
  the tracker's catalog;
- **to get one, `svorm get NAME`.** It writes `data/NAME.swarm` from the catalog, and the running
  peer downloads `data/NAME`.

```sh
vo run src/main.vo -- tracker                  # HTTP tracker on port 18480, every interface
vo run src/main.vo -- peer                     # share everything in data/ and keep watching it
vo run src/main.vo -- files                    # the files the tracker's catalog offers
vo run src/main.vo -- get NAME                 # data/NAME.swarm from the catalog, for the peer
vo run src/main.vo -- make NAME [PIECE_SIZE]   # a swarm file by hand: data/NAME -> data/NAME.swarm
vo run src/main.vo -- peer NAME...             # share only these: data/NAME.swarm or shares
vo run src/main.vo -- share NAME               # make data/NAME/ a share owned here; prints its link
vo run src/main.vo -- follow LINK NAME         # make data/NAME/ follow the share of LINK
```

A peer given no NAME looks through `data/` every 5 seconds. A new file is shared once it has not
changed for 5 seconds; a shared file that changes is shared as its new content; one that is deleted
stops being shared and its swarm file goes. A peer that has a whole file offers its swarm file to the
tracker's catalog, which `svorm files` lists for anyone using that tracker.

`share` and `follow` only set the folder up; `peer` runs it. A share's link is
`svorm:KEY@TRACKER`: the owner's public key and the tracker (`SWARM_TRACKER`).

One `peer` process shares any number of files and shares on one port. When standard output is a
terminal it shows a live screen. For several, that's a line each with its progress, speeds and
peers (a share's line also says its version and any conflicts). For
one file, it's the file and its progress, a map of the pieces (█ ours, ▓ partly ours or requested,
░ missing), download and upload speeds, the tracker's last answer, and each connection with how
much of the file it has and what moved over it.
Ctrl-C stops the peer and gives the terminal back. With output going to a file or a pipe it prints
nothing, as before.

`PIECE_SIZE` is a power of two from 16384 to 1048576 (default 262144). Four settings come from
the environment:

| Variable | Used by | Default |
|---|---|---|
| `SWARM_ANNOUNCE_MS` | tracker: how often peers announce | `30000` |
| `SWARM_REQUEST_TIMEOUT_MS` | peer: how long a request may wait | `10000` |
| `SWARM_PORT` | peer: the port to listen on, for port forwarding | a free port |
| `SWARM_TRACKER` | the tracker URL (`http(s)://HOST[:PORT][/PATH]`) that make, a watching peer and share write in swarm files, and that files and get ask | `http://127.0.0.1:18480` |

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

### A shared folder

```sh
# the owner
mkdir -p data/photos && cp -r ~/Pictures/2026 data/photos/
SWARM_TRACKER=http://192.168.1.10:18480 vo run src/main.vo -- share photos   # prints svorm:…@http://…
vo run src/main.vo -- peer

# each follower
vo run src/main.vo -- follow 'svorm:…@http://192.168.1.10:18480' photos
vo run src/main.vo -- peer          # data/photos/ fills, and follows every change
```

### Example

```sh
vo run src/main.vo -- tracker &

mkdir -p seed/data && cp big.iso seed/data/
(cd seed && vo run ../src/main.vo -- make big.iso && vo run ../src/main.vo -- peer big.iso) &

mkdir -p get/data && cp seed/data/big.iso.swarm get/data/
(cd get && vo run ../src/main.vo -- peer big.iso)   # data/big.iso appears once every piece is in
```

## Building a binary

With [voke](https://github.com/d4n-larsson/voke):

```sh
voke build        # build/svorm, rebuilt only when a source changes
./build/svorm peer NAME
voke build site   # the documentation site in build/site (site/), with its tools in build/site-venv
```

## Layout

| File | What |
|---|---|
| `src/main.vo` | command line, settings, `make` |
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
| `src/watch.vo`, `src/auto.vo` | what a peer does about `data/`, and making and opening swarm files |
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
