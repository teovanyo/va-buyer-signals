#!/usr/bin/env python3
"""VA Buyer Signals monitor.

Runs the Reddit searches in monitor.json, keeps only US owner/exec buyer
signals (actively hiring a VA, or a prior VA that failed), dedupes against
signals.csv, and posts new rows to the Mattermost channel.

Usage:
  python3 scan.py                # fetch, append new rows, post new to Mattermost
  python3 scan.py --baseline     # fetch, append rows, DO NOT post (first run)
  python3 scan.py --dry-run      # fetch + print, no write, no post
  python3 scan.py --offline      # no fetch; validate config only
"""
import csv, json, os, re, subprocess, sys, datetime, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.expanduser("~/.config/stealthagents/va-buyer-signals.env")
DATA_DIR = os.environ.get("MONITOR_DATA_DIR", HERE)
os.makedirs(DATA_DIR, exist_ok=True)
CSV = os.path.join(DATA_DIR, "signals.csv")
FIELDS = ["key", "first_seen", "date", "flag", "subreddit", "author", "title", "url"]

seller = re.compile(r"(i am a virtual assistant|i'?m a (virtual assistant|va)\b|open to work|#opentowork|\[for hire\]|dm me|book a (discovery )?call|my (virtual assistant )?services|i help (business owners|founders|clients)|virtual assistant (training|bootcamp|course)|hire me|looking for a (job|role|client)|available for work|my portfolio|for hire)", re.I)
buy = re.compile(r"(looking for|recommend|recommendations|where do i|where can i|where people actually|need (a|an|someone|help|extra)|hire|hiring|tried|didn'?t work|did not work|chased|chasing|reliable|stick around|replace|worth it|overwhelmed|too much|hand off|handing off|outsource)", re.I)
fail = re.compile(r"(didn'?t work|did not work|fired (my|our|the) (va|assistant)|quit|failed|chasing|wasted|not reliable|didn'?t stick|let (her|him|them) go|replaced|tried (two|2|several|multiple)|freelancers?)", re.I)
owner = re.compile(r"(i (run|own|operate|started|built|founded|manage|have|need|hired|tried)|my (business|company|team|agency|firm|practice|shop|store|startup|clinic|office)|we (run|own|operate|need|are a|have a)|founder|owner|ceo|employer|hiring (a|an|my|someone))", re.I)
employee = re.compile(r"(i got fired|i was fired|got fired|my boss|as an ea|i'?m an ea|i am an executive assistant|i work as|my client|my exec\b|supporting (a|the) (ceo|cio|vp|founder)|let me go|i quit|i resigned|i'?m a virtual assistant|open to work|my last job)", re.I)
vendor = re.compile(r"(emapta|virtual ?coworker|belay|time ?etc|upwork|fiverr|onlinejobs|we (provide|offer)|our (agency|team) (provides|offers)|fully managed|our vetted|book a (call|discovery)|schedule a demo)", re.I)
anti = re.compile(r"(ai agents?\b|ai-powered|replaced .{0,60}with ai|why haven'?t you hired)", re.I)


def load_env():
    d = {}
    if os.path.exists(ENV):
        for line in open(ENV):
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                d[k] = v
    for k in ("MATTERMOST_URL", "MATTERMOST_TOKEN", "MATTERMOST_CHANNEL_ID"):
        d.setdefault(k, os.environ.get(k, ""))
    return d


def post_mm(env, text):
    url = env["MATTERMOST_URL"].rstrip("/") + "/api/v4/posts"
    body = json.dumps({"channel_id": env["MATTERMOST_CHANNEL_ID"], "message": text}).encode()
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Authorization": "Bearer " + env["MATTERMOST_TOKEN"],
                                          "Content-Type": "application/json",
                                          "User-Agent": "Mozilla/5.0 (va-buyer-monitor)"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.status


