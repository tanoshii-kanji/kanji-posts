"""集客データを logs/metrics.csv（アカウント）と logs/post_metrics.csv（投稿ごと）に記録する。
取れない数字は推測せず「取得不可」と書く。必要な権限: threads_manage_insights
"""
import csv, json, os, datetime, urllib.parse, urllib.request
API = "https://graph.threads.net/v1.0"
TOKEN = "".join(os.environ.get("THREADS_TOKEN", "").split())
if TOKEN.startswith("HAA"): TOKEN = "T" + TOKEN
JST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(JST).strftime("%Y-%m-%d %H:%M")
NA = "取得不可"

def get(path, **params):
    params["access_token"] = TOKEN
    try:
        with urllib.request.urlopen(f"{API}/{path}?{urllib.parse.urlencode(params)}", timeout=60) as r:
            return json.load(r), ""
    except urllib.error.HTTPError as e:
        return None, e.read().decode()[:200]

def append(path, header, row):
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new: w.writerow(header)
        w.writerow(row)

os.makedirs("logs", exist_ok=True)
me, _ = get("me", fields="id,username")
uid = me["id"]
fol, err = get(f"{uid}/threads_insights", metric="followers_count")
followers = fol["data"][0]["total_value"]["value"] if fol and fol.get("data") else NA
posts, _ = get(f"{uid}/threads", fields="id,timestamp,permalink,is_quote_post", limit="50")
own = [t for t in (posts or {}).get("data", [])]
log = list(csv.reader(open("logs/post_log.csv", encoding="utf-8")))[1:] if os.path.exists("logs/post_log.csv") else []
ok = [r for r in log if r[2] in ("成功", "一部失敗")]
tried = [r for r in log if r[2] in ("成功", "一部失敗", "失敗")]
rate = f"{len([r for r in log if r[2]=='成功'])}/{len(tried)}" if tried else "まだなし"
manual = len([r for r in log if r[1] == "手動"])
append("logs/metrics.csv",
       ["記録日時(JST)", "フォロワー数", "Threads上の投稿数", "自動投稿の成功/試行", "手動実行の回数", "運営費用(円)", "メモ"],
       [NOW, followers, len(own) if posts else NA, rate, manual, 0, ("insights権限なし: " + err[:80]) if followers == NA else ""])
date_of = {}
for r in log:
    if r[4]: date_of[r[4]] = r[3]
for t in own[:14]:
    ins, e = get(f"{t['id']}/insights", metric="views,likes,replies,reposts,quotes,shares")
    vals = {m["name"]: (m.get("values") or [{}])[0].get("value", m.get("total_value", {}).get("value")) for m in (ins or {}).get("data", [])}
    append("logs/post_metrics.csv",
           ["記録日時(JST)", "投稿ID", "投稿日時", "どの日の分", "閲覧数", "いいね", "コメント", "リポスト", "引用", "シェア", "URL"],
           [NOW, t["id"], t.get("timestamp", ""), date_of.get(t["id"], ""),
            *[vals.get(k, NA) for k in ("views", "likes", "replies", "reposts", "quotes", "shares")], t.get("permalink", "")])
print("記録しました。フォロワー:", followers)
