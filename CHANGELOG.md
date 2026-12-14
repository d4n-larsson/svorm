# Changelog

Each release's section is its notes on GitHub. Binaries for Linux on x86-64, ARM64 and RISC-V 64 are
on each [release](https://github.com/d4n-larsson/svorm/releases), with `SHA256SUMS`.

## Unreleased

- **A tracker image.** Each release publishes the tracker as a container image,
  `ghcr.io/d4n-larsson/svorm`, for the three architectures. The guide has a new page, *Running a
  tracker*, with HTTPS through Caddy.
- **`SWARM_BEHIND_PROXY=1`** makes a tracker behind a reverse proxy take each peer's address from
  `X-Forwarded-For`; before, every peer behind a proxy was listed at the proxy's address.

## 0.3.0

- **The app.** `svorm` with no command opens full screen: Files (what you share and get, with each
  file's details), Browse (the tracker's catalog: `/` filters, Enter gets), Shares (`n` makes one, `f`
  follows a link) and Settings (the tracker, the port, and *run a tracker here*). Without a terminal it
  runs as `svorm peer`.
- **`~/svorm/`.** Everything lives in `~/svorm/` under the home directory instead of `./data/`, so svorm
  works from anywhere. Move the files of `./data/` to `~/svorm/` once. The peer's certificate is in
  `~/svorm/.svorm/`.
- **Settings are kept** in `~/svorm/.svorm/settings.json`; `SWARM_TRACKER` and `SWARM_PORT` count
  instead when set.
- **Faster connections.** Built with vo 0.36.0, whose pinned TLS dial no longer waits for the
  handshake: two peers that dial each other at once used to wait 1.5 s on each other.
- **A tracker in a container for development:** `docker compose up -d` (see `compose.yaml`).

## 0.2.0

- **Share by putting a file in `data/`.** `svorm peer` with no NAME watches `data/`: a new file is
  hashed and shared once it has been still for 5 seconds, a changed one is shared as its new content,
  and a deleted one stops being shared. No `make` needed.
- **The tracker's catalog.** A peer with a whole file offers its swarm file to the tracker;
  `svorm files` lists the files peers have, and `svorm get NAME` writes `data/NAME.swarm` for the
  running peer to download. A share's files are never offered.
- **Encryption.** Peers talk over TLS. Each peer makes a self-signed certificate once in
  `data/.svorm-peer/`; its fingerprint (pin) goes with every announce, the tracker lists it, and a peer
  dials another only when its certificate has that pin. Not compatible with 0.1.0 peers or trackers.
- Built with vo 0.35.0, the first with pinned TLS and a TLS accept that does not wait for the handshake.

## 0.1.0

The first release.

- **Files.** `svorm make NAME` cuts a file into pieces and writes a swarm file with their SHA-256
  hashes; `svorm tracker` brings peers together; `svorm peer` shares any number of files on one port.
- **The protocol.** 16 KiB blocks, rarest first, endgame, tit-for-tat choking (4 uploads per file),
  every piece checked against its hash, and bans for peers that send bad data. A slow peer that keeps
  sending is never dropped.
- **Across machines.** The tracker takes each peer's IP from its connection and lists peers by IP and
  port. `SWARM_TRACKER` names the tracker in a swarm file, `SWARM_PORT` fixes a peer's port for
  forwarding.
- **Shared folders.** `svorm share NAME` makes `data/NAME/` a share and prints its link;
  `svorm follow LINK NAME` follows it. The owner's changes are signed (Ed25519) and followers keep the
  folder in step, never touching a file they did not put there.
- **A live screen** on a terminal: one file's details, or a line for each file and share.
- `svorm version`.

Built with vo 0.33.0.
