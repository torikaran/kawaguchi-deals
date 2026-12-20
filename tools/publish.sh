#!/bin/bash
# 公開：点検に全部通った時だけ、読んだ画像を記録して公開する。 bash tools/publish.sh
set -euo pipefail
cd "$(dirname "$0")/.."; export PATH="/opt/homebrew/bin:$PATH"
git diff HEAD -- data/deals.jsonl | grep -q '^-{' && { echo 'NG 前からある特売の行が消えたか書き換わっている。履歴なので元に戻す（git diff data/deals.jsonl で見る）'; exit 1; }
python3 -I tools/check_prices.py
python3 -I tools/build.py
git add -A
git diff --cached --quiet && { echo '変わった所が無いので公開しない'; exit 0; }
git commit -qm "特売を更新 $(date '+%Y-%m-%d %H:%M')"
git push -q
echo '公開した：https://torikaran.github.io/kawaguchi-deals/ （反映まで1〜2分）'
