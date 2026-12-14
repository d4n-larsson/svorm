# Changelog

Each release's section is its notes on GitHub. Binaries for Linux on x86-64, ARM64 and RISC-V 64 are
on each [release](https://github.com/d4n-larsson/svorm/releases), with `SHA256SUMS`.

## Unreleased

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
