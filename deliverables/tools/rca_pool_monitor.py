#!/usr/bin/env python3
"""Root-cause evidence for DEF-001: run the server under a login burst while (a) logging the DB pool's checked-out count
every 0.5 s and (b) dumping every thread's stack mid-burst, then summarise where the threads are stuck.
usage: rca_pool_monitor.py APP_ROOT [N=100]"""
import collections, json, os, signal, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

root = os.path.abspath(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 100
runner = f'''
import faulthandler, signal, sys, os, threading, time
faulthandler.register(signal.SIGUSR1, all_threads=True, file=sys.stderr)
os.chdir({root!r}); sys.path.insert(0, os.getcwd())
import app.models as m
def monitor():
    t0 = time.time()
    while True:
        p = m.engine.pool
        print(f"MON t={{time.time()-t0:5.1f}}s checked_out={{p.checkedout():3d}} pool_capacity={{p.size() + p._max_overflow}} threads={{threading.active_count()}}", file=sys.stderr, flush=True)
        time.sleep(0.5)
threading.Thread(target=monitor, daemon=True).start()
import uvicorn
uvicorn.run("app.main:app", host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
'''
s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
tmp = tempfile.mkdtemp(prefix="nexus-rca-"); log = open(tmp + "/backend.log", "w")
srv = subprocess.Popen([sys.executable, "-c", runner, str(port)], stdout=log, stderr=log,
                       env=dict(os.environ, DATABASE_URL=f"sqlite:///{tmp}/t.db", NEXUS_JWT_SECRET="x" * 32))
base = f"http://127.0.0.1:{port}"
for _ in range(100):
    try: urllib.request.urlopen(base + "/health", timeout=1); break
    except Exception: time.sleep(0.3)
codes = []
def one():
    body = json.dumps({"email": "trader@nexustrade.com", "password": "Trader@123"}).encode()
    try: codes.append(urllib.request.urlopen(urllib.request.Request(base + "/api/v1/auth/login", body, {"Content-Type": "application/json"}), timeout=45).status)
    except urllib.error.HTTPError as e: codes.append(e.code)
    except Exception as e: codes.append(type(e).__name__)
ths = [threading.Thread(target=one) for _ in range(N)]
[t.start() for t in ths]; time.sleep(3); srv.send_signal(signal.SIGUSR1); time.sleep(1)
[t.join() for t in ths]; time.sleep(1); srv.kill(); log.close()
txt = open(tmp + "/backend.log").read()
print(f"# DEF-001 root-cause evidence - {time.strftime('%d %b %Y %H:%M')} - {N} simultaneous logins against: {root}")
print("outcomes:", dict(collections.Counter(codes)), "\n")
mon = [l for l in txt.splitlines() if l.startswith("MON")]
print("DB pool, checked-out connections over time (sampled):")
for l in mon[:: max(1, len(mon) // 10)]: print("  ", l)
blocks = [b for b in txt.split("Thread 0x")[1:]]
sig = collections.Counter()
for b in blocks:
    frames = [l.strip() for l in b.splitlines()[1:] if l.strip().startswith("File")]
    if any("sqlalchemy/pool" in f for f in frames):
        fn = [f for f in frames if "/app/" in f or f.startswith('File "app/')]
        sig["WAITING for a pooled connection  <-  " + " <- ".join(f.split(" in ")[-1] for f in fn[:3])] += 1
    else:
        sig["other (idle worker / event loop)"] += 1
print("\nThread dump taken 3 s into the burst (each worker thread classified by its stack):")
for k, v in sig.most_common(): print(f"  {v:3d} threads  {k}")
