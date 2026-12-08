# Fix or resume stage {STAGE_ID} — ครั้งที่ {N} จาก 3
ทำตาม chain rules ใน `CLAUDE.md` อ่าน `chain/LEDGER.md`, prompt ของ stage ที่ {STAGE_PROMPT_LOCATION} และ {GATE_REPORT_OR_IN_FLIGHT_NOTE}

- Fix: ทำบนไฟล์ของความพยายามที่ไม่ผ่าน และแก้เฉพาะ blocking issues ใน review หรือ gate report ล่าสุด เฉพาะเมื่อ review บอกว่าต้องเปลี่ยนแนวทาง ให้กู้ path ของ stage นี้จาก {CHECKPOINT} (คง `chain/` ไว้ตามเดิม) แล้วทำ stage ใหม่ตามข้อค้นพบ ไม่ว่าทางใด ให้รัน check ของทุกเกณฑ์ซ้ำและแสดงผลลัพธ์จริง
- Resume: ทำต่อจากบรรทัด "In flight" ของ ledger ไม่ทำเกณฑ์ที่ผ่านแล้วซ้ำ และทำ stage ให้จบตามที่ prompt ของมันกำหนด
- ไม่ว่าทางใด: ถ้าสิ่งที่ handoff รายงานเปลี่ยนไป ให้เขียน handoff ใหม่ด้วยค่าที่วัดซ้ำและชื่อ tag ใหม่ (handoff ถูกตรึงเมื่อ gate ผ่านเท่านั้น) แล้วจบตาม chain rules

ถ้านี่เป็นครั้งที่ 3 และยังมี check ไม่ผ่าน หรือการแก้ต้องเปลี่ยน SPEC: หยุด เขียน gate report สถานะ BLOCKED แล้วยกให้ผู้ใช้ (เพิ่มจากรายการหยุดใน chain rules และใน prompt ของ stage ซึ่งยังใช้อยู่ทุกข้อ)
