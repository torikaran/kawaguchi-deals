#!/bin/bash
# 毎日の更新を1本で流す：取得 → 文字起こし → Geminiが読む → 点検 → 公開。Claudeは使わない。 bash tools/auto.sh
cd "$(dirname "$0")/.."; export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin:$PATH" LANG=ja_JP.UTF-8
mkdir -p cache/log; LOG=cache/log/$(date +%Y-%m-%d_%H%M).txt
run(){
  set -euo pipefail
  bash tools/update.sh
  DAY=$(ls -d cache/2*/ | tail -1); DAY=${DAY%/}
  if [ -s "$DAY/new.txt" ]; then
    uv run -q --python 3.12 --with pillow python tools/gemini_read.py --out "$DAY/gemini.json"
    python3 tools/merge.py "$DAY/gemini.json"
  fi
  bash tools/publish.sh
}
( run ) >"$LOG" 2>&1; E=$?
tail -5 "$LOG"
if [ $E -ne 0 ]; then osascript -e 'display notification "Claudeに「特売の更新が止まった」と伝えてください" with title "特売の更新が止まりました"' >/dev/null 2>&1; fi
exit $E
