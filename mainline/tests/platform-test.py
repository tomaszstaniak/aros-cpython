"""Descriptors, sockets in threads, stack limits and TLS on mainline AROS.

Run:  python /Python/tests/platform-test.py [SECTION ...]
Sections: fd thread stack tls tlsleak. Default: all.
One line per check, PASS, FAIL or INFO (a measured behaviour without a
verdict), to stdout and to /RAM/aros-py-platform.log.
"""
import errno, gc, os, select, socket, ssl, sys, threading, time

LOG = open("/RAM/aros-py-platform.log", "a", buffering=1)
count = {"PASS": 0, "FAIL": 0, "INFO": 0}


def emit(kind, name, detail=""):
    count[kind] += 1
    line = "%-4s %-34s %s" % (kind, name, detail)
    print(line, flush=True)
    LOG.write(line + "\n")
    LOG.flush()


def check(name, fn):
    LOG.write("     start %s\n" % name)
    LOG.flush()
    t0 = time.monotonic()
    try:
        r = fn()
        kind, detail = r if isinstance(r, tuple) else ("PASS" if r else "FAIL", "")
    except BaseException as e:
        kind, detail = "FAIL", "%s: %s" % (type(e).__name__, e)
    emit(kind, name, "%s (%.1f s)" % (detail, time.monotonic() - t0))


def in_thread(fn, timeout=60):
    out = {}

    def run():
        try:
            out["r"] = fn()
        except BaseException as e:
            out["e"] = e
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError("thread still running after %d s" % timeout)
    if "e" in out:
        raise out["e"]
    return out["r"]


def verdict(ok, detail):
    return ("PASS" if ok else "FAIL", detail)


def tcp_pair():
    """Two connected sockets, both owned by the calling thread."""
    ls = socket.socket()
    ls.bind(("127.0.0.1", 0))
    ls.listen(1)
    c = socket.socket()
    c.settimeout(10)
    c.connect(ls.getsockname())
    ls.settimeout(10)
    s, _ = ls.accept()
    ls.close()
    return c, s


# --- descriptors -----------------------------------------------------------
def fd_disjoint():
    f = os.open("/RAM/pt-a", os.O_RDWR | os.O_CREAT | os.O_TRUNC)
    s = socket.socket()
    g = os.open("/RAM/pt-b", os.O_RDWR | os.O_CREAT | os.O_TRUNC)
    nums = (f, s.fileno(), g)
    os.write(f, b"file-a")
    os.write(g, b"file-b")
    s.close()
    os.lseek(f, 0, 0)
    os.lseek(g, 0, 0)
    ok = len(set(nums)) == 3 and os.read(f, 9) == b"file-a" and os.read(g, 9) == b"file-b"
    os.close(f)
    os.close(g)
    return verdict(ok and min(nums) > 2, "numbers %r" % (nums,))


def fd_reuse():
    """A number freed by a socket goes to a file and back; no stale owner."""
    reused = 0
    for i in range(100):
        s = socket.socket()
        n = s.fileno()
        s.close()
        f = os.open("/RAM/pt-r", os.O_RDWR | os.O_CREAT | os.O_TRUNC)
        reused += f == n
        data = b"cycle %d" % i
        os.write(f, data)
        os.lseek(f, 0, 0)
        assert os.read(f, 99) == data, "file on a reused number, cycle %d" % i
        os.close(f)
        s = socket.socket()
        assert s.fileno() >= 0
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", 0))
        s.close()
        try:
            os.fstat(n)
        except OSError as e:
            assert e.errno == errno.EBADF, e
        else:
            raise AssertionError("fstat on closed number %d works" % n)
    return verdict(True, "100 cycles, file took the socket's number %d times" % reused)


def fd_reuse_connected():
    for i in range(20):
        c, s = tcp_pair()
        c.sendall(b"ping%d" % i)
        assert select.select([s], [], [], 10)[0] == [s]
        assert s.recv(99) == b"ping%d" % i
        c.close()
        assert s.recv(99) == b""
        s.close()
    return verdict(True, "20 loopback pairs")


