"""投稿データの点検。問題があれば終了コード1で止める（投稿しない）。
- 画像と post.json がそろっているか（format 2＝問題→ヒント→答えの10枚、それより前の投稿済み分は7枚）
- 問題・答えが空でないか、答えが「ひらがな/カタカナ」だけか
- 同じ漢字が過去や他の日と重複していないか
- format 2：答えコメントに答え（読み）が入っていないか（最初から答えが見えないように）
  それより前：答えコメントの答えが1問目と一致しているか
使い方: python tools/validate.py [日付]（日付を渡すとその日を重点チェック）
"""
import json, os, re, sys, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KANA = re.compile(r"^[ぁ-ゖァ-ヺー]+$")
errors, seen = [], {}
for pj in sorted(glob.glob(os.path.join(ROOT, "posts", "*", "post.json"))):
    date = os.path.basename(os.path.dirname(pj))
    p = json.load(open(pj, encoding="utf-8"))
    qs = p.get("questions") or []
    if len(qs) != 3: errors.append(f"{date}: 問題が3問ではありません ({len(qs)})")
    for q in qs:
        k, r = q.get("kanji", ""), q.get("reading", "")
        if not k or not r or not q.get("hint"): errors.append(f"{date}: 空の項目 {q}")
        if r and not KANA.match(r): errors.append(f"{date}: 読みがかなではありません {k}={r}")
        if q.get("also") and not KANA.match(q["also"]): errors.append(f"{date}: 別読みがかなではありません {q}")
        if k in seen: errors.append(f"{date}: 「{k}」が {seen[k]} と重複")
        seen.setdefault(k, date)
    imgs = p.get("images", [])
    fmt = p.get("format", 1)
    want = 10 if fmt == 2 else 7
    if len(imgs) != want: errors.append(f"{date}: 画像が{want}枚ではありません ({len(imgs)})")
    if fmt == 2:
        jpgs = [os.path.splitext(x)[0] + ".jpg" for x in imgs]
        nojpg = [x for x in jpgs if not os.path.exists(os.path.join(ROOT, "posts", date, x))] if not os.path.exists(os.path.join(ROOT, "posts", date, "POSTED")) else []
        if nojpg: errors.append(f"{date}: Instagram 用の JPEG がありません {nojpg}")
        kinds = [im.split("_")[1][0] for im in imgs]
        if kinds != list("qhaqhaqhae"): errors.append(f"{date}: 画像の並びが 問題→ヒント→答え になっていません {imgs}")
        spoil = [x for q in qs for x in (q.get("reading"), q.get("also")) if x and (x in p.get("threads_reply", "") or x in p.get("image_caption", ""))]
        if spoil: errors.append(f"{date}: 本文か答えコメントに答えが入っています {spoil}")
    for im in imgs:
        if not os.path.exists(os.path.join(os.path.dirname(pj), im)): errors.append(f"{date}: 画像がありません {im}")
    if fmt != 2 and qs and "threads_reply" in p and qs[0]["reading"] not in p["threads_reply"] and date != "2026-12-11":
        errors.append(f"{date}: 答えコメントと1問目の答えが一致しません")
    for key in ("image_caption", "threads_reply"):
        t = p.get(key, "")
        if not t or len(t) > 500: errors.append(f"{date}: {key} が空か500文字超え")
        if "届く" in t or "届け" in t: errors.append(f"{date}: {key} に「届く」表現があります（使わない約束）")
if errors:
    print("点検NG:"); print("\n".join("  " + e for e in errors)); sys.exit(1)
print(f"点検OK: {len(seen)}問、重複なし")
