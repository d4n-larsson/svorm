# A first swarm

This page shares a file between two peers on one machine, in three terminals. Every svorm command
works in the `data/` directory of the directory it runs in, so each peer gets a directory of its own.

## Make the swarm file

Put the file in a seeder's `data/` and make its swarm file:

```console
$ mkdir -p seed/data get/data
$ cp ~/Downloads/debian.iso seed/data/
$ cd seed
$ svorm make debian.iso
47fff4c1a1537ba9201af744e6344de69c972f4ec9ca913c4c28e613aacca3c1
```

`make` writes `data/debian.iso.swarm` and prints the swarm id. The swarm file names the file, its size,
the SHA-256 hash of every piece and the tracker; the id is the hash of the piece hashes, so it names
exactly this content.

```json title="data/debian.iso.swarm"
{
  "name": "debian.iso",
  "size": 7340032,
  "piece_size": 262144,
  "pieces": ["8a39d2ab…", "…"],
  "tracker": "http://127.0.0.1:18480",
  "id": "47fff4c1a1537ba9201af744e6344de69c972f4ec9ca913c4c28e613aacca3c1"
}
```

Pieces are 256 KiB unless you ask for another power of two from 16 KiB to 1 MiB:
`svorm make debian.iso 1048576`.

## Start the tracker

In a second terminal:

```console
$ svorm tracker
```

The tracker listens on port 18480. It knows nothing about files: it only tells the peers of a swarm
about each other.

## Seed and get

Back in the first terminal, start the seeder:

```console
$ svorm peer debian.iso
```

Give the swarm file, and only the swarm file, to the getter, and start it in a third terminal:

```console
$ cp seed/data/debian.iso.swarm get/data/
$ cd get
$ svorm peer
```

The getter announces to the tracker, connects to the seeder and downloads. Its pieces wait in
`data/.debian.iso.parts/`; once every piece is in and checked, `data/debian.iso` appears, and the getter
goes on serving it. Ctrl-C stops a peer, which tells the tracker it leaves.

!!! tip "Stopping and starting again"
    A peer killed in the middle, even with `kill -9`, keeps every piece it had: a piece is on disk
    before the peer tells anyone it has it. Started again, it checks what it has against the hashes
    and asks only for the rest.

## Many files

`svorm peer` with no NAME shares every `data/*.swarm`, all on one port, and `svorm peer a.iso b.tar`
shares just those. Next: [across machines](../guide/network.md).
