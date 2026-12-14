#!/bin/sh
# A file from a seeder (SEEDER, a svorm binary for this machine) to a getter (GETTER, any svorm binary,
# with RUNNER in front of it, such as qemu-aarch64), through a tracker on this machine.
# Usage: tools/smoke.sh SEEDER GETTER [RUNNER]
set -e
seeder=$(realpath "$1"); getter=$(realpath "$2"); runner=$3
dir=$(mktemp -d); trap 'kill $pids 2>/dev/null; rm -rf "$dir"' EXIT
# Each peer is its own user: HOME is its directory, so it keeps everything in $dir/ROLE/svorm/.
mkdir -p "$dir/t" "$dir/s/svorm" "$dir/g/svorm"
head -c 3000000 /dev/urandom > "$dir/s/svorm/f.bin"
(cd "$dir/s" && HOME="$dir/s" "$seeder" make f.bin > /dev/null)
cp "$dir/s/svorm/f.bin.swarm" "$dir/g/svorm/"
(cd "$dir/t" && HOME="$dir/t" exec "$seeder" tracker > /dev/null 2>&1) & pids="$!"
sleep 0.5
(cd "$dir/s" && HOME="$dir/s" exec "$seeder" peer > /dev/null 2>&1) & pids="$pids $!"
(cd "$dir/g" && HOME="$dir/g" exec $runner "$getter" peer > /dev/null 2>&1) & pids="$pids $!"
for _ in $(seq 120); do
    if cmp -s "$dir/s/svorm/f.bin" "$dir/g/svorm/f.bin"; then
        echo "smoke: $(basename "$getter") got the file"
        exit 0
    fi
    sleep 0.5
done
echo "smoke: $(basename "$getter") did not get the file in 60 s"
exit 1
