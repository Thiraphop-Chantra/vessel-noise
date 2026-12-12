"""Rewrite the ledger's Current state, append one Log line and move the oldest Log line to the
archive verbatim; every other line of chain/LEDGER.md is kept byte for byte."""

from pathlib import Path

LEDGER, ARCHIVE = Path("chain/LEDGER.md"), Path("chain/log-archive.md")
STATE, LOGLINE = Path("scratch/s2r5/ledger_current_state.md"), Path("scratch/s2r5/ledger_log_line.md")

lines = LEDGER.read_text(encoding="utf-8").split("\n")
start = next(i for i, x in enumerate(lines) if x.startswith("## Current state"))
end = next(i for i, x in enumerate(lines) if x.startswith("## Gate verdicts"))
log = next(i for i, x in enumerate(lines) if x.startswith("## Log"))
state = STATE.read_text(encoding="utf-8").rstrip("\n").split("\n")
new = lines[:start] + state + [""] + lines[end:]
log = next(i for i, x in enumerate(new) if x.startswith("## Log"))
first = log + 1
assert new[first].startswith("- 2026-12-10 S1b จบ"), new[first][:40]
moved = new.pop(first)
while new and new[-1] == "":
    new.pop()
new.append(LOGLINE.read_text(encoding="utf-8").rstrip("\n"))
LEDGER.write_text("\n".join(new) + "\n", encoding="utf-8")

archive = ARCHIVE.read_text(encoding="utf-8").rstrip("\n")
header = "ย้ายเมื่อ 2026-12-12 โดย S2.5 ตามหัวข้อ Log ของ ledger (เก็บราว 10 บรรทัดล่าสุด)"
ARCHIVE.write_text(archive + "\n\n" + header + "\n\n" + moved + "\n", encoding="utf-8")
print(f"state lines {len(state)}, moved: {moved[:60]}")
