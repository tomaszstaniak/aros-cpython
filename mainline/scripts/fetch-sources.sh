#!/bin/sh
# Download every input in mainline/sources.txt into $WORK/downloads and check it.
set -e
cd "$(dirname "$0")/../.."
WORK="${WORK:-$PWD/work/mainline}"
mkdir -p "$WORK/downloads"
grep -v '^#' mainline/sources.txt | while read -r file sum url; do
    [ -n "$file" ] || continue
    out="$WORK/downloads/$file"
    [ -f "$out" ] || curl -fL --retry 3 -o "$out" "$url"
    echo "$sum  $out" | shasum -a 256 -c -
done
