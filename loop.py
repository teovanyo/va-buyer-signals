import datetime, os, socket, subprocess, sys, time

os.chdir("/app")
data_dir = os.environ.get("MONITOR_DATA_DIR", "/data")
os.makedirs(data_dir, exist_ok=True)
csv = os.path.join(data_dir, "signals.csv")


def net_ok():
    for target in (("1.1.1.1", 443), ("treg.to", 443), ("team.stealthagents.us", 443)):
        try:
            s = socket.create_connection(target, timeout=6)
            s.close()
            return True
        except Exception:
            continue
    return False


def wait_net(tries=36):
    for _ in range(tries):
        if net_ok():
            return True
        time.sleep(5)
    return False


def heartbeat(msg):
    try:
        import scan
        scan.post_mm(scan.load_env(), msg)
    except Exception as e:  # noqa
        sys.stderr.write("heartbeat failed: %r\n" % (e,))


wait_net()
heartbeat("VA buyer monitor started (server-side). signals_csv_exists=%s" % os.path.exists(csv))

if not os.path.exists(csv):
    r = subprocess.run([sys.executable, "/app/scan.py"], capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or (r.stderr or "").strip():
        heartbeat("first-run problem (rc=%s): %s" % (r.returncode, (r.stderr or r.stdout or "")[-900:]))

while True:
    now = datetime.datetime.now()
    nxt = now.replace(hour=8, minute=0, second=0, microsecond=0)
    if nxt <= now:
        nxt += datetime.timedelta(days=1)
    time.sleep((nxt - now).total_seconds())
    wait_net()
    r = subprocess.run([sys.executable, "/app/scan.py"], capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or (r.stderr or "").strip():
        heartbeat("daily-run problem (rc=%s): %s" % (r.returncode, (r.stderr or r.stdout or "")[-900:]))
