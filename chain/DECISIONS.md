# DECISIONS — บันทึกการตัดสินใจ (เพิ่มต่อท้ายเท่านั้น; แทนที่ด้วยรายการใหม่ ห้ามลบ) รูปแบบ: chain/templates/decision.md

### D-001 — ทำตามกติกาแบบเคร่งครัด   (2026-12-08, planner, active)
- Decision: ไม่ใช้วิธีที่ผู้จัดห้ามหรือยังไม่ตอบว่าใช้ได้ แม้อันดับบน public จะบ่งว่ามีคนใช้
- Why: F-21, F-23, F-24, F-26, F-27, F-31; ผลงานที่ผิดกติกาถูกตัดออกตอน code review (F-22)
- Rejected: จับคู่ test window กับ archive หรือ clip; ใช้ความละเอียดของไฟล์ export; ปรับ simulator จาก Test.csv — ผิดหรือเสี่ยงผิดกติกา
- Affects: ทุก stage; SPEC หัวข้อ Non-goals และ AC2

### D-002 — ตรึงชุด simulator variant ที่ S1 และใช้คะแนน public เพื่อเลือกเท่านั้น   (2026-12-08, planner, active)
- Decision: variant ทุกตัวประกาศและ commit ก่อนเทรน ชุด variant ถูกตรึงเมื่อ S1 ผ่าน gate คะแนน public ใช้เลือกระหว่าง candidate ที่สมบูรณ์และประกาศไว้แล้วเท่านั้น
- Why: F-24, F-25, F-26, F-27; คำถามตรง ๆ ยังไม่มีคำตอบ (F-31)
- Rejected: เพิ่มหรือปรับ variant หลังเห็นคะแนน public — ใกล้เคียงการปรับ generator เข้าหา test
- Affects: S1, S2, S5; SPEC AC5

### D-003 — แหล่งข้อมูลภายนอก   (2026-12-08, planner, active)
- Decision: ใช้ VTUAD v1.3.2 เฉพาะ strict-interval archives และไฟล์ metadata ตาม F-40; ไม่ใช้ HearMyShip หรือ ONC โดยตรง
- Why: F-12 ระบุว่า test สร้างจาก VTUAD v1.3.2; เวลาเหลือน้อย; แหล่งเพิ่มต้องประกาศ (F-20)
- Rejected: per-class archives อีกราว 26 GB — เกินเวลาและพื้นที่ที่มี
- Affects: S0, S1, compliance/DECLARATION.md

### D-004 — โมเดลของแต่ละ session   (2026-12-08, planner, active)
- Decision: session ที่สร้างงานใช้ Fable 5.2; session ของ reviewer ใช้ Opus 5.5; R0 ใช้ Opus 5.5 ใน Research mode
- Why: ผู้ใช้ให้ใช้ได้ทั้งสองรุ่น; reviewer คนละรุ่นกับผู้สร้างที่ gate ความเสี่ยงสูง
- Rejected: ใช้รุ่นเดียวทั้งหมด — เสียความเป็นอิสระของ reviewer
- Affects: RUN.md, PROMPT-LOG.md
