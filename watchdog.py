import subprocess, time, os, re, json, base64, threading, urllib.request, ssl

SERVICES = [
    {"name": "Web_Panel", "cmd": ["python", r"C:\Server\web_panel.py"], "cwd": r"C:\Server"},
    {"name": "Tunnel", "cmd": [r"C:\Server\cloudflared.exe", "tunnel", "--url", "http://127.0.0.1:8080"], "cwd": r"C:\Server"}
]
URL_FILE = r"C:\Server\tunnel_url.txt"
LOG_FILE = r"C:\Server\watchdog.log"
TOKEN = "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"
REPO = "Fender1948/MyServer"
FILE = "index.html"
LAST = {"url": None}

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

def log(m):
    try: open(LOG_FILE, "a", encoding="utf-8").write(time.strftime("%H:%M:%S ") + m + "\n")
    except: pass

def gh(url, method="GET", data=None):
    r = urllib.request.Request(url, method=method)
    r.add_header("Authorization", "token " + TOKEN)
    r.add_header("User-Agent", "watchdog")
    r.add_header("Accept", "application/vnd.github+json")
    b = json.dumps(data).encode() if data is not None else None
    if b: r.add_header("Content-Type", "application/json")
    return json.loads(urllib.request.urlopen(r, data=b, timeout=20, context=SSL_CTX).read().decode())

def push(url):
    api = "https://api.github.com/repos/" + REPO + "/contents/" + FILE
    page = ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta http-equiv='Cache-Control' content='no-cache, no-store, must-revalidate'>"
            "<meta http-equiv='Pragma' content='no-cache'><meta http-equiv='Expires' content='0'>"
            "<meta http-equiv='refresh' content='0;url=" + url + "'>"
            "<script>location.replace('" + url + "')</script></head>"
            "<body><a href='" + url + "'>Go</a></body></html>")
    sha = None
    try: sha = gh(api + "?ref=main").get("sha")
    except Exception as e: log("sha err " + str(e))
    d = {"message": "auto url", "content": base64.b64encode(page.encode()).decode(), "branch": "main"}
    if sha: d["sha"] = sha
    gh(api, method="PUT", data=d)

def push_retry(url, n=20, delay=10):
    for i in range(n):
        try:
            push(url); LAST["url"] = url; log("OK push " + url); return
        except Exception as e:
            log("retry " + str(i) + " " + str(e)); time.sleep(delay)

def watch(p):
    for line in iter(p.stderr.readline, b''):
        m = re.search(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com', line.decode(errors='ignore'))
        if m:
            u = m.group(0)
            open(URL_FILE, "w").write(u)
            log("tunnel " + u)
            threading.Thread(target=push_retry, args=(u,), daemon=True).start()

def run(s):
    if s["name"] == "Tunnel":
        p = subprocess.Popen(s["cmd"], cwd=s["cwd"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        threading.Thread(target=watch, args=(p,), daemon=True).start()
        return p
    return subprocess.Popen(s["cmd"], cwd=s["cwd"])

def checker():
    while True:
        time.sleep(30)
        try: u = open(URL_FILE).read().strip()
        except: continue
        if u and u != LAST["url"]:
            log("checker push " + u)
            threading.Thread(target=push_retry, args=(u, 5, 10), daemon=True).start()

log("=== start ===")
procs = {s["name"]: run(s) for s in SERVICES}
threading.Thread(target=checker, daemon=True).start()
while True:
    time.sleep(3)
    if os.path.exists(r"C:\Server\restart.flag"):
        os.remove(r"C:\Server\restart.flag")
        log("flag: restart")
        for p in procs.values():
            if p.poll() is None: p.terminate()
        time.sleep(1)
        procs = {s["name"]: run(s) for s in SERVICES}
    for s in SERVICES:
        if procs[s["name"]].poll() is not None:
            log("dead: " + s["name"]); time.sleep(2); procs[s["name"]] = run(s)
