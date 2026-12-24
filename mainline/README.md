# CPython for mainline AROS x86_64 (ABIv1)

The build tree for mainline AROS. It is separate from the ABIv11 build in the
repository root because the two systems differ where CPython touches them:

| | ABIv11 | mainline (ABIv1) |
|---|---|---|
| Sockets and files | numbers overlap; own calls for sockets | one descriptor table |
| Sockets in threads | main thread only | every thread, one `bsdsocket.library` base each |
| Random numbers | CPU jitter (jitterentropy) | `getentropy()` |
| C recursion limit | CPython's guess | the task's real stack |

Patches are in `patches/cpython` (applied to CPython 3.14.7 in order), one
change each with its reason. `config/config.site` holds the answers for the
cross-configure.

## Build

Needed: the mainline x86_64-aros GCC 10.5.0, the `Developer` directory of a
mainline nightly, a host Python 3.14, GNU make 4, perl. Release r3 used the SDK
of the official nightly of 2026-12-14.

```sh
export AROS_TOOLCHAIN=...     # directory with x86_64-aros-gcc
export AROS_SDK=...           # .../Developer of the nightly
mainline/scripts/fetch-sources.sh
mainline/scripts/prepare-source.sh
mainline/scripts/build-deps.sh       # OpenSSL, liblzma, SQLite (static)
mainline/scripts/configure.sh
mainline/scripts/build.sh
mainline/scripts/build-package.sh    # archives in work/mainline/dist
```

Use an SDK from a nightly of 2026-11-24 or later. `struct Process` changed on
that day, and a program works only on nightlies from the same side of it.

Two builds in different directories give the same files. With `RELEASE=1`,
`build-package.sh` refuses an interpreter that differs from
`package/interpreter-provenance.txt`.

## Test

In the package: `basic-test.py` (files, SQLite, compression, imports),
`platform-test.py` (descriptors, sockets in threads, stack limits, TLS),
`install-test.py`, `workerfirst-test.py`, `wheel-test.py`. Results for the
release are in `package/ACCEPTANCE.txt`.
