import datetime, os, subprocess, sys, time

os.chdir("/app")
data_dir = os.environ.get("MONITOR_DATA_DIR", "/data")
os.makedirs(data_dir, exist_ok=True)
csv = os.path.join(data_dir, "signals.csv")

# First boot: run a normal scan (seeds state and posts the initial batch),
# proving the treg + Mattermost path. Later runs dedupe against signals.csv.
if not os.path.exists(csv):
    subprocess.run([sys.executable, "/app/scan.py"], check=False)

while True:
    now = datetime.datetime.now()
    nxt = now.replace(hour=8, minute=0, second=0, microsecond=0)
    if nxt <= now:
        nxt += datetime.timedelta(days=1)
    time.sleep((nxt - now).total_seconds())
    subprocess.run([sys.executable, "/app/scan.py"], check=False)
