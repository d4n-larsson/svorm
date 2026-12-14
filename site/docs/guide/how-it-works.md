# How it works

## A file and its swarm

`make` cuts a file into pieces of the same size (the last one may be shorter) and hashes each with
SHA-256. The swarm id is the SHA-256 of all the piece hashes in order, so two swarm files with the same
id describe the same bytes, whatever the file is called. The peers that share one file form its
swarm.

## The tracker

The tracker is a small HTTP server that keeps, for each swarm id, the peers that announced it: their IP
address, as the tracker sees the connection, their listening port, the pin of their certificate, and how
many bytes they still lack.

A peer announces when it starts, then every 30 seconds, and once more when it stops. Each answer lists
up to 50 other peers of the swarm. A peer that has not announced for three intervals is forgotten. The
tracker never sees file data; it only brings peers together.

## The catalog

A peer that has a whole file offers its swarm file to the tracker. `svorm files` lists the files that at
least one peer still announces, and `svorm get NAME` fetches a swarm file from there, checked as any
swarm file is. A peer given no NAME also watches its `~/svorm/`, so putting a file there is all it takes to
share it; see [A first swarm](../start/first-swarm.md).

## Peers

Peers talk over TLS. A peer dials another only when that peer's certificate has the pin the tracker
listed, so the connection is encrypted and goes to the peer the tracker meant.

Each peer dials the peers the tracker lists, one each step so that one that never answers does not hold
up the rest. A peer that connects to it says in its first message which swarm it wants, so one port
serves all the files a peer shares.

Both sides then say which pieces they have. From then on a peer:

- **asks for blocks,** 16 KiB each, up to 16 waiting on each connection. It finishes the pieces it
  started before it starts another, and starts the piece that the fewest of its connected peers have
  (*rarest first*), at random among equals, so that no piece disappears from the swarm.
- **checks every piece** when its last block comes. A good piece is written to disk and then announced
  to every connection with HAVE. A piece that does not match its hash bans every peer that sent a
  block of it, and is asked for again.
- **serves** the blocks it is asked for, to the connections it does not choke.

### Choking

A peer uploads to at most 4 connections of a swarm at a time, and only to ones that lack a piece it has.
Every 10 seconds it picks the 3 that sent it the most since the last pick, so peers that give get, and
one more at random, kept for 30 seconds, so a newcomer with nothing to give gets a start. Once it has
the whole file it picks those it sent the most to instead. A free place between picks goes at once to
a connection that wants one.

### Slow peers and the end

A connection is closed only when no block has come for 10 seconds while a request waited that long, so
a slow peer that keeps sending stays. Its requests go back to be asked of others.

When every missing piece has been started, the peer asks every connection that has them for the blocks
still missing (*endgame*). The first copy of a block counts and later ones are dropped, so one slow peer
does not hold up the end.

## On disk

| Path | Holds |
|---|---|
| `~/svorm/NAME` | the file, only ever whole |
| `~/svorm/NAME.swarm` | its swarm file |
| `~/svorm/.NAME.parts/` | the pieces checked so far, until the file is whole |

At start a peer checks `~/svorm/NAME` and the parts against the hashes, so it knows what it has. When the
last piece is in, it puts the file together, replaces `~/svorm/NAME` with it and removes the parts.

## Bans

A peer bans another for a block it did not ask for, a block of the wrong length, or a piece that does
not match its hash. A banned peer, its IP address and listening port, is not dialed again and is closed
as soon as it says who it is, until the peer stops.

The rules are listed one per line, each with the tests that prove it, in
[src/vo.spec](https://github.com/d4n-larsson/svorm/blob/main/src/vo.spec). The wire format is on
[The protocol](../reference/protocol.md).
