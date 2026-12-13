# たのしい漢字の時間 — Threads 自動投稿

- 毎日 17:00（日本時間）ごろに、`posts/` の中の「まだ投稿していない一番古い日」の画像10枚（問題→ヒント→答え×3問＋最後の1枚）を Threads に投稿し、答えを書かないコメント（1問目のヒント）を付けます。
- 投稿が終わった日のフォルダには `POSTED` という印ができます。
- 止めたいとき：GitHub の「Actions」→「毎日の漢字クイズ投稿」→ 右上「…」→「Disable workflow」。
- 詳しい運用手順は [docs/運用手順.md](docs/運用手順.md)

## Instagram への同時投稿（準備済み・トークン待ち）
- Threads に投稿したすぐあとに、同じ10枚（JPEG）と本文を Instagram（tanoshii.kanji）にも投稿します（post_instagram.py）。
- GitHub の Secrets に `INSTAGRAM_TOKEN` を入れるまでは何もしません。12/13 の分から対象で、過去分はまとめて出しません。
- 1日1回だけ。投稿すると posts/<日付>/IG_POSTED と logs/ig_post_log.csv に記録します。
- トークンは「トークン自動更新」で Threads と一緒に毎月1日・15日に延長します。
