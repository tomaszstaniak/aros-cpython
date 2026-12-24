CPython 3.14.7 for mainline AROS x86_64 (ABIv1) - revision 3
============================================================

Python 3.14.7 for 64-bit mainline AROS, the system of the nightly builds. It
does not run on ABIv11 distributions; they have their own archive.

This is a pre-release for testers and for running scripts.


WHAT YOUR AROS NEEDS
--------------------
1. A mainline pc-x86_64 nightly of 2026-11-24 or later, installed on a hard
   disk. Tested on the nightly of 2026-12-14. On an older nightly python
   crashes at start.
2. The network running (AROSTCP) before python starts, also for scripts that
   do not use it. Set it up once in SYS:Prefs/Network and tick "Start
   networking during system boot".
3. About 60 MB on the disk.


INSTALL
-------
The archive is a ZIP file, to be unpacked on AROS with UnZip. In a Shell
(SYS:Python must not exist yet):

  UnZip >RAM:unzip-log Python-3.14.7-r3-aros-x86_64-abiv1-pc.zip -d RAM:
  Copy RAM:Python-3.14.7-r3-aros-x86_64-abiv1-pc/Python SYS:Python ALL CLONE
  Protect SYS:Python/python +e
  Copy SYS:Python/python C:python CLONE
  Type >>S:User-Startup SYS:Python/S/python-startup

Reboot. The last command adds "Assign Python: SYS:Python" to the startup;
python finds its library through it.

Check it, once the network is up:

  python /Python/tests/basic-test.py
  python /Python/tests/install-test.py

To remove Python: delete SYS:Python and C:python and take the Assign line out
of S:User-Startup.


USING IT
--------
  python                           interactive prompt
  python /RAM/script.py            /RAM/script.py is RAM:script.py
  python /Python/demo/https_verify.py
  python -m pip install --no-index --no-build-isolation \
      --target /Python/lib/python3.14/site-packages <wheel file>

Paths are written the Unix way: /Work/dir/file is Work:dir/file.


WHAT WORKS
----------
Files, JSON, zlib, gzip, bz2, lzma, zip and tar; SQLite; HTTPS with
certificate and host name checks; sockets and TLS in any thread; asyncio
servers and clients; pip with pure-Python wheels.


KNOWN LIMITS
------------
  - Ctrl-C and Break do not stop a running script. A script that does not end
    by itself needs a reboot.
  - A socket belongs to the thread that created or accepted it. Another
    thread gets "Bad file descriptor", so ThreadingHTTPServer does not work.
    HTTPServer, asyncio, and threads that open their own connections do.
  - select() takes sockets only, not files.
  - No subprocess, os.popen or multiprocessing. os.system works.
  - Not available: ctypes, mmap, curses, readline, dbm, tkinter, termios, tty,
    pty, resource, syslog. Extension modules in C cannot be loaded, so wheels
    with compiled parts do not work.
  - SQLite has no WAL journal. A database in use is locked with a directory
    "<database>.lock" beside it; if a program crashed while writing, delete it.
  - Dates after 2038-01-19 cannot be represented: time_t has 32 bits.

ACCEPTANCE.txt has the test results.


REPORTING A PROBLEM
-------------------
https://github.com/tomaszstaniak/aros-cpython/issues
Include the nightly's date, the emulator or hardware, the exact command and
the full text of the error.
