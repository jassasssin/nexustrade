#!/usr/bin/env python3
"""DEF-006 probe: does the login (and sign-up) endpoint slow down, lock out or throttle repeated abuse?"""
import json, os, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
tmp = tempfile.mkdtemp(prefix="nexus-bf-")
s = socket.socket(); s.bind(("127.0.0.1", 0)); PORT = s.getsockname()[1]; s.close()
B = f"http://127.0.0.1:{PORT}"
srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT), "--log-level", "warning"],
                       cwd=ROOT, env=dict(os.environ, DATABASE_URL=f"sqlite:///{tmp}/bf.db", NEXUS_BCRYPT_ROUNDS="4", NEXUS_JWT_SECRET="bf-secret-0123456789abcdef"),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def post(path, body):
    req = urllib.request.Request(B + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


try:
    for _ in range(100):
        try:
            urllib.request.urlopen(B + "/health", timeout=1); break
        except Exception:
            time.sleep(0.3)
    print(f"# DEF-006 probe - {time.strftime('%d %b %Y %H:%M')} - current code (v2)\n")
    N = 60
    t0 = time.time()
    codes = [post("/api/v1/auth/login", {"email": "admin@nexustrade.com", "password": f"Guess{i:04d}x"}) for i in range(N)]
    print(f"{N} consecutive WRONG-password logins for admin@nexustrade.com in {time.time()-t0:.1f}s: {dict(Counter(codes))}")
    ok = post("/api/v1/auth/login", {"email": "admin@nexustrade.com", "password": "Admin@123"})
    print(f"...then the CORRECT password: HTTP {ok}  ({'account was NOT locked' if ok == 200 else 'locked/throttled'})")
    t0 = time.time()
    reg = [post("/api/v1/auth/register", {"name": "Spam Bot", "email": f"bot{i}.{int(t0)}@example.com", "password": "BotBot12345"}) for i in range(30)]
    print(f"30 sign-ups in {time.time()-t0:.1f}s from one client: {dict(Counter(reg))}")
    throttled = any(c == 429 for c in codes + reg) or ok != 200
    print("\nRESULT:", "throttling present" if throttled else "NO throttling / lock-out: unlimited password guesses and unlimited account creation")
finally:
    srv.terminate()
