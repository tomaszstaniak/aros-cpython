"""Interpreter, files and the built-in modules in one short run.

Run:  python /Python/tests/basic-test.py
"""
import importlib, os, shutil, sys, sysconfig, tempfile, time
bad = 0


def check(name, fn):
    global bad
    try:
        r = fn()
        ok, detail = r if isinstance(r, tuple) else (bool(r), "")
    except BaseException as e:
        ok, detail = False, "%s: %s" % (type(e).__name__, e)
    bad += not ok
    print("%s %-16s %s" % ("PASS" if ok else "FAIL", name, detail), flush=True)


print(sys.version, sysconfig.get_platform(), "tty=%s" % sys.stdout.isatty(), flush=True)


def files():
    d = tempfile.mkdtemp(dir="/RAM")
    os.makedirs(d + "/a/b")
    blob = os.urandom(300000)
    open(d + "/a/b/f", "wb").write(blob)
    with open(d + "/t.txt", "w", encoding="utf-8") as f:
        f.write("zażółć\n" * 3)
    os.rename(d + "/a", d + "/c")
    shutil.copytree(d + "/c", d + "/e")
    with open(d + "/e/b/f", "r+b") as f:
        f.seek(100)
        f.write(b"XY")
        f.truncate(200)
    ok = (open(d + "/c/b/f", "rb").read() == blob
          and open(d + "/e/b/f", "rb").read() == blob[:100] + b"XY" + blob[102:200]
          and open(d + "/t.txt", encoding="utf-8").readlines() == ["zażółć\n"] * 3
          and sorted(os.listdir(d)) == ["c", "e", "t.txt"]
          and abs(os.stat(d + "/t.txt").st_mtime - time.time()) < 120)
    shutil.rmtree(d)
    return ok and not os.path.exists(d)


def sqlite():
    import sqlite3
    p = "/RAM/basic-test.db"
    if os.path.exists(p):
        os.remove(p)
    c = sqlite3.connect(p)
    c.execute("create table t(a integer primary key, b text)")
    with c:
        c.executemany("insert into t(b) values(?)", [("wiersz %d" % i,) for i in range(500)])
    try:
        with c:
            c.execute("delete from t")
            raise KeyError
    except KeyError:
        pass
    c.close()
    c = sqlite3.connect(p)
    r = c.execute("select count(*), max(b) from t where a > 100").fetchone()
    i = c.execute("pragma integrity_check").fetchone()[0]
    c.close()
    os.remove(p)
    return r == (400, "wiersz 499") and i == "ok", "%s %r" % (sqlite3.sqlite_version, r)


def sqlite_threads():
    """Two threads, two databases, at the same time; then one database."""
    import sqlite3, threading
    out = {}

    def w(i, p):
        try:
            c = sqlite3.connect(p, timeout=60)
            c.execute("create table if not exists t(w integer, n integer)")
            for n in range(15):
                with c:
                    c.executemany("insert into t values(?,?)", [(i, n)] * 20)
            c.close()
            out[i] = "ok"
        except BaseException as e:
            out[i] = repr(e)
    counts = []
    for paths in (["/RAM/bt0.db", "/RAM/bt1.db"], ["/RAM/bt2.db"] * 2):
        ts = [threading.Thread(target=w, args=(i, p), daemon=True) for i, p in enumerate(paths)]
        [t.start() for t in ts]
        [t.join(120) for t in ts]
        for p in sorted(set(paths)):
            c = sqlite3.connect(p)
            counts.append(c.execute("select count(*) from t").fetchone()[0])
            counts.append(c.execute("pragma integrity_check").fetchone()[0])
            c.close()
            os.remove(p)
    return (counts == [300, "ok", 300, "ok", 600, "ok"] and sqlite3.threadsafety == 3,
            "%r %r threadsafety=%d" % (counts, out, sqlite3.threadsafety))


def codecs():
    import bz2, gzip, io, lzma, tarfile, zipfile, zlib
    data = b"AROS " * 20000 + os.urandom(3000)
    done = [m.__name__ for m in (zlib, gzip, bz2, lzma) if m.decompress(m.compress(data)) == data]
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("x", data)
    if zipfile.ZipFile(b).read("x") == data:
        done.append("zipfile")
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:xz") as t:
        i = tarfile.TarInfo("x")
        i.size = len(data)
        t.addfile(i, io.BytesIO(data))
    b.seek(0)
    if tarfile.open(fileobj=b).extractfile("x").read() == data:
        done.append("tar.xz")
    return len(done) == 6, " ".join(done)


def digests():
    import hashlib, ssl
    return (hashlib.sha256(b"abc").hexdigest().startswith("ba7816bf8f01cfea")
            and hashlib.new("sha512_256", b"abc").hexdigest().startswith("53048e2681941ef9")), ssl.OPENSSL_VERSION


def times():
    t = time.localtime()
    a = time.monotonic()
    time.sleep(0.5)
    b = time.monotonic() - a
    return 0.4 < b < 2 and isinstance(t.tm_zone, str), "sleep(0.5) took %.2f s, tm_zone %r, clock step %g" % (
        b, t.tm_zone, time.get_clock_info("monotonic").resolution)


def imports():
    ok, no = 0, []
    skip = {"antigravity", "this", "idlelib", "turtledemo", "turtle"}
    for n in sorted(sys.stdlib_module_names - skip):
        if n.startswith("_"):
            continue
        try:
            importlib.import_module(n)
            ok += 1
        except ImportError:
            no.append(n)
    # Not built for AROS, or for another system only.
    expected = {"ctypes", "curses", "dbm", "mmap", "msvcrt", "nt", "posixshmem", "pty", "readline", "resource",
                "syslog", "termios", "tkinter", "tty", "winreg", "winsound"}
    return not set(no) - expected, "%d imported, not available: %s" % (ok, " ".join(no))


check("files", files)
check("sqlite3", sqlite)
check("sqlite3 threads", sqlite_threads)
check("codecs", codecs)
check("digests", digests)
check("time", times)
check("os.system", lambda: os.system("Echo hi >NIL:") == 0)
check("imports", imports)
print("SUMMARY %d failed" % bad, flush=True)
sys.exit(1 if bad else 0)
