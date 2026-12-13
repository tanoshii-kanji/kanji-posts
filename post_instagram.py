"""Threads に投稿した日の漢字クイズを、Instagram にも同じ内容で投稿する（画像カルーセル）。
GitHub Actions の毎日の投稿で、Threads のすぐあとに動く。
必要な環境変数: INSTAGRAM_TOKEN（Instagramログインで作ったトークン）, GITHUB_REPOSITORY
- INSTAGRAM_TOKEN が空なら何もしない（準備中でも Threads の投稿は止めない）
- IG_START_DATE より前の日の分は投稿しない（たまっている過去分をまとめて出さない）
- Threads に投稿済み（POSTED あり）で、Instagram 未投稿（IG_POSTED なし）の一番新しい日を1日分だけ投稿
- 自動実行では、今日すでに Instagram に投稿があれば投稿しない（1日1回）
- Instagram の画像は JPEG だけなので、各 PNG と同じ名前の .jpg を使う
- 結果は logs/ig_post_log.csv に1行ずつ記録
"""
import csv, json, os, sys, time, datetime, urllib.parse, urllib.request

TOKEN = "".join(os.environ.get("INSTAGRAM_TOKEN", "").split())
# トークンの種類で窓口を切り替える：IG… は Instagramログイン用、それ以外（EAA… 無期限のシステムユーザー）は Facebook 経由
IG_LOGIN = TOKEN.startswith("IG")
API = "https://graph.instagram.com/v21.0" if IG_LOGIN else "https://graph.facebook.com/v21.0"
IG_USER_ID = os.environ.get("IG_USER_ID", "17841474298275403")  # tanoshii.kanji
REPO = os.environ.get("GITHUB_REPOSITORY", "tanoshii-kanji/kanji-posts")
BRANCH = os.environ.get("BRANCH", "main")
JST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(JST)
TODAY = NOW.date().isoformat()
START = os.environ.get("IG_START_DATE", "2099-01-01")
DATE = os.environ.get("POST_DATE") or ""
DRY = os.environ.get("DRY_RUN") == "1"
LOG = "logs/ig_post_log.csv"
TRIGGER = os.environ.get("GITHUB_EVENT_NAME", "manual")


class Fail(Exception):
    pass


def log(status, content_date="", post_id="", note=""):
    os.makedirs("logs", exist_ok=True)
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["実行日時(JST)", "きっかけ", "結果", "投稿した日の分", "Instagram投稿ID", "メモ"])
        w.writerow([NOW.strftime("%Y-%m-%d %H:%M"), "自動" if TRIGGER == "schedule" else "手動", status, content_date, post_id, note])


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
        st = call("GET", cid, fields="status_code")
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise Fail(f"container failed: {st}")
        time.sleep(10)
    raise Fail("container not ready (5分待っても準備できず)")


def find_account():
    """投稿先の Instagram アカウントIDを調べる"""
    if IG_LOGIN:
        me = call("GET", "me", fields="user_id,username")
        return me, me.get("user_id") or me["id"]
    errors = []
    try:
        me = call("GET", IG_USER_ID, fields="id,username")
        return me, me["id"]
    except Fail as e:
        errors.append(str(e))
    try:
        for pg in call("GET", "me/accounts", fields="instagram_business_account{id,username}").get("data", []):
            ig = pg.get("instagram_business_account")
            if ig:
                return ig, ig["id"]
    except Fail as e:
        errors.append(str(e))
    raise Fail("Instagramアカウントが見つかりません: " + " / ".join(errors))


def pick_date():
    """Threads に投稿済みで Instagram に未投稿の、一番新しい日（開始日以降・今日まで）"""
    for d in sorted(os.listdir("posts"), reverse=True):
        f = f"posts/{d}"
        if START <= d <= TODAY and os.path.exists(f"{f}/POSTED") and not os.path.exists(f"{f}/IG_POSTED"):
            return d
    return None


def main():
    global DATE
    if not TOKEN:
        print("INSTAGRAM_TOKEN が未設定なので、Instagram への投稿はしません（準備中）")
        return 0
    DATE = DATE or pick_date()
    if not DATE:
        print("Instagram に出す分がありません（Threads 未投稿、開始日前、または投稿済み）")
        return 0
    folder = os.path.join("posts", DATE)
    if os.path.exists(os.path.join(folder, "IG_POSTED")):
        log("スキップ", DATE, note="投稿済み"); print("already posted", DATE); return 0
    p = json.load(open(os.path.join(folder, "post.json"), encoding="utf-8"))
    names = [os.path.splitext(n)[0] + ".jpg" for n in p["images"]]
    missing = [n for n in names if not os.path.exists(os.path.join(folder, n))]
    if missing:
        raise Fail(f"JPEG がありません: {missing}")
    if not 2 <= len(names) <= 10:
        raise Fail(f"Instagram のカルーセルは2〜10枚です（{len(names)}枚）")
    urls = [f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{folder}/{n}" for n in names]
    me, uid = find_account()
    print("トークンOK。アカウント:", me.get("username"), "\npost date:", DATE, "\nimages:", *urls, sep="\n  ")
    if DRY:
        print("DRY RUN: caption=\n" + p["image_caption"]); return 0

    # 重複チェック：今日(JST)すでに投稿があれば、自動実行では投稿しない（1日1回）
    for m in call("GET", f"{uid}/media", fields="id,timestamp", limit="5").get("data", []):
        ts = datetime.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(JST).date().isoformat()
        if ts == TODAY and TRIGGER == "schedule":
            print("今日はすでに Instagram に投稿があるのでスキップ:", m["id"]); return 0

    children = [call("POST", f"{uid}/media", image_url=u, is_carousel_item="true")["id"] for u in urls]
    for c in children:
        wait_ready(c)
    car = call("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(children), caption=p["image_caption"])
    wait_ready(car["id"])
    post_id = call("POST", f"{uid}/media_publish", creation_id=car["id"])["id"]
    open(os.path.join(folder, "IG_POSTED"), "w").write(f"{post_id}\n")
    log("成功", DATE, post_id); print("instagram published:", post_id)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        log("失敗", DATE, note=str(e)); print(e); sys.exit(1)
