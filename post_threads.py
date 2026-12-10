"""今日の漢字クイズを Threads に投稿する（画像カルーセル → 答えコメント）。
GitHub Actions から毎日動く。必要な環境変数: THREADS_TOKEN, GITHUB_REPOSITORY
"""
import json, os, sys, time, datetime, urllib.parse, urllib.request

API = "https://graph.threads.net/v1.0"
TOKEN = "".join(os.environ["THREADS_TOKEN"].split())  # 空白や改行が混じっても大丈夫に
REPO = os.environ["GITHUB_REPOSITORY"]          # 例: tanoshii-kanji/kanji-posts
BRANCH = os.environ.get("BRANCH", "main")
JST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(JST).date().isoformat()
DATE = os.environ.get("POST_DATE") or ""
DRY = os.environ.get("DRY_RUN") == "1"

def call(method, path, **params):
    params["access_token"] = TOKEN
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"API error {e.code} on {path}: {e.read().decode()[:500]}")

def wait_ready(cid):
    for _ in range(30):
        st = call("GET", cid, fields="status,error_message")
        if st.get("status") == "FINISHED":
            return
        if st.get("status") in ("ERROR", "EXPIRED"):
            sys.exit(f"container {cid} failed: {st}")
        time.sleep(10)
    sys.exit(f"container {cid} not ready")

def pick_date():
    """POSTED の印がない一番古い日（今日まで）を選ぶ。1日飛んでも順番に出る。"""
    for d in sorted(os.listdir("posts")):
        if d <= TODAY and os.path.exists(f"posts/{d}/post.json") and not os.path.exists(f"posts/{d}/POSTED"):
            return d
    sys.exit(f"投稿できるデータがありません（{TODAY}）。posts/ に新しい日の分を足してください")

def main():
    global DATE
    DATE = DATE or pick_date()
    print("post date:", DATE)
    folder = os.path.join("posts", DATE)
    done = os.path.join(folder, "POSTED")
    if os.path.exists(done):
        print("already posted", DATE); return
    if not os.path.exists(os.path.join(folder, "post.json")):
        sys.exit(f"今日({DATE})の投稿データがありません: {folder}")
    p = json.load(open(os.path.join(folder, "post.json"), encoding="utf-8"))
    base = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{folder}/"
    urls = [base + name for name in p["images"]]
    print("images:", *urls, sep="\n  ")
    if DRY:
        print(f"token check: length={len(TOKEN)} starts_with_TH={TOKEN.startswith('TH')} digits_only={TOKEN.isdigit()}")
        me = call("GET", "me", fields="id,username")
        print("トークンOK。アカウント:", me.get("username"))
        print("DRY RUN: text=\n" + p["image_caption"] + "\nreply=\n" + p["threads_reply"]); return

    me = call("GET", "me", fields="id,username")
    uid = me["id"]; print("account:", me.get("username"))
    children = []
    for u in urls:
        c = call("POST", f"{uid}/threads", media_type="IMAGE", image_url=u, is_carousel_item="true")
        children.append(c["id"])
    for c in children:
        wait_ready(c)
    car = call("POST", f"{uid}/threads", media_type="CAROUSEL",
               children=",".join(children), text=p["image_caption"])
    wait_ready(car["id"])
    post = call("POST", f"{uid}/threads_publish", creation_id=car["id"])
    print("published:", post["id"])

    time.sleep(30)
    rep = call("POST", f"{uid}/threads", media_type="TEXT",
               text=p["threads_reply"], reply_to_id=post["id"])
    wait_ready(rep["id"])
    r = call("POST", f"{uid}/threads_publish", creation_id=rep["id"])
    print("reply published:", r["id"])
    open(done, "w").write(f"{post['id']}\n")

if __name__ == "__main__":
    main()
