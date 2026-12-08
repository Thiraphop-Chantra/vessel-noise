# Pre-delivery check (chain-planner step 9) — 2026-12-08, ตรวจบน RUN.md และไฟล์เริ่มต้นที่ประกอบแล้ว

1. PASS — Requirements intact: เทียบรายการ intake ใน drafts/PLAN-STATE.md กับ SPEC.md, chain/FACTS.md และ prompt ทุกอัน ตัวเลขตรง: 1,500 แถว, [0,1], 2 ครั้งต่อ UTC day, 11:30 UTC และ 12:00 UTC ของ 13 ธ.ค. 2026, 10 MB, 4-6 หน้า (ไม่เกิน 10), 2 ใน 10 ได้ 0.20, 48 ชั่วโมง, 1e-6
2. PASS — Sessions complete: R0, S0, S1, S2 (ใช้ซ้ำ), W1, W2, S5 มี prompt; reviewer และ fix ใช้ prompt กลาง; ทุก session มีโมเดลและ environment; การแยก stage หรือย้ายโมเดลเขียนเป็น plan change (RUN.md §7); ตารางเติมช่องครบ 9 ช่อง ไม่มีช่องอื่น
3. PASS — Inputs reachable: ไล่บรรทัด "อ่านก่อน" และ Start check ของทุก prompt; ไฟล์เริ่มต้นอยู่ตาม path ที่ prompt ใช้; ไฟล์การแข่งขัน 6 ไฟล์อยู่ที่ data/raw/zindi/; research/BRIEF.md มาจาก R0 (ผู้ใช้บันทึก) และระบุไว้ในหัวข้อของ S1
4. PASS — Preconditions recorded: H0 (ผู้ใช้: ledger และ status ของ SPEC), คำตัดสินของ S0 และ R0 (S1 บันทึก), "S1 review: PASS" (reviewer), บรรทัด H1, H2, H3, H4 (ผู้ใช้); ขนาดไฟล์ที่ S0 เทียบอยู่ใน F-06 ถึง F-10
5. FIXED (ตอนตรวจ draft: แยก `src/vnoise/checks/` ให้แต่ละ stage มีไฟล์ของตัวเอง, ให้ S2 ใช้โมดูล `predict` แทนการแก้ `infer`, ระบุว่า `tests/` เขียนได้เฉพาะไฟล์ใหม่ของ stage) — เทียบคอลัมน์ Writes ใน ledger กับรายการ "เขียนได้" ของทุก prompt
6. FIXED (เพิ่ม C10 ใน S1 ให้ reviewer ตรวจ AC2) — AC1 ถึง AC12 จับคู่กับเกณฑ์ของ stage ครบ (AC11 และส่วนหนึ่งของ AC4, AC12 ตรวจโดยผู้ใช้ที่ H1, H3, H4); สัญญา I1 ถึง I9 มี field ที่ stage ถัดไปใช้
7. FIXED (บรรทัด Subagent ใน chain rules ขัดกับ final review ของ executing-plans; prompt reviewer อ้างชื่อส่วนเกณฑ์ไม่ตรงกับ prompt ของ stage) — อ่าน CLAUDE.md คู่กับ prompt ทุกอันและ RUN.md §2, §6, §7
8. PASS — Failure paths defined: RUN.md §7 ระบุ session ถัดไปของทุกกรณี (prompt Fix, รัน R0 ใหม่, กลับไป S0 หรือ R0, กลับมา Claude chat); ไม่มี session ใดรอการอนุมัติกลางทาง
9. PASS — Proportion: นอกบล็อก prompt RUN.md ยาว 99 บรรทัด ราวสองหน้าครึ่ง เกินเป้าสองหน้าเล็กน้อยจากตารางเวลาและตาราง checkpoint; chain map อยู่ใน ledger ที่เดียว, คำถามกับคำตอบอยู่ใน §1 ที่เดียว, prompt log เป็นไฟล์, เกณฑ์ของ stage อ้างรหัส AC
10. PASS — Wording provenance: prompt ทั้ง 10 อันผ่าน model-prompt-writer ทีละอัน มีไฟล์ reply ครบ; RULES, S0 และ FIX ถูกแก้หลังการตรวจนี้และเรียบเรียงใหม่อีกรอบ (reply รอบแรกเก็บเป็น *.reply.v1.md); ไม่มี fallback
11. FIXED (S0 และ FIX เคยเขียนว่าให้หยุด "เฉพาะ" กรณีของตัวเอง ซึ่งจะยกเลิกรายการหยุดใน chain rules) — ทุก prompt มีรายการเขียนที่รวม handoff และการอัปเดต ledger
12. PASS — External actions verified: การอัปโหลด การโพสต์ การส่งฟอร์ม และการเลือก final ทำโดยผู้ใช้หลัง check ทั้งหมด และตามด้วยการตรวจผลที่ระบุใน RUN.md §6; ไม่มี stage ใดตัดสินว่า gate ของตัวเองผ่าน
13. FIXED (หัวข้อของ RUN.md เปลี่ยนเป็นภาษาไทย; เพิ่มบรรทัดค่าที่กำหนดเองใน prompt; เพิ่มคำแปลไทยให้หัวข้อใน SPEC.md และ template) — ข้อ ASSUMED อยู่ใน §1; เอกสารจบด้วยบรรทัดบันทึก prompt และบรรทัดผลตรวจ

ผล: 13 จาก 13 (5 ข้อแก้แล้วจึงผ่าน)
