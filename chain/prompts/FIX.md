Fix or resume stage {STAGE_ID} — ครั้งที่ {N} จาก 3

แก้หรือทำต่อ stage {STAGE_ID} ให้จบในรอบเดียวตาม chain rules ใน `CLAUDE.md` ผมไม่ได้นั่งดู และจะกลับมาอ่านรายงานตอนจบ

อ่านก่อน: `chain/LEDGER.md`, prompt ของ stage ที่ {STAGE_PROMPT_LOCATION} และ {GATE_REPORT_OR_IN_FLIGHT_NOTE} prompt ของ stage ยังเป็นสัญญาของงานนี้ทั้งหมด: ขอบเขต path, เกณฑ์ และกรณีที่ต้องหยุด

เลือกทางตามสิ่งที่อ่านพบ
- Fix (gate ไม่ผ่าน): ทำบนไฟล์ของความพยายามที่ไม่ผ่าน และแก้เฉพาะ blocking issues ใน review หรือ gate report ล่าสุด การกู้ path ของ stage นี้จาก {CHECKPOINT} แล้วทำ stage ใหม่ตามข้อค้นพบ ทำได้เฉพาะเมื่อ review ระบุว่าต้องเปลี่ยนแนวทาง และให้คง `chain/` ไว้ตามเดิม
- Resume (session ก่อนค้างกลางทาง): ทำต่อจากบรรทัด "In flight" ของ ledger ไม่ทำเกณฑ์ที่ผ่านแล้วซ้ำ และทำ stage ให้จบตามที่ prompt ของมันกำหนด

ไม่ว่าทางใด
- รัน check ของทุกเกณฑ์ใน prompt ของ stage ซ้ำ และแสดงคำสั่งกับผลลัพธ์จริง
- ถ้าสิ่งที่ handoff รายงานเปลี่ยนไป ให้เขียน handoff ใหม่ด้วยค่าที่วัดซ้ำและชื่อ tag ใหม่ handoff ถูกตรึงเมื่อ gate ผ่านเท่านั้น
- จบตาม chain rules: อัปเดต ledger, commit, tag แล้วให้เจ้าของ gate เดิมตัดสินอีกครั้ง

หยุด เขียน gate report สถานะ BLOCKED แล้วยกให้ผม เมื่อนี่เป็นครั้งที่ 3 และยังมี check ไม่ผ่าน หรือเมื่อการแก้ต้องเปลี่ยน `SPEC.md` สองกรณีนี้เพิ่มจากรายการหยุดใน chain rules และใน prompt ของ stage ซึ่งยังใช้อยู่ทุกข้อ
