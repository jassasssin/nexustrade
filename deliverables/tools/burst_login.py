#!/usr/bin/env python3
"""DEF-001 reproduction: N simultaneous logins against a freshly started backend (production bcrypt cost 12).
usage: burst_login.py APP_ROOT N [N ...]      APP_ROOT = folder that contains app/ (the project, or a pre-fix copy)"""
import json, os, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from collections import Counter

root, sizes = os.path.abspath(sys.argv[1]), [int(a) for a in sys.argv[2:]]
print(f"# DEF-001 burst test - {time.strftime('%d %b %Y %H:%M')} - app under test: {root}")
for n in sizes:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    tmp = tempfile.mkdtemp(prefix="nexus-burst-"); log = open(tmp + "/backend.log", "w")
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
                           cwd=root, env=dict(os.environ, DATABASE_URL=f"sqlite:///{tmp}/t.db", NEXUS_JWT_SECRET="x" * 32), stdout=log, stderr=log)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try: urllib.request.urlopen(base + "/health", timeout=1); break
        except Exception: time.sleep(0.3)
    codes, lat = [], []
    def one():
        body = json.dumps({"email": "trader@nexustrade.com", "password": "Trader@123"}).encode()
        t = time.time()
        try: codes.append(urllib.request.urlopen(urllib.request.Request(base + "/api/v1/auth/login", body, {"Content-Type": "application/json"}), timeout=60).status)
        except urllib.error.HTTPError as e: codes.append(e.code)
        except Exception as e: codes.append(type(e).__name__)
        lat.append(time.time() - t)
    ths = [threading.Thread(target=one) for _ in range(n)]
    t0 = time.time(); [t.start() for t in ths]; [t.join() for t in ths]; wall = time.time() - t0
    srv.terminate()
    try: srv.wait(10)
    except Exception: srv.kill()
    log.close()
    errs = [l for l in open(tmp + "/backend.log") if "QueuePool limit" in l]
    lat.sort()
    print(f"{n:>5} simultaneous logins: wall {wall:5.1f}s | p50 {lat[len(lat)//2]:5.2f}s | max {lat[-1]:5.2f}s | outcomes {dict(Counter(codes))} | "
          f"server-log 'QueuePool limit reached' errors: {len(errs)}")
