# For agents

Everything a program needs to drive svorm, on one page. The whole site is also one text file,
[llms-full.txt](https://d4n-larsson.github.io/svorm/llms-full.txt).

## The loop

```console
$ svorm tracker &                         # port 18480, every interface
$ svorm peer > /dev/null &                # shares ~/svorm/ and watches it; draws nothing on a pipe
$ cp FILE ~/svorm/                           # shared within ~10 s, offered to the catalog
$ svorm files                             # NAME SIZE PEERS ID, one line each; "no files" for none
$ svorm get NAME                          # ~/svorm/NAME.swarm; the running peer downloads ~/svorm/NAME
$ test -f ~/svorm/NAME && echo complete      # ~/svorm/NAME exists only when whole and checked
$ curl -s localhost:18480/swarms/ID       # {"peers": [{"ip", "port", "pin", "left"}...]}
$ kill $!                                 # SIGTERM: the peer tells the tracker and stops
```

- **Decide by exit status.** 0 done or stopped by a signal, 1 an error (one line `error: ...` on
  stderr), 2 a wrong command line (usage on stderr).
- **Everything is in `~/svorm/`** of `$HOME`: `NAME`, `NAME.swarm`,
  `.NAME.parts/` while a file is incomplete, and `.svorm-peer/` with the peer's certificate (its
  identity; peers talk over TLS, pinned to it). Run each peer of one machine in its own directory.
- **Completion:** `~/svorm/NAME` appears only when every piece is in and checked; `left` in the tracker's
  listing is 0 for a peer that has the whole file.
- **Restarting is safe,** `kill -9` included: a piece is on disk before it is announced, and a peer
  checks what it has at start.
- **A share is in step** when `~/svorm/NAME/.svorm/index.json` has the tracker's version
  (`GET /shares/KEY/version`) and every file of the index is in `~/svorm/NAME/`. A follower leaves alone
  any file it did not put there.
- **No output to parse while running:** the peer's screen is drawn only on a terminal. Use the tracker's
  `GET /swarms/ID` and the files in `~/svorm/`.

## Commands

| Command | Does |
|---|---|
| `svorm make NAME [PIECE_SIZE]` | writes `~/svorm/NAME.swarm` for `~/svorm/NAME`, prints the id |
| `svorm tracker` | the tracker, until SIGTERM |
| `svorm peer [NAME...]` | shares the NAMEs (swarm files or shares), or everything in `~/svorm/` and watches it, until SIGTERM |
| `svorm files` | the tracker's catalog, one line per file |
| `svorm get NAME` | writes `~/svorm/NAME.swarm` from the catalog (NAME or id) |
| `svorm make NAME` | writes `~/svorm/NAME.swarm` by hand; stdout: the swarm id |
| `svorm share NAME` | makes `~/svorm/NAME/` a share owned here; stdout: its link `svorm:KEY@TRACKER` |
| `svorm follow LINK NAME` | makes `~/svorm/NAME/` follow LINK; `peer` then keeps it in step |
| `svorm version` | `svorm VERSION` |

| Variable | For | Default |
|---|---|---|
| `SWARM_TRACKER` | `make`: tracker URL in the swarm file; use a network address across machines | `http://127.0.0.1:18480` |
| `SWARM_PORT` | `peer`: listening port, for forwarding | free port |
| `SWARM_REQUEST_TIMEOUT_MS` | `peer`: close a connection after this long with no block | `10000` |
| `SWARM_ANNOUNCE_MS` | `tracker`: announce interval | `30000` |
| `SWARM_BEHIND_PROXY` | `tracker`: `1` behind a reverse proxy, which must be the only way in | `0` |

## Errors

| stderr | Means |
|---|---|
| `error: cannot read ~/svorm/NAME: no such file` | `make` without the file in `~/svorm/` |
| `error: bad piece size: N (...)` | PIECE_SIZE is not a power of two from 16384 to 1048576 |
| `error: the tracker has no file NAME` | `get` of a name the catalog does not have |
| `error: NAME is several files: svorm get ID with one of ...` | `get` of a name several files have |
| `error: a link is svorm:KEY@TRACKER, ...` | a bad LINK |
| `error: ~/svorm/NAME is another share already` | `follow` into a folder that follows another share |
| `error: NAME is named twice` | the same NAME twice |
| `error: A and B are the same swarm` | two swarm files with one id |
| `error: NAME: swarm file: ...` | a swarm file that does not check out |
| `error: cannot listen on port N: ...` | `SWARM_PORT` is in use |
| `error: VARIABLE: ...` | a setting with a bad value |

More: [Commands and settings](reference/commands.md), [The protocol](reference/protocol.md),
[How it works](guide/how-it-works.md).
