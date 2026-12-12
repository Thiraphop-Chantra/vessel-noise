"""Record the upload of c08 (user's instruction in chat): one H2 line under Gate verdicts, four
Current state lines rewritten, one Log line appended and the oldest Log line moved to the archive
verbatim. Every other line of chain/LEDGER.md is kept byte for byte."""

from pathlib import Path

LEDGER, ARCHIVE = Path("chain/LEDGER.md"), Path("chain/log-archive.md")
H2 = "- H2 2026-12-12 uploaded c08-ens-gbdt-v6mix-s5 → public 0.688459393 (Zindi ID 3fkKCu7m)"
STATE = {
    "- Chain: running": "- Chain: running · Active stage: S2.5 Modelling round 5 (รอบที่สามหลัง PC1) | Stage state: จบรอบแล้ว และอัป c08 แล้วที่ H2 (session อัปด้วย Claude in Chrome และบันทึกบรรทัด H2 ตามคำสั่งของผู้ใช้ในแชต) · รอบนี้ไม่เทรนและไม่มี candidate ใหม่ ตามที่ผู้ใช้เลือกในแชต (\"c08 อย่างเดียว (แนะนำ)\", D-042)",
    "- ข้อเสนอ H2:": "- H2 ของรอบนี้: อัป `candidates/c08-ens-gbdt-v6mix-s5/submission.csv` (SHA-256 eaf601b15cf16abacc30de73336270820db714591cb1e0d762399ef4bdfba2aa ตรง card, comment `c08-ens-gbdt-v6mix-s5`) เมื่อ 2026-12-12 ราว 07:21 UTC → Zindi ID 3fkKCu7m, public 0.688459393 (Share Added Vessel 0.311540606, Score Added Vessel 0.500555555); สูงกว่า c04 0.0018 ซึ่งอยู่ในช่วงความแปรปรวนของส่วน public ที่ gate report เขียนไว้",
    "- โควตา ณ": "- โควตา ณ 2026-12-12 07:21 UTC (หลังอัป c08): ใช้ไป 9/200; เหลือ 3 = 1 (12 ธ.ค. UTC ถึง 07:00 น. ของวันที่ 13) + 2 (13 ธ.ค. UTC ถึง 11:30 UTC = 18:30 น.); ไม่มี candidate เสนอสำหรับโควตาที่เหลือ",
    "- สถานะ D-104:": "- สถานะ D-104: โมเดลที่ได้ public สูงกว่า 0.753867825 = 0 จาก 8; `c00-constant` อัปแล้ว (0.788895253) จึงไม่ต้องกันโควตาวันที่ 13; final ตาม D-104 = `c00-constant` (f7QiaKob) กับโมเดลที่ดีที่สุด ซึ่งตอนนี้คือ c08 (3fkKCu7m, 0.688459393) โดย c04 (2HfL53YD, 0.686611885) ต่างเพียง 0.0018",
    "- ขั้นถัดไป": "- ขั้นถัดไป: S5 ตามแถว Plan: start check รันซ้ำ script gate ของ S2.5 อ่านบรรทัด H2 ทั้ง 9 บรรทัด แล้วเสนอ final ตาม D-104 · RUN.md ไม่ให้เปิด S2 รอบใหม่หลัง 20:00 น. วันที่ 12 ธ.ค.",
}
LOG = "- 2026-12-12 H2 — ผู้ใช้สั่งในแชตให้ session อัปโหลด c08 เองด้วย Claude in Chrome (\"อัป c08 ผ่าน Claude in Chrome ได้เลย\") และให้บันทึกบรรทัด H2 แทน (\"Yes, record it\") ซึ่งต่างจากกติกาข้อ 5 ที่ให้ผู้ใช้ทำเอง; ก่อนอัปตรวจ SHA-256 ของไฟล์ตรง card และหน้า Submissions ตรงกับ ledger (8/200, Daily 0/2); session อัป c08 (comment = cid) ราว 07:21 UTC; หน้า Submissions: c08 3fkKCu7m public 0.688459393 (Share Added Vessel 0.311540606, Score Added Vessel 0.500555555); รวม 9/200; ไม่ได้เลือก final (H4 เป็นของผู้ใช้); แท็บที่ session เปิดถูกปิดแล้ว; ข้อสังเกต: c08 สูงกว่า c04 (0.686611885) 0.0018 อยู่ในช่วงความแปรปรวนของส่วน public ตามที่ gate report เขียนไว้ล่วงหน้า, AUC ราว 0.5 และยังต่ำกว่า 0.753867825 กับ c00-constant"

lines = LEDGER.read_text(encoding="utf-8").split("\n")
state_start = next(i for i, x in enumerate(lines) if x.startswith("## Current state"))
gate_start = next(i for i, x in enumerate(lines) if x.startswith("## Gate verdicts"))
for prefix, text in STATE.items():
    hits = [i for i in range(state_start, gate_start) if lines[i].startswith(prefix)]
    assert len(hits) == 1, (prefix, hits)
    lines[hits[0]] = text
log_start = next(i for i, x in enumerate(lines) if x.startswith("## Log"))
last_gate = max(i for i in range(gate_start, log_start) if lines[i].startswith("- "))
lines.insert(last_gate + 1, H2)
log_start += 1
first = log_start + 1
assert lines[first].startswith("- 2026-12-10 S2.3 จบ"), lines[first][:40]
moved = lines.pop(first)
while lines and lines[-1] == "":
    lines.pop()
lines.append(LOG)
LEDGER.write_text("\n".join(lines) + "\n", encoding="utf-8")
archive = ARCHIVE.read_text(encoding="utf-8").rstrip("\n")
header = "ย้ายเมื่อ 2026-12-12 โดย S2.5 (หลังบันทึก H2 ของ c08) ตามหัวข้อ Log ของ ledger (เก็บราว 10 บรรทัดล่าสุด)"
ARCHIVE.write_text(archive + "\n\n" + header + "\n\n" + moved + "\n", encoding="utf-8")
print("moved:", moved[:50])