def select_sockets():
    c, s = tcp_pair()
    t = time.monotonic()
    idle = select.select([s], [], [], 1.0)[0]
    waited = time.monotonic() - t
    c.sendall(b"x")
    r = select.select([s, c], [], [], 5)[0]
    w = select.select([], [c], [], 5)[1]
    c.close()
    s.close()
    return verdict(idle == [] and 0.8 < waited < 5 and r == [s] and w == [c],
                   "idle wait %.2f s" % waited)


def select_mixed():
    """select() takes sockets only here; a file must give an error, not a hang
    or another socket's state, and leave both usable."""
    c, s = tcp_pair()
    f = os.open("/RAM/pt-m", os.O_RDWR | os.O_CREAT | os.O_TRUNC)
    try:
        os.write(f, b"data")
        try:
            r = select.select([f, s], [], [], 3)[0]
            return verdict(f in r, "supported: %r" % (r,))
        except OSError as e:
            err = e.errno
        c.sendall(b"x")
        ok = select.select([s], [], [], 5)[0] == [s] and s.recv(9) == b"x"
        os.lseek(f, 0, 0)
        return verdict(err == errno.EBADF and ok and os.read(f, 9) == b"data",
                       "not supported: errno %d" % err)
    finally:
        os.close(f)
        c.close()
        s.close()


def select_closed():
    s = socket.socket()
    n = s.fileno()
    s.close()
    try:
        r = select.select([n], [], [], 1)
    except (OSError, ValueError) as e:
        return verdict(getattr(e, "errno", None) == errno.EBADF, repr(e))
    return verdict(False, "no error: %r" % (r,))


def sec_fd():
    check("file and socket numbers differ", fd_disjoint)
    check("numbers reused after close", fd_reuse)
    check("connected sockets reused", fd_reuse_connected)
    check("select on sockets", select_sockets)
    check("select on a file and a socket", select_mixed)
    check("select on a closed number", select_closed)


# --- threads ---------------------------------------------------------------
def thread_own():
    def w():
        c, s = tcp_pair()
        c.sendall(b"own")
        r = select.select([s], [], [], 10)[0]
        ok = r == [s] and s.recv(9) == b"own"
        c.close()
        s.close()
        return ok
    return all(in_thread(w) for _ in range(10))


def thread_foreign():
    """Using main's socket directly in a worker: must not hang or crash."""
    c, s = tcp_pair()
    c.sendall(b"direct")

    def w():
        s.settimeout(5)
        try:
            return "PASS", "recv works: %r" % s.recv(9)
        except OSError as e:
            return "INFO", "not possible, recv raises %r" % (e,)
    try:
        return in_thread(w, 30)
    finally:
        c.close()
        s.close()


def thread_handoff():
    """Explicit hand-over: ReleaseSocket() by the owner, ObtainSocket() here."""
    import _socket
    c, s = tcp_pair()
    c.sendall(b"handed")
    ident = _socket._aros_release(s.detach())

    def w():
        fd = _socket._aros_obtain(ident, socket.AF_INET, socket.SOCK_STREAM, 0)
        t = socket.socket(socket.AF_INET, socket.SOCK_STREAM, 0, fd)
        t.settimeout(10)
        got = t.recv(9)
        t.sendall(b"back")
        t.close()
        return got
    try:
        got = in_thread(w, 30)
        back = c.recv(9)
        return verdict(got == b"handed" and back == b"back", "%r %r" % (got, back))
    finally:
        c.close()


def thread_cross_connect():
    """Listener in main, client in a worker (loopback between two bases)."""
    ls = socket.socket()
    ls.bind(("127.0.0.1", 0))
    ls.listen(1)
    addr = ls.getsockname()
    got = {}

    def client():
        c = socket.create_connection(addr, 10)
        c.sendall(b"hi")
        got["r"] = c.recv(9)
        c.close()
    t = threading.Thread(target=client, daemon=True)
    t.start()
    r = select.select([ls], [], [], 15)[0]
    if not r:
        ls.close()
        return verdict(False, "select did not report the connection")
    s, _ = ls.accept()
    s.settimeout(10)
    s.recv(9)
    s.sendall(b"ho")
    s.close()
    ls.close()
    t.join(20)
    return verdict(got.get("r") == b"ho", repr(got))


