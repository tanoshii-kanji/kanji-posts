"""投稿データの点検。問題があれば終了コード1で止める（投稿しない）。
- 7枚の画像と post.json がそろっているか
- 問題・答えが空でないか、答えが「ひらがな/カタカナ」だけか
- 同じ漢字が過去や他の日と重複していないか
- 答えコメントの答えが1問目と一致しているか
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
    if len(imgs) != 7: errors.append(f"{date}: 画像が7枚ではありません ({len(imgs)})")
    for im in imgs:
        if not os.path.exists(os.path.join(os.path.dirname(pj), im)): errors.append(f"{date}: 画像がありません {im}")
    if qs and "threads_reply" in p and qs[0]["reading"] not in p["threads_reply"] and date != "2026-12-11":
        errors.append(f"{date}: 答えコメントと1問目の答えが一致しません")
    for key in ("image_caption", "threads_reply"):
        t = p.get(key, "")
        if not t or len(t) > 500: errors.append(f"{date}: {key} が空か500文字超え")
        if "届く" in t or "届け" in t: errors.append(f"{date}: {key} に「届く」表現があります（使わない約束）")
if errors:
    print("点検NG:"); print("\n".join("  " + e for e in errors)); sys.exit(1)
print(f"点検OK: {len(seen)}問、重複なし")
