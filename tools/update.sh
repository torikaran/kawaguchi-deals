#!/bin/bash
# 取得：チラシを取り、新しい画像だけ文字にして、読みやすい大きさに切る。 bash tools/update.sh
set -euo pipefail
cd "$(dirname "$0")/.."; export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
python3 -I tools/fetch.py
DAY=$(ls -d cache/2*/ | tail -1); DAY=${DAY%/}
uv run -q --python 3.12 --with pyobjc-framework-Vision --with pyobjc-framework-Quartz python tools/ocr.py