def thread_httpserver():
    from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *a):
            pass
    errs = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.handle_error = lambda *a: errs.append(repr(sys.exc_info()[1]))
    srv.timeout = 10
    got = {}

    def client():
        c = socket.create_connection(srv.server_address, 10)
        c.sendall(b"GET / HTTP/1.0\r\n\r\n")
        b = b""
        try:
            while chunk := c.recv(999):
                b += chunk
        except ConnectionResetError:
            pass
        c.close()
        got["b"] = b
    t = threading.Thread(target=client, daemon=True)
    t.start()
    srv.handle_request()
    t.join(20)
    ok = got.get("b", b"").endswith(b"ok")
    return ("PASS" if ok else "INFO", "served" if ok else "not served: %s" % (errs or "no error reported"))


def thread_asyncio():
    """Server and four clients on one event loop."""
    import asyncio

    async def serve(r, w):
        w.write((await r.readline()).upper())
        await w.drain()
        w.close()

    async def main():
        srv = await asyncio.start_server(serve, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]

        async def client(i):
            r, w = await asyncio.open_connection("127.0.0.1", port)
            w.write(b"line %d\n" % i)
            got = await r.readline()
            w.close()
            return got
        got = await asyncio.wait_for(asyncio.gather(*map(client, range(4))), 30)
        srv.close()
        return got
    got = asyncio.run(main())
    return verdict(got == [b"LINE %d\n" % i for i in range(4)], repr(got))


def thread_many():
    """Many short threads, each opening and closing its own base."""
    def w():
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.close()
        return True
    n = 0
    for _ in range(25):
        ts = [threading.Thread(target=lambda: w()) for _ in range(4)]
        [t.start() for t in ts]
        [t.join(30) for t in ts]
        n += sum(not t.is_alive() for t in ts)
    return verdict(n == 100, "%d of 100 ended" % n)


def sec_thread():
    check("own sockets in a worker", thread_own)
    check("main's socket used in a worker", thread_foreign)
    check("socket handed to a worker", thread_handoff)
    check("worker connects to main", thread_cross_connect)
    check("ThreadingHTTPServer", thread_httpserver)
    check("asyncio server and clients", thread_asyncio)
    check("100 short socket threads", thread_many)


# --- stack -----------------------------------------------------------------
def c_recursion():
    """repr() of a deeply nested list recurses in C only."""
    x = []
    for _ in range(200000):       # more than 16 MB of C stack can hold
        x = [x]
    try:
        repr(x)
        r = "no error"
    except RecursionError as e:
        r = str(e)
    while x:                      # take it apart without recursion
        x = x[0]
    return r


def py_recursion():
    def f(n):
        return f(n + 1)
    try:
        f(0)
    except RecursionError:
        return True


def compile_recursion():
    try:
        compile("(" * 150 + "1" + ")" * 150, "x", "eval")
        compile("-" * 100000 + "1", "x", "eval")
    except (RecursionError, SyntaxError, MemoryError) as e:
        return type(e).__name__
    return "compiled"


def stack_case(run):
    a = run(c_recursion)
    b = run(py_recursion)
    c = run(compile_recursion)
    return verdict("tack overflow" in a and b, "%s; parser: %s" % (a, c))


def stack_sized(size):
    old = threading.stack_size(size)
    try:
        return stack_case(in_thread)
    finally:
        threading.stack_size(old)


def sec_stack():
    check("recursion, main thread", lambda: stack_case(lambda f: f()))
    check("recursion, default thread", lambda: stack_case(in_thread))
    check("recursion, 1 MB thread", lambda: stack_sized(1 << 20))
    check("recursion, 8 MB thread", lambda: stack_sized(8 << 20))
    check("1 MB thread again", lambda: stack_sized(1 << 20))


# --- TLS -------------------------------------------------------------------
HOSTS = ("www.python.org", "pypi.org", "example.com", "github.com")


