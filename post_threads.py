"""今日の漢字クイズを Threads に投稿する（画像カルーセル → 答えコメント）。
GitHub Actions から毎日動く。必要な環境変数: THREADS_TOKEN, GITHUB_REPOSITORY
- 開始日(START_DATE)より前は何もしない
- POSTED の印がない一番古い日（今日まで）を1日分だけ投稿
- 直近の投稿に同じ本文があれば重複とみなして投稿しない
- 結果は logs/post_log.csv に1行ずつ記録（成功・失敗・スキップ）
"""
import csv, json, os, sys, time, datetime, urllib.parse, urllib.request

API = "https://graph.threads.net/v1.0"
TOKEN = "".join(os.environ.get("THREADS_TOKEN", "").split())  # 空白や改行が混じっても大丈夫に
if TOKEN.startswith("HAA"):  # コピーのとき先頭の T が欠けた場合の補正
    TOKEN = "T" + TOKEN
REPO = os.environ["GITHUB_REPOSITORY"]
BRANCH = os.environ.get("BRANCH", "main")
JST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(JST)
TODAY = NOW.date().isoformat()
START = os.environ.get("START_DATE", "2026-12-12")
DATE = os.environ.get("POST_DATE") or ""
DRY = os.environ.get("DRY_RUN") == "1"
LOG = "logs/post_log.csv"
TRIGGER = os.environ.get("GITHUB_EVENT_NAME", "manual")

class Fail(Exception): pass

def log(status, content_date="", post_id="", reply_id="", note=""):
    os.makedirs("logs", exist_ok=True)
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new: w.writerow(["実行日時(JST)", "きっかけ", "結果", "投稿した日の分", "投稿ID", "答えコメントID", "メモ"])
        w.writerow([NOW.strftime("%Y-%m-%d %H:%M"), "自動" if TRIGGER == "schedule" else "手動", status, content_date, post_id, reply_id, note])

def call(method, path, **params):
    params["access_token"] = TOKEN
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    req = urllib.request.Request(url + "?" + data.decode()) if method == "GET" else urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise Fail(f"API error {e.code} on {path.split('?')[0]}: {e.read().decode()[:300]}")

def wait_ready(cid):
    for _ in range(30):
        st = call("GET", cid, fields="status,error_message")
        if st.get("status") == "FINISHED": return
        if st.get("status") in ("ERROR", "EXPIRED"): raise Fail(f"container failed: {st}")
        time.sleep(10)
    raise Fail("container not ready (5分待っても準備できず)")

def pick_date():
    for d in sorted(os.listdir("posts")):
        if d <= TODAY and os.path.exists(f"posts/{d}/post.json") and not os.path.exists(f"posts/{d}/POSTED"):
            return d
    return None

def main():
    global DATE
    if TRIGGER == "schedule" and TODAY < START:
        print(f"開始日 {START} より前なので何もしません"); return 0
    DATE = DATE or pick_date()
    if not DATE:
        log("失敗", note="投稿できるデータがありません（問題の補充が必要）")
        print("投稿できるデータがありません"); return 1
    folder = os.path.join("posts", DATE)
    if os.path.exists(os.path.join(folder, "POSTED")):
        log("スキップ", DATE, note="投稿済み"); print("already posted", DATE); return 0
    p = json.load(open(os.path.join(folder, "post.json"), encoding="utf-8"))
    urls = [f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{folder}/{n}" for n in p["images"]]
    print("post date:", DATE, "\nimages:", *urls, sep="\n  ")
    me = call("GET", "me", fields="id,username")
    uid = me["id"]; print("トークンOK。アカウント:", me.get("username"))
    if DRY:
        print("DRY RUN: text=\n" + p["image_caption"] + "\nreply=\n" + p["threads_reply"]); return 0

    # 重複チェック：直近の投稿に同じ本文があれば投稿しない
    recent = call("GET", f"{uid}/threads", fields="id,text,timestamp", limit="10").get("data", [])
    for t in recent:
        if (t.get("text") or "").strip() == p["image_caption"].strip() and DATE not in ("",):
            # 同じ本文は毎日共通なので、同じ日(JST)に既に出ていたら重複とみなす
            ts = datetime.datetime.strptime(t["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(JST).date().isoformat()
            if ts == TODAY:
                open(os.path.join(folder, "POSTED"), "w").write(f"{t['id']}\n")
                log("スキップ", DATE, t["id"], note="今日すでに投稿あり（重複防止）"); print("今日はすでに投稿済み"); return 0

    children = [call("POST", f"{uid}/threads", media_type="IMAGE", image_url=u, is_carousel_item="true")["id"] for u in urls]
    for c in children: wait_ready(c)
    car = call("POST", f"{uid}/threads", media_type="CAROUSEL", children=",".join(children), text=p["image_caption"])
    wait_ready(car["id"])
    post_id = call("POST", f"{uid}/threads_publish", creation_id=car["id"])["id"]
    open(os.path.join(folder, "POSTED"), "w").write(f"{post_id}\n")  # 先に印を付けて二重投稿を防ぐ
    print("published:", post_id)
    try:
        time.sleep(30)
        rep = call("POST", f"{uid}/threads", media_type="TEXT", text=p["threads_reply"], reply_to_id=post_id)
        wait_ready(rep["id"])
        reply_id = call("POST", f"{uid}/threads_publish", creation_id=rep["id"])["id"]
    except Fail as e:
        log("一部失敗", DATE, post_id, note=f"答えコメント失敗: {e}"); print(e); return 1
    log("成功", DATE, post_id, reply_id); print("reply published:", reply_id)
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        log("失敗", DATE, note=str(e)); print(e); sys.exit(1)
