# A first swarm

svorm is one program. Run it on two machines (or as two users on one), and share a file between them.

## Start it

```console
$ svorm
```

svorm opens full screen and shares everything in `~/svorm/`, which it makes when there is none. It has
four views: **Files** (what you share and get), **Browse** (what others offer), **Shares** (folders kept
in step) and **Settings**. Tab or the numbers 1 to 4 change the view, `?` shows the keys and `q` quits.

## A tracker

Peers find each other through a tracker. On one machine, open Settings and switch on
**Run a tracker here**:

```text
 svorm   Files   Browse   Shares  [Settings]                                 ↓ 0 B/s  ↑ 0 B/s

  Tracker               http://127.0.0.1:18480
  Port                  a free one   (now 40685; a new port counts from the next start)
▸ Run a tracker here    on: others use http://THIS-MACHINE:18480
  Folder                ~/svorm/
```

On the other machines, set **Tracker** to that machine's address, for example
`http://192.168.1.10:18480`. Settings are kept, so this is done once.

## Share a file: put it in ~/svorm/

```console
$ cp ~/Downloads/holiday.mp4 ~/svorm/
```

That is all. Once the file has not changed for 5 seconds, svorm hashes it, writes
`~/svorm/holiday.mp4.swarm` next to it, and offers it to the tracker's catalog. Change it later and it is
shared as its new content; delete it and it stops being shared.

## Get it: Browse, Enter

On the other machine, open Browse. `/` filters by name; Enter gets the selected file:

```text
 svorm   Files  [Browse]  Shares   Settings                             ↓ 10.4 MiB/s  ↑ 0 B/s

  NAME                                    SIZE  PEERS  HERE
▸ holiday.mp4                          2.9 MiB      1  ✓

 getting holiday.mp4: it shows in Files
```

It shows in Files while it downloads, and appears in `~/svorm/` once every piece is in and checked:

```text
 svorm  [Files]  Browse   Shares   Settings                                  ↓ 0 B/s  ↑ 0 B/s

  NAME                            SIZE    DONE            ↓            ↑  PEERS  NOTE
▸ holiday.mp4                  2.9 MiB  100.0%        0 B/s        0 B/s      1  1 peer
```

Enter on a file shows its details: a map of its pieces and every connection. From then on this machine
serves the file too.

!!! tip "Stopping and starting again"
    Quit any time, even with `kill -9`: a piece is on disk before svorm tells anyone it has it. Started
    again, it checks what it has against the hashes and asks only for the rest.

## A folder in step

In Shares, `n` makes a share of a folder in `~/svorm/` and shows its link; on another machine, `f`
follows it from that link. See [Shared folders](../guide/shares.md).

## Without the screen

Every step has a command, for scripts and servers: `svorm peer` runs the peer without a screen,
`svorm tracker` a tracker, `svorm files` and `svorm get NAME` browse and get. See
[Commands and settings](../reference/commands.md).
