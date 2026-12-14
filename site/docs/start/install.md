# Installing

svorm is one static file for Linux on x86-64, ARM64 (aarch64) or RISC-V 64, with nothing else to install.

## A release

Download it from the [releases](https://github.com/d4n-larsson/svorm/releases), check it against
`SHA256SUMS` and put it on your `PATH`:

```console
$ gh release download -R d4n-larsson/svorm -p svorm-linux-x86_64 -p SHA256SUMS
$ sha256sum --check --ignore-missing SHA256SUMS
svorm-linux-x86_64: OK
$ install -m 755 svorm-linux-x86_64 ~/.local/bin/svorm
$ svorm version
svorm 0.1.0
```

Without `gh`, take the files from the release page, or with curl:

```console
$ curl -LO https://github.com/d4n-larsson/svorm/releases/latest/download/svorm-linux-x86_64
$ curl -LO https://github.com/d4n-larsson/svorm/releases/latest/download/SHA256SUMS
```

For an ARM or RISC-V machine, take `svorm-linux-aarch64` or `svorm-linux-riscv64`. Copy the same file to
every machine that shares files.

## From source

svorm is written in [vo](https://github.com/d4n-larsson/volang) and builds with vo 0.35 or later. Get vo
from its [releases](https://github.com/d4n-larsson/volang/releases) the same way, then:

```console
$ git clone https://github.com/d4n-larsson/svorm
$ cd svorm
$ vo build -o build/svorm src/main.vo
```

With [voke](https://github.com/d4n-larsson/voke), `voke build` does the same and rebuilds only when a
source changed. `vo build --base vo-linux-aarch64` builds for another architecture, given that
architecture's vo of the same version.

## Checking it

```console
$ vo test src/main.vo
$ vo spec status src/main.vo
```

Every test should pass. `vo spec status` runs the tests that prove each requirement of
[src/vo.spec](https://github.com/d4n-larsson/svorm/blob/main/src/vo.spec), what svorm must do.
