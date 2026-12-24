#!/bin/zsh
# Build CPython in $BUILD_DIR (after configure.sh), then install it into
# $WORK/install for packaging.
set -e
cd "$(dirname "$0")/../.."
. mainline/scripts/env.sh
cd "$BUILD_DIR"
"$MAKE" -j8 "$@"
rm -rf "$WORK/install"
"$MAKE" install DESTDIR="$WORK/install" > install.log
shasum -a 256 python.exe
