"""questions/bank.json から posts/<date>/ の画像7枚と post.json を作る。
使い方: python tools/gen_day.py [日付 ...]（省略時は posts/ にまだない日をすべて作る）
"""
from PIL import Image, ImageDraw, ImageFont
import sys, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.environ.get("KANJI_FONT", "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf")
W, H = 1080, 1350; BG = (28, 28, 36); WH = (255, 255, 255); Y = (255, 214, 90); G = (160, 160, 170)
# 大事な文字はすべて中央の正方形(上下135px内側)に収める。Instagramで正方形に切られても欠けない
FOOT = 1150
KSIZE = {1: 480, 2: 420, 3: 300, 4: 230}
def f(s): return ImageFont.truetype(FONT, s)
def c(d, y, t, fo, fi): d.text(((W - d.textlength(t, font=fo)) / 2, y), t, font=fo, fill=fi)
def page(n):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.text((60, FOOT), "たのしい漢字の時間", font=f(32), fill=G)
    t = f"{n}/7"; d.text((W - 60 - d.textlength(t, font=f(32)), FOOT), t, font=f(32), fill=G)
    return im, d
def build(day):
    out = os.path.join(ROOT, "posts", day["date"]); os.makedirs(out, exist_ok=True)
    n = 1
    for i, q in enumerate(day["questions"]):
        k, r, h = q["kanji"], q["reading"], q["hint"]
        im, d = page(n)
        c(d, 185, f"{day['theme']}、読めたら上位" if i == 0 else f"第{i+1}問", f(72 if i == 0 else 80), Y)
        s = KSIZE[min(len(k), 4)]; c(d, 610 - s // 2 - 60, k, f(s), WH)
        c(d, 880, "これ、なんて読む？", f(70), (230, 230, 230))
        c(d, 1000, "めくるとすぐ答え →", f(44), G)
        im.save(os.path.join(out, f"{n:02d}_q{i+1}.png")); n += 1
        im, d = page(n)
        c(d, 200, "答え", f(64), Y)
        c(d, 300, k, f(200 if len(k) <= 3 else 170), G)
        c(d, 540, r, f(150 if len(r) <= 4 else 115), WH)
        c(d, 760, h, f(48), (200, 200, 210))
        if q.get("also"): c(d, 840, f"（「{q['also']}」とも読みます）", f(40), G)
        if i < 2: c(d, 1000, "次の問題 →", f(44), G)
        im.save(os.path.join(out, f"{n:02d}_a{i+1}.png")); n += 1
    im, d = page(n)
    c(d, 330, "何問読めた？", f(110), WH); c(d, 510, "コメントで教えてね", f(64), Y)
    c(d, 700, "毎日3問 更新中！", f(56), WH); c(d, 790, "フォローしておくと見つけやすいよ", f(50), G); c(d, 900, "@tanoshii.kanji", f(50), G)
    im.save(os.path.join(out, f"{n:02d}_end.png"))
    q = day["questions"][0]
    also = f"\n（「{q['also']}」とも読みます）" if q.get("also") else ""
    post = {
        "date": day["date"], "theme": day["theme"], "level": day.get("level", ""),
        "questions": day["questions"],
        "images": sorted(x for x in os.listdir(out) if x.endswith(".png")),
        "image_caption": f"{day['theme']}、3問ぜんぶ読めたら上位。\nめくるとすぐ答えが出ます。\n何問読めたかコメントで教えてね。\n毎日3問更新中！フォローしておくと見つけやすいよ。\n\n#たのしい漢字の時間 #漢字クイズ #脳トレ #難読漢字",
        "threads_reply": f"1問目の答え：{q['kanji']}＝{q['reading']}{also}\n{q['hint'].split('　')[-1]}\n2問目・3問目の答えは画像をめくるとすぐ出ます。\n毎日3問更新中！フォローしておくと見つけやすいよ。",
    }
    json.dump(post, open(os.path.join(out, "post.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("built", day["date"])
if __name__ == "__main__":
    bank = json.load(open(os.path.join(ROOT, "questions", "bank.json"), encoding="utf-8"))["days"]
    want = set(sys.argv[1:])
    for day in bank:
        if (want and day["date"] in want) or (not want and not os.path.exists(os.path.join(ROOT, "posts", day["date"], "post.json"))):
            build(day)
