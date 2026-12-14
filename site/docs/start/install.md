# Installing

svorm is built from source with [vo](https://github.com/d4n-larsson/volang) 0.32 or later. It runs on
Linux.

## vo

Download vo from its [releases](https://github.com/d4n-larsson/volang/releases), check it against
`SHA256SUMS` and put it on your `PATH`:

```console
$ gh release download v0.32.0 -R d4n-larsson/volang -p vo-linux-x86_64 -p SHA256SUMS
$ sha256sum --check --ignore-missing SHA256SUMS
vo-linux-x86_64: OK
$ install -m 755 vo-linux-x86_64 ~/.local/bin/vo
```

There are builds for `aarch64` and `riscv64` too.

## svorm

```console
$ git clone https://github.com/d4n-larsson/svorm
$ cd svorm
$ vo build -o build/svorm src/main.vo
```

With [voke](https://github.com/d4n-larsson/voke), `voke build` does the same and rebuilds only when a
source changed. `build/svorm` is one file with nothing else to install: copy it to every machine that
shares files.

## Checking it

```console
$ vo test src/main.vo
$ vo spec status src/main.vo
```

Every test should pass. `vo spec status` runs the tests that prove each requirement of
[src/vo.spec](https://github.com/d4n-larsson/svorm/blob/main/src/vo.spec), what svorm must do.
