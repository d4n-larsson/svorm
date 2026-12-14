/// html | div.vo-hero

<p class="vo-hero__meta"><span>SVORM</span><span>VO 0.35</span></p>
<p class="vo-hero__kicker">PEER-TO-PEER FILE SHARING / WRITTEN IN VO</p>

//// html | div.vo-hero__grid

///// html | div.vo-hero__text

# svorm, a swarm with vo in it

svorm shares files the way BitTorrent does, as one full-screen program: put a file in `~/svorm/` to
share it, and find and get what others share in Browse. Every peer downloads the pieces it lacks from
several others at once while it serves the pieces it has.

[Get started](start/first-swarm.md){ .md-button .md-button--primary }
[How it works](guide/how-it-works.md){ .md-button }

/////

///// html | div.vo-hero__code

```text
 svorm   Files  [Browse]  Shares   Settings      ↓ 10.4 MiB/s  ↑ 0 B/s

  NAME                       SIZE  PEERS  HERE
▸ holiday.mp4             2.9 MiB      1  ✓

 getting holiday.mp4: it shows in Files

 ↑↓ select   Enter get   / filter   Tab views
```

/////

////

///

Every piece is checked against its SHA-256 hash, and a peer that sends bad data is banned. One peer
process shares any number of files on one port, and draws a live screen of what it is doing.

/// tab | One file

```text
 svorm  debian.iso                                        downloading 47.6%

 File      ~/svorm/debian.iso  1.4 MiB in 6 pieces of 256.0 KiB
 Progress  ████████████░░░░░░░░░░░░░░ 47.6%  696.8 KiB of 1.4 MiB
 Speed     ↓ 40.2 KiB/s  ↑ 0 B/s   total ↓ 936.8 KiB ↑ 0 B
 Tracker   2 other peers in the swarm  next announce in 0s
 Listening 0.0.0.0:45115  up 30s

 Pieces
 █▓▓█▓█

 Peers  2 connected, 0 banned
   PEER                      HAS  ASKED           ↓           ↑
   127.0.0.1:35901        100.0%     15   480.0 KiB         0 B
   127.0.0.1:35735        100.0%     16   456.8 KiB         0 B

 Ctrl-C stops the peer
```

A download from two slow peers (16 KiB/s each) on one machine. █ a piece it has, ▓ a piece partly
in or asked for, ░ a piece nobody was asked for yet.
///

/// tab | Several files

```text
 svorm  3 files                                                          downloading 1 of 3

 Speed     ↓ 39.8 KiB/s  ↑ 0 B/s   total ↓ 600.8 KiB ↑ 0 B
 Listening 0.0.0.0:33963  up 19s

   FILE                          SIZE    DONE            ↓            ↑  PEERS  TRACKER
   debian.iso                 1.4 MiB   30.1%   39.8 KiB/s        0 B/s      2  2 peers
   notes.txt                 12.4 KiB  100.0%        0 B/s        0 B/s      0  0 peers
   photos-2026.tar           41.2 MiB  100.0%        0 B/s        0 B/s      0  0 peers

 Ctrl-C stops the peer
```

`svorm peer` with no NAME shares everything in `~/svorm/`: here two files it has and one it is
downloading.
///

## What it does

- **One program.** `svorm` opens full screen: Files, Browse, Shares and Settings, and it can run the
  tracker too. Every step also has a command, for scripts and servers.
- **Put a file in `~/svorm/` to share it.** svorm hashes it, shares it and offers it to the tracker's
  catalog; Browse finds and gets it elsewhere.
- **Rarest first.** A peer asks for the pieces fewest of its peers have, so every piece stays in the
  swarm, and finishes the pieces it started before it starts others.
- **16 KiB blocks.** Pieces travel in blocks, so a slow connection that keeps sending is never
  dropped. At the end, the last blocks are asked of every peer that has them.
- **Tit-for-tat.** Each peer uploads to the 4 peers that send it the most, one of them chosen at
  random, so newcomers get a start.
- **Shared folders.** `svorm share photos` turns a folder into a share; whoever follows its link gets
  every file and every change, signed by the owner. A follower never overwrites a file it did not
  put there itself.
- **Safe on disk.** A piece is written before it is announced, so a peer killed and started again
  keeps every piece it had. The file appears in `~/svorm/` only when it is whole.
- **Specified.** What svorm must do, wire protocol included, is
  [one requirement per line](https://github.com/d4n-larsson/svorm/blob/main/src/vo.spec), each proven
  by the tests that name it.
