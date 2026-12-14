# A first swarm

This page shares a file between two peers on one machine, in three terminals. Every svorm command
works in the `data/` directory of the directory it runs in, so each peer gets a directory of its own.

## Start a tracker and two peers

```console
$ svorm tracker
```

The tracker listens on port 18480. It brings peers together and keeps a catalog of the files they
offer; it never sees file data.

In a second and a third terminal:

```console
$ mkdir -p alice bob
$ cd alice && svorm peer
```

```console
$ cd bob && svorm peer
```

A peer started without a NAME shares everything in its `data/`, which it makes when there is none, and
keeps watching it.

## Share a file: put it in data/

```console
$ cp ~/Downloads/debian.iso alice/data/
```

That is all. Within about 10 seconds Alice's peer has hashed the file, written
`data/debian.iso.swarm`, and offered it to the tracker's catalog:

```console
$ cd bob && svorm files
NAME              SIZE  PEERS  ID
debian.iso     7.0 MiB      1  47fff4c1a1537ba9201af744e6344de69c972f4ec9ca913c4c28e613aacca3c1
```

A file is hashed only once it has not changed for 5 seconds, so one still being copied in is not
shared half. Change it later and it is shared as its new content; delete it and it stops being shared.

## Get it

```console
$ cd bob && svorm get debian.iso
data/debian.iso.swarm: `svorm peer` downloads data/debian.iso
```

`get` writes the file's swarm file, its name, size and the SHA-256 of every piece, from the catalog.
Bob's running peer notices it within 5 seconds and downloads the pieces from Alice. They wait in
`data/.debian.iso.parts/`; once every piece is in and checked, `data/debian.iso` appears, and Bob's peer
goes on serving it to anyone else who gets it.

!!! tip "Stopping and starting again"
    A peer killed in the middle, even with `kill -9`, keeps every piece it had: a piece is on disk
    before the peer tells anyone it has it. Started again, it checks what it has against the hashes
    and asks only for the rest.

## Swarm files by hand

The catalog is open to anyone who uses the tracker. To hand a file only to someone you choose, make its
swarm file yourself and send them that, and have them put it in their `data/`:

```console
$ svorm make debian.iso
47fff4c1a1537ba9201af744e6344de69c972f4ec9ca913c4c28e613aacca3c1
```

A running peer of theirs downloads it as it would after `get`. To keep a whole folder in step on other
machines instead, see [Shared folders](../guide/shares.md). Next: [across machines](../guide/network.md).
