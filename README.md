# 川口市 特売ダッシュボード

埼玉県川口市のスーパー・ドラッグストアの特売を、今日・明日・明後日で比べるページです。
公開ページ：https://torikaran.github.io/kawaguchi-deals/

「今日」は開いた日の日本時間で自動で決まります。順位・🔥ラベル・結論・待ち推奨も、データから自動で作られます。

## 更新の手順（毎朝）

| 順 | やること | コマンド |
|---|---|---|
| 1 | チラシの一覧と画像を取る（約30秒） | `python3 -I tools/fetch.py` |
| 2 | 画像を文字にする（新しい画像だけ） | `uv run --python 3.12 --with pyobjc-framework-Vision --with pyobjc-framework-Quartz python tools/ocr.py` |
| 3 | 新しい画像（`cache/<日付>/new.txt`）の値段を**画像で確かめて** `data/deals.jsonl` `data/events.jsonl` に足す。読み終えた画像は `data/read.json` に足す | `tools/crop.py`・`tools/halves.py` で拡大 |
| 4 | 検査してページを作る | `python3 -I tools/build.py` |
| 5 | 公開する | `git add -A && git commit -m "特売を更新" && git push` |

## 決まり

- ジャパンミート鳩ヶ谷店の豚肉（精肉）は載せない。混ざると `build.py` が止まる。
- 「普段から安い」などの一般論は書かない。チラシで確かめられない店は、推測せず「確認不可（理由）」と出す。
- 文字起こしの数字はそのまま使わない。画像で見た値段だけを入れる。
- 同じチェーンでも店ごとに値段が違うことがある（例：サミットの塩銀さけは青木店777円・赤井店888円）。店ごとの画像が別なら見比べてからまとめる。
- 内臓・味付けの肉は豚肉・鶏肉の順位に入れない。重さの書いていない品は「1切あたり」などを `per` に書く。
- AIでの取得を断っているサイト（トクバイ・業務スーパー公式・セイムス公式など）には取りに行かない。
- 期限が切れた行も消さない。価格の履歴になる（見やすい表は `data/価格履歴.md`）。

## データの書き方（`data/deals.jsonl`、1行に1つ）

`cat` 分類（`data/criteria.json` の名前）／`stores` 店（`tools/stores.json` の id）／`item` 商品・部位・産地／`size` 容量／`price` 税抜／`tax` 税込（チラシの表記どおり）／`g` 100g単価を出すための重さ／`from` `to` 期間／`until` その日の終わる時刻（朝市など）／`note` 条件／`unverified` 今回のチラシで確かめていない物／`kind` 目玉の種類（`cat` が `other` の時）

🔥の基準（税抜）は `data/criteria.json` の `hot`（🔥激アツ）と `super`（🔥🔥超特大）です。

表示の確認：`index.html?now=2026-12-21T08:00` のように付けると、その時刻の見え方になります。
