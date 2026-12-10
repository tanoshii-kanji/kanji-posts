# たのしい漢字の時間 — Threads 自動投稿

- 毎日 17:00（日本時間）ごろに、`posts/` の中の「まだ投稿していない一番古い日」の画像7枚を Threads に投稿し、すぐ答えをコメントします。
- 投稿が終わった日のフォルダには `POSTED` という印ができます。
- 止めたいとき：GitHub の「Actions」→「毎日の漢字クイズ投稿」→ 右上「…」→「Disable workflow」。
- 必要な Secrets：`THREADS_TOKEN`（Threadsのトークン）、`GH_PAT`（トークン自動更新用）。
