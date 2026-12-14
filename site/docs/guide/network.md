# Across machines

The tracker listens on port 18480 and each peer on a port of its own, both on every network
interface. Peers find each other through the tracker, which takes each peer's IP address from its
connection.

## The tracker's address

The swarm file names its tracker, and `make` writes the one in `SWARM_TRACKER`. Give it an address the
other machines can reach:

```console
$ SWARM_TRACKER=http://192.168.1.10:18480 svorm make debian.iso
```

!!! warning "Not 127.0.0.1"
    A peer that reaches the tracker at 127.0.0.1 is listed as 127.0.0.1, an address that means the
    other machine itself to everyone else. When peers on other machines join, every swarm file must
    name the tracker by its network address.

A tracker URL is `http://` or `https://`, a host, an optional port and an optional path, so a tracker
behind a reverse proxy works too: `https://example.org/svorm`. Run the tracker anywhere every peer can
reach; it uses little memory and no disk.

## Behind NAT

A peer behind a home router can download: it dials out to the peers the tracker lists. Others can only
dial it if the router forwards its port, so pick one with `SWARM_PORT` and forward it:

```console
$ SWARM_PORT=6881 svorm peer
```

Without `SWARM_PORT` a peer takes a free port each time it starts. A peer nobody can reach still gives
back what it downloads, over the connections it opened.

## Limits

| What | Limit |
|---|---|
| peers the tracker lists in one answer | 50, at random when there are more |
| peers the tracker knows | 100000; 64 from one IP address |
| connections of one peer process | 250 in all, 30 for each swarm |
| connections a peer uploads to | 4 for each swarm |
| tracker announces | every 30 s (`SWARM_ANNOUNCE_MS`), 10 s after a failure |

A tracker at its limits answers 429 (too many from one address) or 503 (full).

## What is not there yet

- Traffic is not encrypted, between peers or to an `http://` tracker. The hashes keep the content
  right, not private.
- Peers need a tracker: there is no DHT or peer exchange.
- A peer does not notice when the tracker lists it to itself under another address; the connection
  just carries nothing.
