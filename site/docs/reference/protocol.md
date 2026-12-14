# The protocol

svorm has its own protocol, in the style of BitTorrent but not compatible with it: SHA-256 instead of
SHA-1, JSON instead of bencode.

## The swarm file

A JSON object:

| Field | Holds |
|---|---|
| `name` | the file's NAME |
| `size` | its size in bytes, 1 or more |
| `piece_size` | a power of two from 16384 to 1048576 |
| `pieces` | the lowercase hex SHA-256 of each piece; piece *i* is `piece_size` bytes from `i * piece_size`, the last one shorter when the size is not a multiple |
| `tracker` | the tracker URL |
| `id` | the lowercase hex SHA-256 of the raw piece hashes in order |

## The tracker

HTTP on port 18480.

### `POST /announce`

```json
{"swarm": "47fff4c1…a3c1", "port": 6881, "pin": "f2625f21…4b3b", "left": 7340032}
```

Records that the peer at the request's IP address and `port`, whose certificate's SHA-256 is `pin`,
shares `swarm` and lacks `left` bytes.
`"stopped": true` removes it instead. The answer lists the other peers of the swarm, never the one
announcing, 50 at random when there are more:

```json
{"interval_ms": 30000, "peers": [{"ip": "192.168.1.20", "port": 40221, "pin": "8c7fd16c…f17d", "left": 0}], "listed": true}
```

| Status | When |
|---|---|
| 200 | recorded |
| 400 | the body is not a JSON object, or `swarm`, `port`, `pin` or `left` is missing or of the wrong type, or `stopped` is not true or false |
| 422 | `swarm` or `pin` is not 64 lowercase hex digits, `port` is not 1 to 65535, or `left` is negative |
| 429 | a new peer from an IP address that has 64 |
| 503 | a new peer when the tracker knows 100000 |

Errors are `application/problem+json`:

```json
{"type": "about:blank", "title": "Unprocessable Content", "status": 422, "detail": "swarm is not 64 lowercase hex digits"}
```

### The catalog

| Request | Answer |
|---|---|
| `PUT /files/ID` with a swarm file | 200 when it checks out as a peer checks a swarm file and is for swarm ID; 400 otherwise; 503 when the tracker holds 100000 files or 256 MiB of them |
| `GET /files` | 200 `{"files": [{"id", "name", "size", "peers"}...]}`, by name: the files at least one peer announces; the others leave the catalog |
| `GET /files/ID` | 200 the swarm file, 404 when the catalog has none |

An announce's answer also has `"listed"`: whether the catalog has the swarm's file. A peer that has
the whole file offers it when it is not listed. The files of shares are never offered.

### `GET /swarms/ID`

Every peer of the swarm, `{"peers": [...]}`, `[]` for an unknown one. `GET /health/live` answers 200;
any other path is 404.

## A share

### The index

```json
{"share": "7d1c…c6d7", "version": 4, "name": "photos", "tracker": "http://192.168.1.10:18480",
 "files": [{"path": "2026/beach.jpg", "size": 3000000, "piece_size": 16384, "pieces": ["…"], "id": "…"}]}
```

`share` is the owner's public key in hex, `version` grows by one with each change, and each file has
its path in the folder, its size, piece size, piece hashes and swarm id as a swarm file has them. A
file's piece size is the smallest power of two from 16384 to 1048576 that gives at most 2048 pieces;
an empty file has no pieces. A path is parts of 1 to 255 bytes separated by `/`, none `.` or `..`,
without `\` or control characters, at most 1024 bytes, never under `.svorm`.

The owner signs the index's exact text with Ed25519 and passes it around as

```json
{"index": "{\"share\": …}", "sig": "64-byte signature in hex"}
```

A link is `svorm:KEY@TRACKER`.

### On the tracker

| Request | Answer |
|---|---|
| `PUT /shares/KEY` with a signed index | 200 `{"version": N}` when it is newer and checks out; 400 malformed, 403 the signature does not verify with KEY, 409 not newer, 413 over 16 MiB, 503 the tracker is full (10000 shares or 256 MiB) |
| `GET /shares/KEY` | 200 the latest signed index, 404 none |
| `GET /shares/KEY/version` | 200 `{"version": N}`, 0 when there is none |

## Between peers

TLS: each peer serves its port with its own self-signed certificate, and a dialer goes on only when that
certificate's SHA-256 is the pin the tracker listed. Inside, frames: a 4-byte big-endian length *L*, then
*L* bytes, the first the kind, the rest the payload.
Indexes are 4-byte big-endian.

| Kind | Name | Payload |
|---|---|---|
| 0 | HELLO | the swarm id (32 raw bytes), then the sender's listening port (2 bytes) |
| 1 | BITFIELD | one bit per piece: bit `0x80 >> (i % 8)` of byte `i / 8` is set when the sender has piece *i*; spare bits 0 |
| 2 | HAVE | a piece index |
| 3 | REQUEST | a piece index and a block index |
| 4 | BLOCK | a piece index, a block index, then the block's bytes |
| 5 | BUSY | a piece index and a block index |
| 6 | CHOKE | nothing |
| 7 | UNCHOKE | nothing |

Block *b* of a piece is its 16384 bytes from `b * 16384`; the last block of a piece is shorter when it
must be. A frame is at most 9 + 16384 bytes long.

### A connection

1. The side that dials sends HELLO, then BITFIELD.
2. The side that accepts reads that HELLO, which names the swarm, and answers with its own HELLO and
   BITFIELD. A first frame that is not a HELLO of a swarm it shares, or no HELLO within the request
   timeout, closes the connection.
3. Both sides start choked: neither serves the other until it sends UNCHOKE.
4. Then any order: HAVE when a piece is checked and saved, REQUEST for blocks of announced pieces
   (only to a side that does not choke), BLOCK or BUSY in answer, CHOKE and UNCHOKE.

### What closes a connection

- a frame length of 0 or over 9 + 16384, an unknown kind, or a payload of the wrong length;
- a HELLO or BITFIELD after the first two frames, or an index past the last piece;
- a REQUEST for a piece the sender did not announce, or for a block past the piece's last.

### What bans a peer

A BLOCK that answers no request or has the wrong length, and a piece whose blocks do not match its
hash, which bans every peer that sent a block of it. A banned peer, its IP address and listening port,
is not dialed again, and is closed right after its HELLO when it connects.
