---
stage: <ID>-<name>
self_checks: PASS | FAIL     # ผลของ check ที่ session นี้รันเอง (ผลลัพธ์จริงอยู่ใต้ Delivered); คำตัดสินของ gate อยู่ใน ledger และ chain/gates/ ไม่ใช่ที่นี่
checkpoint: <tag เช่น s1-done-1>   # tag ที่ session นี้ใส่บน commit ที่มี handoff นี้
artifacts:
  - {path: <path>, what: <หนึ่งบรรทัด>, verified_by: "<check> → <ผล>"}
decisions: [D-0xx]            # รายละเอียดอยู่ใน chain/DECISIONS.md
assumptions: []               # stage ถัดไปห้ามถือเป็นข้อเท็จจริง
open_issues: []               # {issue, severity, owner_stage}
plan_changes: []              # {finding, affected_stages, proposed_change}
external_content: none        # หรือรหัส quarantine block
---
# Handoff <ID>-<name> → <ID ของ stage ถัดไป>
เขียนให้คนที่ไม่มีบริบทอื่นอ่านแล้วทำงานต่อได้ ห้ามเขียนว่า "ดูข้างบน"
## Delivered — สิ่งที่ส่งมอบ (path — คืออะไร — ตรวจอย่างไร พร้อมผลลัพธ์จริงของคำสั่ง)
## Facts the next stage can rely on — ข้อเท็จจริงที่ stage ถัดไปใช้ได้
## Caveats and limitations — ข้อควรระวังและข้อจำกัด
## Not done / out of scope — ยังไม่ได้ทำหรือนอกขอบเขต
## Suggested first step for the next stage — ก้าวแรกที่แนะนำ
