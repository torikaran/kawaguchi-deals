#!/bin/bash
# 取得：チラシを取り、新しい画像だけ文字にして、読みやすい大きさに切る。 bash tools/update.sh
set -euo pipefail
cd "$(dirname "$0")/.."; export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
python3 -I tools/fetch.py
DAY=$(ls -d cache/2*/ | tail -1); DAY=${DAY%/}
uv run -q --python 3.12 --with pyobjc-framework-Vision --with pyobjc-framework-Quartz python tools/ocr.py
if [ -s "$DAY/new.txt" ]; then uv run -q --python 3.12 --with pillow python tools/halves.py $(cat "$DAY/new.txt"); fi
echo "次：$DAY/new.txt の画像を cache/v/<名前>a.jpg と b.jpg で読み、data/deals.jsonl と data/events.jsonl に足す。終わったら bash tools/publish.sh"
