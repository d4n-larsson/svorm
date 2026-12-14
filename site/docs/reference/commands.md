# Commands and settings

Every command keeps its files in `~/svorm/`, under your home directory (`$HOME`), and touches nothing
else on disk.

## Commands

| Command | Does |
|---|---|
| `svorm make NAME [PIECE_SIZE]` | hashes `~/svorm/NAME`, writes `~/svorm/NAME.swarm` and prints the swarm id |
| `svorm tracker` | runs the tracker on port 18480 of every network interface |
| `svorm` | the app on a terminal (as `svorm peer`, with a screen to work with); `svorm peer` without one |
| `svorm peer` | shares every file, swarm file and share in `~/svorm/`, and keeps watching it |
| `svorm peer NAME...` | shares only these: each `~/svorm/NAME` using `~/svorm/NAME.swarm`, or the share `~/svorm/NAME/` |
| `svorm files` | prints the files the tracker's catalog offers: name, size, peers, id |
| `svorm get NAME` | writes `~/svorm/NAME.swarm` from the catalog (NAME or an id), for a running peer to download |
| `svorm share NAME` | makes `~/svorm/NAME/` a share owned here and prints its link |
| `svorm follow LINK NAME` | makes `~/svorm/NAME/` follow the share of LINK |
| `svorm version` | prints `svorm VERSION` |

- A **NAME** is 1 to 64 of `A-Z a-z 0-9 . _ -`, not starting with `.`.
- A **PIECE_SIZE** is a power of two from 16384 to 1048576 bytes; the default is 262144.
- `make` reads one piece at a time, so a file may be larger than memory.
- `tracker` and `peer` run until Ctrl-C or SIGTERM. A peer then tells its trackers it leaves and stops
  within a few seconds.
- On a terminal `peer` draws a live screen; to a file or a pipe it prints nothing.
- `peer` with no NAME looks through `~/svorm/` every 5 seconds: a new file is hashed and shared once it has
  not changed for 5 seconds (its piece size grows with it, up to 2048 pieces), a changed one is shared as
  its new content, a deleted one stops being shared and its swarm file goes, and a new swarm file is
  downloaded. It offers the swarm file of each file it has whole to the tracker's catalog.
- `share` and `follow` only set a folder up and exit; `peer` runs the share. A LINK is
  `svorm:KEY@TRACKER`. See [Shared folders](../guide/shares.md).

## Settings

The app keeps its settings in `~/svorm/.svorm/settings.json`: the tracker, the port and whether to run a
tracker here. Every command uses them too. The variables below count instead when they are set.

| Variable | Used by | Meaning | Default |
|---|---|---|---|
| `SWARM_TRACKER` | `make`, `peer`, `share`, `files`, `get` | the tracker URL written in swarm files, and asked by `files` and `get`: `http(s)://HOST[:PORT][/PATH]` | `http://127.0.0.1:18480` |
| `SWARM_PORT` | `peer` | the port to listen on, 1 to 65535, for port forwarding | a free port |
| `SWARM_REQUEST_TIMEOUT_MS` | `peer` | how long a request may wait with no block coming before the connection closes | `10000` |
| `SWARM_ANNOUNCE_MS` | `tracker` | how often peers announce; a peer silent for 3 intervals is forgotten | `30000` |
| `SWARM_BEHIND_PROXY` | `tracker` | `1`: take each peer's address from the proxy's `X-Forwarded-For` ([Running a tracker](../guide/tracker.md)) | `0` |

A setting with a bad value stops the command before it does anything.

## Exit status and errors

| Status | Means |
|---|---|
| 0 | done (`make`), or stopped by Ctrl-C or SIGTERM (`tracker`, `peer`) |
| 1 | an error: one line starting `error: ` on stderr |
| 2 | a wrong command line: the usage on stderr |

```console
$ svorm make nope.iso
error: cannot read ~/svorm/nope.iso: no such file
$ svorm make debian.iso 1000
error: bad piece size: 1000 (a power of two from 16384 to 1048576)
$ svorm get nothing.bin
error: the tracker has no file nothing.bin
$ svorm get debian.iso
error: ~/svorm/debian.iso or ~/svorm/debian.iso.swarm is there already
$ svorm peer x x
error: x is named twice
$ svorm peer
error: x and y are the same swarm
$ SWARM_PORT=6881 svorm peer
error: cannot listen on port 6881: the port is already in use
$ SWARM_PORT=0 svorm peer
error: SWARM_PORT: must be a port from 1 to 65535
$ svorm follow svorm:abc photos
error: a link is svorm:KEY@TRACKER, KEY 64 lowercase hex digits
$ svorm frob
usage: svorm | svorm make NAME [PIECE_SIZE] | svorm tracker | svorm peer [NAME...] | svorm files | svorm get NAME | svorm share NAME | svorm follow LINK NAME | svorm version
```

A swarm file that does not check out is refused at start, with the reason: not JSON, made for another
NAME, a bad piece size, hashes that do not fit the size, an id that does not match the hashes, or a
tracker that is not a tracker URL.
