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

A tracker URL is `http://` or `https://`, a host, an optional port and an optional path:
`https://tracker.example.org`. Run the tracker anywhere every peer can reach; it uses little memory and
no disk. [Running a tracker](tracker.md) shows a server with HTTPS.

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

## Encryption

Everything between peers goes over TLS. Each peer makes a self-signed certificate once and keeps it in
`~/svorm/.svorm/`, with its key readable by you only. The certificate's SHA-256, its **pin**, is the
peer's identity: a peer announces its pin with every swarm, the tracker lists it, and a peer dials
another only when the certificate it is shown has the pin the tracker listed. Someone between two
peers sees only encrypted bytes, and cannot pose as either.

The pins come from the tracker, so the tracker is what vouches for them. Use an `https://` tracker when
the network between a peer and the tracker is not to be trusted. A new certificate is a new identity:
delete `~/svorm/.svorm/` and the peer makes another at its next start.

## What is not there yet

- Anyone who has a swarm file or a share's link can join it: encryption keeps the bytes from those
  in between, not from members.
- The catalog is open: anyone who uses the tracker sees the names and sizes of the files peers offer,
  and can get them. Keep a file out of it by sharing it with `svorm peer NAME...` or in a share.
- Anyone announcing from the same IP address as a peer can replace its pin at the tracker, which stops
  others from reaching that peer until it announces again (at most one interval).
- Peers need a tracker: there is no DHT or peer exchange.
- A peer does not notice when the tracker lists it to itself under another address; the connection
  just carries nothing.
