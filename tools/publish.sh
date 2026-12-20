#!/bin/bash
# 公開：点検に全部通った時だけ、読んだ画像を記録して公開する。 bash tools/publish.sh
set -euo pipefail
cd "$(dirname "$0")/.."; export PATH="/opt/homebrew/bin:$PATH"
git diff HEAD -- data/deals.jsonl | grep -q '^-{' && { echo 'NG 前からある特売の行が消えたか書き換わっている。履歴なので元に戻す（git diff data/deals.jsonl で見る）'; exit 1; }
python3 -I tools/check_prices.py
python3 -I tools/build.py
DAY=$(ls -d cache/2*/ | tail -1); DAY=${DAY%/}
python3 -I - "$DAY" <<'P'
import json,sys,pathlib
p=pathlib.Path('data/read.json'); d=json.loads(p.read_text()); day=pathlib.Path(sys.argv[1])
for x in (day/'new.txt').read_text().split() if (day/'new.txt').exists() else []: d.setdefault(x,day.name)
p.write_text(json.dumps(d,indent=0))
P
git add -A
git diff --cached --quiet && { echo '変わった所が無いので公開しない'; exit 0; }
git commit -qm "特売を更新 $(date '+%Y-%m-%d %H:%M')"
git push -q
echo '公開した：https://torikaran.github.io/kawaguchi-deals/ （反映まで1〜2分）'
