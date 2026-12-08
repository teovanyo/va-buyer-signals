import datetime, os, subprocess, sys, time

os.chdir("/app")
data_dir = os.environ.get("MONITOR_DATA_DIR", "/data")
os.makedirs(data_dir, exist_ok=True)
csv = os.path.join(data_dir, "signals.csv")


def heartbeat(msg):
    try:
        import scan
        scan.post_mm(scan.load_env(), msg)
    except Exception as e:  # noqa
        sys.stderr.write("heartbeat failed: %r\n" % (e,))


heartbeat("VA buyer monitor container started (server-side). signals_csv_exists=%s" % os.path.exists(csv))

# First boot: run a normal scan (seeds state + posts the initial batch).
# Capture output and report any failure to Mattermost so we can see it.
if not os.path.exists(csv):
    r = subprocess.run([sys.executable, "/app/scan.py"], capture_output=True, text=True)
    if r.returncode != 0 or (r.stderr or "").strip():
        heartbeat("first-run problem (rc=%s): %s" % (r.returncode, (r.stderr or r.stdout or "")[-900:]))

while True:
    now = datetime.datetime.now()
    nxt = now.replace(hour=8, minute=0, second=0, microsecond=0)
    if nxt <= now:
        nxt += datetime.timedelta(days=1)
    time.sleep((nxt - now).total_seconds())
    r = subprocess.run([sys.executable, "/app/scan.py"], capture_output=True, text=True)
    if r.returncode != 0 or (r.stderr or "").strip():
        heartbeat("daily-run problem (rc=%s): %s" % (r.returncode, (r.stderr or r.stdout or "")[-900:]))
