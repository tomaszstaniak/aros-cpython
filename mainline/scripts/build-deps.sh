#!/bin/zsh
# Static libraries linked into the interpreter, into $DEPS:
#   OpenSSL 4.0.1   _ssl, _hashlib. The nightly's contrib build has no thread
#                   support, which the ssl module requires.
#   liblzma 5.8.3   lzma. The nightly's lzma.library cannot read or write .xz.
#   SQLite 3.53.4   sqlite3. The nightly's contrib build is not thread-safe, and
#                   the sqlite3 module releases the GIL during queries.
set -e
cd "$(dirname "$0")/../.."
. mainline/scripts/env.sh
DL="$WORK/downloads"; D="$WORK/deps-src"; O="$WORK/deps-obj"
mkdir -p "$D" "$O" "$DEPS/lib" "$DEPS/include"

S="$D/openssl-4.0.1"
if [ ! -d "$S" ]; then
    tar -C "$D" -xzf "$DL/openssl-4.0.1.tar.gz"
    patch -d "$S" -p1 -s < mainline/patches/openssl-4.0.1-abiv1.diff
fi
B="$O/openssl"; rm -rf "$B"; mkdir -p "$B"
# The prefix is compiled into the library, so it is /Python and the install
# goes to a staging directory. An undeclared function would lose the upper
# half of a returned pointer, so it is an error.
DEST="$WORK/openssl-dest"; rm -rf "$DEST"
( cd "$B" && AROS_CFLAGS="-O2 -Werror=implicit-function-declaration" \
    "$S/Configure" aros-v1-x86_64 threads no-ssl3 no-asm no-shared no-tests \
        no-apps no-docs no-dso --with-rand-seed=getrandom \
        --prefix=/Python --libdir=lib --openssldir=/Python/ssl \
  && "$MAKE" -j8 build_libs && "$MAKE" install_dev DESTDIR="$DEST" )
rm -rf "$DEPS/include/openssl"
cp -R "$DEST/Python/include/openssl" "$DEPS/include/"
cp "$DEST/Python/lib/libssl.a" "$DEST/Python/lib/libcrypto.a" "$DEPS/lib/"

X="$D/xz-5.8.3"
[ -d "$X" ] || tar -C "$D" -xzf "$DL/xz-5.8.3.tar.gz"
B="$O/xz"; rm -rf "$B"; mkdir -p "$B"
( cd "$B" && CFLAGS="-O2" "$X/configure" --host=x86_64-aros \
    --build="$(sh "$X/build-aux/config.guess")" \
    --prefix="$DEPS" --disable-shared --enable-static --disable-threads \
    --disable-xz --disable-xzdec --disable-lzmadec --disable-lzmainfo \
    --disable-lzma-links --disable-scripts --disable-doc --disable-nls \
    --disable-microlzma --disable-lzip-decoder \
  && "$MAKE" -j8 -C src/liblzma && "$MAKE" -C src/liblzma install )
# SQLite: no shared memory, mmap() or dlopen() on AROS, so no WAL journal, no
# memory-mapped files and no loadable extensions.
Q="$D/sqlite-autoconf-3530400"
if [ ! -d "$Q" ]; then
    tar -C "$D" -xzf "$DL/sqlite-autoconf-3530400.tar.gz"
    patch -d "$Q" -p1 -s < mainline/patches/sqlite-3.53.4-abiv1.diff
fi
rm -rf "$O/sqlite"; mkdir -p "$O/sqlite"
aros-v1-gcc -c -O2 -nix -Werror=implicit-function-declaration \
    -DSQLITE_THREADSAFE=1 -DSQLITE_OMIT_WAL -DSQLITE_MAX_MMAP_SIZE=0 \
    -DSQLITE_OMIT_LOAD_EXTENSION -DSQLITE_ENABLE_FTS5 -DSQLITE_ENABLE_RTREE \
    -DSQLITE_ENABLE_MATH_FUNCTIONS "$Q/sqlite3.c" -o "$O/sqlite/sqlite3.o"
rm -f "$DEPS/lib/libsqlite3.a"
x86_64-aros-ar rcs "$DEPS/lib/libsqlite3.a" "$O/sqlite/sqlite3.o"
cp "$Q/sqlite3.h" "$DEPS/include/"
echo "dependencies in $DEPS"
