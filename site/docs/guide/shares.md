# Shared folders

A share is a folder kept in step on every machine that follows it. One machine owns it: what is in its
folder is what the share holds. Followers get every file, and follow every change, by themselves.

## Owning a share

Put the folder in `~/svorm/` and make it a share:

```console
$ mkdir -p ~/svorm/photos && cp -r ~/Pictures/2026 ~/svorm/photos/
$ SWARM_TRACKER=http://192.168.1.10:18480 svorm share photos
svorm:7d1c0f52b6e04a8f9c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f60718293a4b5c6d7@http://192.168.1.10:18480
$ svorm peer
```

`share` makes a key pair in `~/svorm/photos/.svorm/` and prints the share's **link**: `svorm:`, the public
key, `@`, and the tracker. Give the link to whoever should follow the share. The secret key stays in
`~/svorm/photos/.svorm/secret`, readable by you only: whoever has it can change the share.

`svorm peer` runs the share. Every 5 seconds it looks through the folder, subfolders included. A file
that is new or changed is hashed once it has not changed for 5 seconds, so one being copied in is
not shared half. When the files differ from the last version, the peer signs the next version of the
share's **index** (every file's path, size and piece hashes) and puts it on the tracker.

## Following a share

```console
$ svorm follow 'svorm:7d1c…c6d7@http://192.168.1.10:18480' photos
~/svorm/photos follows the share: `svorm peer` keeps it in step
$ svorm peer
```

The follower asks the tracker for the share's version every 10 seconds. It takes a newer index only
when the owner's signature on it verifies, and then:

- downloads the files it lacks, each a swarm of its own, from the owner and the other followers; a
  file appears in the folder only whole and checked;
- replaces a file the owner changed, and deletes one the owner removed;
- makes empty files at once.

A follower serves what it has to the others, so a share stays available while the owner is offline,
as long as one follower with the files is running.

## Conflicts

A follower only ever replaces or deletes a file **it put there itself and that nobody changed since**.
Anything else in the way, a file you edited or one that was there before, is left alone and counted
as a conflict on the screen's line for the share. A file already there with exactly the right content
is simply taken as the follower's own.

## On disk

| Path | Holds |
|---|---|
| `~/svorm/NAME/` | the share's files |
| `~/svorm/NAME/.svorm/share.json` | the share's key and tracker |
| `~/svorm/NAME/.svorm/secret` | the owner's secret key (the owner only) |
| `~/svorm/NAME/.svorm/index.json` | the latest signed index |
| `~/svorm/NAME/.svorm/files.json` | the files svorm hashed or put in place, with their size and time |
| `~/svorm/NAME/.svorm/parts/` | pieces of files being downloaded |

`.svorm` is never part of the share. Copying a share's folder with its `.svorm/secret` copies the
right to change the share.

## The tracker

The tracker keeps the latest signed index of each share, and takes a new one only when its signature
verifies with the share's key and its version is newer. It cannot change a share, and it never sees
the files. A tracker that started again has no shares: the owner, or any follower, puts the index
back within 10 seconds.

## Limits

- A share has one owner. A follower's changes stay its own; there is no syncing back.
- Paths are at most 1024 bytes, and `\` and control characters are not allowed in them. Files with
  such paths are left out of the share.
- Each file is its own swarm and announces on its own, so a share of very many files makes many
  announces.
- A file's piece size grows with it so that it has at most 2048 pieces, up to 1 MiB pieces.