def tls_get(host, ctx=None):
    ctx = ctx or ssl.create_default_context()
    with socket.create_connection((host, 443), 60) as raw:
        with ctx.wrap_socket(raw, server_hostname=host) as t:
            t.sendall(b"HEAD / HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n" % host.encode())
            head = t.recv(200)
            return t.version(), head.split(b"\r\n")[0].decode()


def tls_rejects(host, want):
    def run():
        for _ in range(12):       # badssl.com resets many connections
            try:
                r = tls_get(host)
            except ssl.SSLCertVerificationError as e:
                return verdict(want in e.verify_message.lower(), e.verify_message)
            except (ConnectionResetError, TimeoutError):
                time.sleep(1)
                continue
            return verdict(False, "accepted: %r" % (r,))
        return "INFO", "no answer from the server"
    return run


def tls_parallel(shared):
    ctx = ssl.create_default_context() if shared else None
    out = {}

    def w(h):
        try:
            out[h] = tls_get(h, ctx)
        except BaseException as e:
            out[h] = e
    ts = [threading.Thread(target=w, args=(h,), daemon=True) for h in HOSTS]
    [t.start() for t in ts]
    [t.join(180) for t in ts]
    ok = len(out) == len(HOSTS) and all(isinstance(v, tuple) and v[1].startswith("HTTP/") for v in out.values())
    return verdict(ok, "%d ok" % sum(isinstance(v, tuple) for v in out.values())
                   + "".join(" %s: %r" % (h, v) for h, v in out.items() if not isinstance(v, tuple))
                   + " alive=%d" % sum(t.is_alive() for t in ts))


def sec_tls():
    check("random bytes", lambda: verdict(len({os.urandom(32) for _ in range(100)}) == 100
                                          and len({ssl.RAND_bytes(32) for _ in range(100)}) == 100, "getentropy and OpenSSL"))
    check("TLS, main thread", lambda: ("PASS", repr(tls_get("www.python.org"))))
    check("TLS, worker thread", lambda: ("PASS", repr(in_thread(lambda: tls_get("www.python.org"), 180))))
    check("4 TLS at once, own contexts", lambda: tls_parallel(False))
    check("4 TLS at once, one context", lambda: tls_parallel(True))
    check("wrong host refused", tls_rejects("wrong.host.badssl.com", "hostname mismatch"))
    check("expired certificate refused", tls_rejects("expired.badssl.com", "expired"))
    check("self-signed refused", tls_rejects("self-signed.badssl.com", "self-signed"))
    check("unknown root refused", tls_rejects("untrusted-root.badssl.com", "self-signed certificate in certificate chain"))


def tls_leak():
    """Descriptors after repeated and failed connections. Memory: see Avail."""
    def lowest():
        s = socket.socket()
        n = s.fileno()
        s.close()
        return n
    tls_get("example.com")
    gc.collect()
    before = lowest()
    for i in range(10):
        in_thread(lambda: tls_get("example.com"), 180)
        try:
            tls_get("untrusted-root.badssl.com")
        except (ssl.SSLCertVerificationError, ConnectionResetError):
            pass
        raw = socket.create_connection(("example.com", 443), 60)
        t = ssl.create_default_context().wrap_socket(raw, server_hostname="example.com",
                                                     do_handshake_on_connect=False)
        t.close()                 # dropped before the handshake
        gc.collect()
        LOG.write("     leak cycle %d number %d\n" % (i, lowest()))
    after = lowest()
    return verdict(before == after, "next free number %d before, %d after 30 connections" % (before, after))


SECTIONS = {"fd": sec_fd, "thread": sec_thread, "stack": sec_stack, "tls": sec_tls,
            "tlsleak": lambda: check("30 connections cleaned up", tls_leak)}
for name in sys.argv[1:] or SECTIONS:
    SECTIONS[name]()
emit("INFO", "SUMMARY", "%(PASS)d passed, %(FAIL)d failed" % count)
LOG.close()
sys.exit(1 if count["FAIL"] else 0)
