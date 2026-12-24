"""Worker-first socket test - MUST run in a fresh process, before the main
thread does any socket operation. Verifies that a worker thread which is the
first to touch sockets can create/bind/close its own socket (this exercises the
per-task base main-detection fix). Writes /RAM/aros-py-workerfirst.log.

Run:  python /Python/tests/workerfirst-test.py
Do NOT import anything that touches sockets before the worker runs.
"""
import sys, socket, threading, errno

LOG = "/RAM/aros-py-workerfirst.log"
_lf = open(LOG, "w", buffering=1)
def emit(s):
    print(s); _lf.write(s + "\n"); _lf.flush()

out = {}
def worker():
    try:
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", 0))
        addr = s.getsockname()
        s.close()
        out["ok"] = (addr[0] == "127.0.0.1" and s.fileno() == -1)
        out["addr"] = addr
    except OSError as e:
        out["err"] = ("OSError", e.errno, e.strerror)
    except BaseException as e:
        out["err"] = ("OTHER", repr(e))

# The worker is the FIRST thing in this process to use a socket.
t = threading.Thread(target=worker)
t.start(); t.join(15)

ok = out.get("ok") is True and not t.is_alive()
emit("worker-first socket           %s  %r alive=%s" %
     ("PASS" if ok else "FAIL", out, t.is_alive()))
emit("\nSUMMARY %d/1 PASS" % (1 if ok else 0))
_lf.close()
sys.exit(0 if ok else 1)