def fetch(q):
    cmd = ["treg", "call", q["tool"], "--method", "GET",
           "-p", "query=" + q["query"], "-p", "filter=posts",
           "-p", "sort=relevance", "-p", "timeframe=" + q.get("timeframe", "month"),
           "-p", "trim=true"]
    last = None
    for attempt in range(3):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=40).stdout
            d = json.loads(out)
            return d.get("posts") or (d.get("body") or {}).get("posts") or []
        except Exception as e:  # treg 503/overloaded or transient -> retry
            last = e
            time.sleep(3)
    print("  fetch error:", q["query"], last, file=sys.stderr)
    return []


def iso(ts):
    try:
        return datetime.datetime.utcfromtimestamp(int(ts)).strftime("%Y-%m-%d")
    except Exception:
        return "?"


def main():
    args = sys.argv[1:]
    baseline = "--baseline" in args
    dry = "--dry-run" in args
    offline = "--offline" in args
    cfg = json.load(open(os.path.join(HERE, "monitor.json")))
    deny = {s.lower() for s in cfg.get("subreddit_denylist", [])}
    allow = {s.lower() for s in cfg.get("subreddit_allow", [])}

    seen = set()
    seen_titles = set()
    if os.path.exists(CSV):
        with open(CSV) as f:
            for row in csv.DictReader(f):
                seen.add(row["key"])
                seen_titles.add((row.get("author", ""), re.sub(r"\W+", " ", (row.get("title") or "").lower()).strip()))

    new = []
    if not offline:
        for q in cfg["queries"]:
            print("query:", q["query"])
            for p in fetch(q):
                sub = (p.get("subreddit") or "").lower()
                if sub in deny:
                    continue
                if allow and sub not in allow:
                    continue
                title = (p.get("title") or "").strip()
                text = (p.get("selftext") or "").strip()
                comb = title + " " + text
                if seller.search(comb):
                    continue
                if vendor.search(comb) or vendor.search(p.get("author") or ""):
                    continue
                if anti.search(comb):
                    continue
                if employee.search(comb) and not owner.search(comb):
                    continue
                if not buy.search(comb):
                    continue
                tkey = (p.get("author") or "", re.sub(r"\W+", " ", title.lower()).strip())
                if tkey in seen_titles:
                    continue
                url = p.get("url") or ("https://www.reddit.com" + (p.get("permalink") or ""))
                if not url or url in seen:
                    continue
                seen.add(url)
                seen_titles.add(tkey)
                new.append({"key": url, "first_seen": datetime.date.today().isoformat(),
                            "date": iso(p.get("created_utc") or p.get("created") or 0),
                            "flag": "FAILED-BEFORE" if fail.search(comb) else "buying",
                            "subreddit": p.get("subreddit") or "", "author": p.get("author") or "",
                            "title": title[:160], "url": url})

    print("new signals:", len(new))
    for r in new:
        print(f"  [{r['flag']}] r/{r['subreddit']} u/{r['author']} - {r['title'][:80]}")

    if dry or offline:
        return

    exists = os.path.exists(CSV)
    with open(CSV, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if not exists:
            w.writeheader()
        w.writerows(new)

    if baseline or not new:
        return

    env = load_env()
    if not env.get("MATTERMOST_TOKEN"):
        print("no Mattermost token; skipping post", file=sys.stderr)
        return
    lines = [f"### New VA buyer signals - {datetime.date.today().isoformat()}",
             "Owners looking to hire a VA (or whose prior VA failed). Qualify by ICP before outreach.",
             ""]
    for r in new[:20]:
        lines.append(f"- **{r['flag']}** | r/{r['subreddit']} | u/{r['author']} - [{r['title'][:90]}]({r['url']}) ({r['date']})")
    try:
        st = post_mm(env, "\n".join(lines))
        print("posted to Mattermost:", st)
    except Exception as e:
        print("Mattermost post failed:", e, file=sys.stderr)


if __name__ == "__main__":
    main()
