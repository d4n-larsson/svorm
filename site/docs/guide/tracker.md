# Running a tracker

Peers on different networks need a tracker they can all reach: a small server, a VPS or a machine with
a forwarded port. The tracker keeps everything in memory and needs no disk. When it restarts, it
forgets its peers and its catalog, and each peer tells it again at its next announce, within 30 s.

## With Docker

Each release publishes the tracker as a container image for x86-64, ARM64 and RISC-V 64:
`ghcr.io/d4n-larsson/svorm`, tagged with its version (such as `0.4.0`) and `latest`. It holds only the static
`svorm` binary and runs `svorm tracker` as an unprivileged user.

```console
$ docker run -d --name svorm-tracker --restart unless-stopped -p 18480:18480 ghcr.io/d4n-larsson/svorm
$ curl http://localhost:18480/health/live
ok
```

Peers then use `http://HOST:18480`, with HOST the server's name or address: in the app's Settings, or
with `SWARM_TRACKER`.

## With HTTPS

Over the internet, put the tracker behind HTTPS. The tracker hands out each peer's pin, so it is what
vouches for whom a peer connects to: over plain HTTP, someone on the path could swap the pins.
[Caddy](https://caddyserver.com) gets and renews the certificate by itself. With a DNS name
`tracker.example.org` pointing at the server, and ports 80 and 443 open, a `compose.yaml`:

```yaml
services:
  tracker:
    image: ghcr.io/d4n-larsson/svorm:latest
    environment:
      SWARM_BEHIND_PROXY: "1"
    restart: unless-stopped
  caddy:
    image: caddy:2
    ports: ["80:80", "443:443"]
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy-data:/data
    restart: unless-stopped
volumes:
  caddy-data:
```

and a `Caddyfile` beside it:

```
tracker.example.org {
    reverse_proxy tracker:18480
}
```

```console
$ docker compose up -d
$ curl https://tracker.example.org/health/live
ok
```

Peers use `https://tracker.example.org`.

`SWARM_BEHIND_PROXY=1` makes the tracker take each peer's address from the `X-Forwarded-For` header
Caddy adds, instead of from the connection, which comes from Caddy. Without it, every peer would be
listed at Caddy's address and none could reach another.

!!! warning "Only through the proxy"
    With `SWARM_BEHIND_PROXY=1`, the proxy must be the only way to the tracker: the compose file above
    publishes no port of the tracker itself. Anyone who could reach the tracker directly could send
    their own `X-Forwarded-For` and have themselves listed at any address.

## Without Docker

The tracker is the same binary as everything else: `svorm tracker` on any machine every peer can reach,
with port 18480 open. A systemd unit keeps it running:

```ini
[Unit]
Description=svorm tracker
After=network-online.target

[Service]
ExecStart=/usr/local/bin/svorm tracker
DynamicUser=yes
Restart=always

[Install]
WantedBy=multi-user.target
```

## Peers still need their ports

The tracker only introduces peers: the files go directly between them, each on its own port. A peer
behind a home router can download, but others can only reach it when its port is forwarded
([Behind NAT](network.md#behind-nat)).

## Updating

```console
$ docker compose pull && docker compose up -d
```

The new tracker starts empty and fills again as peers announce.
