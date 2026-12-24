# Build environment for CPython on mainline AROS x86_64 (ABIv1). Source it
# from the repository root:  . mainline/scripts/env.sh
#
# Required:
#   AROS_TOOLCHAIN  directory with the mainline x86_64-aros-gcc (GCC 10.5.0)
#   AROS_SDK        the Developer directory of a mainline nightly. Use a
#                   nightly of 2026-11-24 or later: struct Process changed then,
#                   and a program works only on nightlies from the same side.
# Optional: WORK (default ./work/mainline), BUILD_PYTHON (a host Python 3.14)
for v in AROS_TOOLCHAIN AROS_SDK; do
    eval "[ -n \"\$$v\" ]" || { echo "set $v (see mainline/README.md)" >&2; return 1 2>/dev/null || exit 1; }
done
export REPO="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")/../.." && pwd)"
export WORK="${WORK:-$REPO/work/mainline}"
export PATH="$REPO/mainline/scripts/bin:$AROS_TOOLCHAIN:$PATH"
export CC=aros-v1-gcc CXX=aros-v1-g++
export AR=x86_64-aros-ar RANLIB=x86_64-aros-ranlib READELF=x86_64-aros-readelf
export AROS_ABI=abiv1
export AROS_ABI_MAJOR=-1          # ENV:ABI on mainline systems
export DEPS="$WORK/deps"          # static OpenSSL, liblzma, SQLite
export BUILD_PYTHON="${BUILD_PYTHON:-$(command -v python3.14)}"
export PY_VER=3.14.7
export SRC="$WORK/src/Python-$PY_VER"
export BUILD_DIR="$WORK/build"
export MAKE="${MAKE:-$(command -v gmake || command -v make)}"
# A fixed build time (2026-12-24 00:00 UTC) for __DATE__, __TIME__ and OpenSSL.
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-1798070400}"
