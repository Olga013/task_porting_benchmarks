"""Token usage by session and in total for the selected run.

Sums message.usage over assistant messages, deduplicated by message id.
usage: python3 usage_from_transcript.py [project transcript dir]
By default, read all sessions in the project selected by run.sh.
"""
import json
import os
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

if len(sys.argv) > 1:
  root = Path(sys.argv[1])
else:
  config = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
  project = os.environ.get("CLAUDE_CODE_PROJECT_DIR_NAME")
  if not project:
    sys.exit("Launch Claude with run.sh or supply a transcript directory.")
  root = config / "projects" / project

if not root.is_dir():
  sys.exit(f"Transcript directory unavailable: {root}")

totals = Counter()
print("| session | start | end | API calls | input | cache write | cache read | output | model |")
print("|---|---|---|---|---|---|---|---|---|")
for f in sorted(root.glob("*.jsonl"), key=lambda p: p.stat().st_mtime):
  seen, tot, times, models = set(), dict(i=0, cw=0, cr=0, o=0), [], set()
  for line in f.open():
    try:
      e = json.loads(line)
    except json.JSONDecodeError:
      continue
    if e.get("timestamp"):
      times.append(e["timestamp"])
    m = e.get("message") or {}
    if e.get("type") != "assistant" or not m.get("usage") or m.get("id") in seen:
      continue
    seen.add(m.get("id"))
    u = m["usage"]
    models.add(m.get("model", "?"))
    tot["i"] += u.get("input_tokens", 0)
    tot["cw"] += u.get("cache_creation_input_tokens", 0)
    tot["cr"] += u.get("cache_read_input_tokens", 0)
    tot["o"] += u.get("output_tokens", 0)
  if not seen:
    continue
  totals.update(tot)
  totals["calls"] += len(seen)
  fmt = lambda t: datetime.fromisoformat(t.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M")
  print(f"| {f.stem[:8]} | {fmt(min(times))} | {fmt(max(times))} | {len(seen)} | {tot['i']:,} | "
        f"{tot['cw']:,} | {tot['cr']:,} | {tot['o']:,} | {', '.join(sorted(models))} |")

if totals:
  print(f"| Total | | | {totals['calls']:,} | {totals['i']:,} | {totals['cw']:,} | "
        f"{totals['cr']:,} | {totals['o']:,} | |")
