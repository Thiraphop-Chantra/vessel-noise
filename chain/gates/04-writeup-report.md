# Gate report: W2 — Research write-up (PDF และแพ็กเกจโค้ด)      2026-12-11
**Self-check result:** PASS (C1, C3, C6 รันแล้วผ่าน; C2, C4, C5, C7, C8 เป็นของ reviewer และเตรียมหลักฐานไว้ข้างล่าง)     **Decision needed:** หลัง reviewer ของ W2 บันทึก PASS จะส่งฟอร์ม write-up ด้วย `writeup/final/paper.pdf` และ `writeup/final/code.zip` ชุดนี้ ใช่หรือไม่
(การตัดสินใจของผู้ใช้คือคำตัดสินของ gate ผู้ใช้เป็นคนบันทึกใน ledger)

ก่อนตอบว่าใช่ มีหนึ่งเรื่องที่เป็นของคุณคนเดียว: ประโยคสุดท้ายของหัวข้อ Reproducibility (หน้า 6) เขียนว่า "The code and this paper were prepared with the help of an AI coding assistant; I reviewed all of it and take responsibility for it, and the pipeline runs with open-source tools only, without the assistant." ประโยคนี้เป็นจริงเมื่อคุณอ่าน PDF และโค้ดแล้ว ถ้าต้องการถ้อยคำอื่น บอกได้ การแก้ใช้เวลาไม่กี่นาที (ลำดับคำสั่งอยู่ใน handoff)

กำหนดส่ง: ก่อน 11:30 UTC ของ 13 ธ.ค. 2026 (18:30 น. ตามเวลาไทย) ข้อความสำหรับฟอร์มอยู่ที่ `writeup/final/FORM.md` session นี้ไม่ได้ส่งฟอร์ม ไม่ได้โพสต์ และไม่ได้ push

## Evidence — หลักฐาน (ผลลัพธ์จริง ไม่ใช่คำกล่าวอ้าง)

รันบน `main` ที่ commit 3c192b5 ผลลัพธ์เต็มอยู่ใน `chain/handoffs/04-writeup.md` และ `scratch/w2/final_checks/`

- C1 (programmatic): `./run python writeup/checks/check_pdf.py writeup/final/paper.pdf` → "page limits: body 6 pages (limit 4 to 6), references from page 7, 9 pages in all (limit 10)"; "A4 pages: every page is 595.3 x 841.9 points (210 x 297 mm)"; "one column: 0 of 208 text rows hold two blocks side by side"; "body font serif, 10 to 11 pt: NimbusRomNo9L-Regu at 10.00 pt"; ครบ 11 ข้อ ok; PASS; exit 0  ✅
- C3 (programmatic): `./run python writeup/checks/check_pdf_numbers.py writeup/final/paper.pdf` → "typeset numbers, dates and times found in writeup/RESULTS.md: 458"; ไม่นำมาเทียบ: ป้ายรูปและตาราง 19, เลขอ้างอิง 14, เลขหน้า 9, รายการ References 74, ชื่อของแหล่งภายนอก 2 (CC BY 4.0 และ Oceans 3.0 ซึ่งตรวจกับ `compliance/DECLARATION.md`); "figure files: 4 included … SHA-256 equal to writeup/MANIFEST.csv"; PASS; exit 0  ✅
- C6 (programmatic): `./run python writeup/checks/check_package.py` → paper.pdf 0.24 MB และ code.zip 4.74 MB (เพดาน 10 MB); 190 ไฟล์; "fresh yes: equal to a new build"; แตก zip แล้วรัน `uv sync --locked`, `run_all.py` ("MANIFEST: all 71 files match writeup/MANIFEST.csv"), `check_results.py` (PASS), `check_numbers.py` (PASS), `make_macros.py --check` (OK) ทุกคำสั่ง exit 0; PASS  ✅
- ไม่ทำของเดิมพัง: `./run pytest -q` → 655 passed; `./run pytest writeup/checks -q` → 64 passed; `./run python -m vnoise.checks all` → PASS ทั้ง 7 ข้อ (firewall: violations 0); `ruff check` และ `ruff format --check` ผ่าน; `git diff --stat ec2e60c` ของไฟล์ที่ห้ามแก้ → ว่าง  ✅

### C2 (reviewer): เกณฑ์ F-33 ถึง F-38 อยู่ที่ใดในบทความ

| เกณฑ์ | สิ่งที่เกณฑ์ถาม | หัวข้อ รูป ตาราง (หน้า) |
|---|---|---|
| F-33 | กันสถานีหรือช่วงเวลาออกจากการเทรนและการปรับ ประกาศตัวระบุหน้าต่าง ขนาดตัวอย่าง และการ tune | "Held-out design" (หน้า 2) และ Table A1 (หน้า 8): สองสถานีกันทั้งสถานี, 20% ของบล็อก 7 วันที่สี่สถานี, hull 37 ลำ; "Candidates and names" (หน้า 2): ชุด validation เป็นชุดเลือกโมเดล ไม่ใช่ส่วนที่กันไว้; การ tune: "Hyperparameters were fixed by hand before training" และ "nothing was tuned for it" (หน้า 2); ขนาด: Table A1, caption ของ Table 1 (4,000 หน้าต่างต่อ variant), 42,097 หน้าต่างจริง (หน้า 3); ตัวระบุหน้าต่าง: ประโยคสุดท้ายของ "Held-out design" ชี้ไปยัง `code.zip` (`writeup/results/heldout_windows_real.csv` และ `heldout_windows_controlled.csv`) |
| F-34 | วางสัญญาณ band คู่กับค่าทำนาย รวมกิจกรรมอ่อน การรบกวน ข้อมูลขาด และความผิดพลาด พร้อมสรุปตัวอย่างทั้งหมด | "Cases" (หน้า 3) และ Figure 1 (หน้า 4): กรณี 1 ชัด, 2 อ่อน, 3 การรบกวน, 4 ข้อมูลขาด, 5 และ 6 ความผิดพลาด; "Real, unaugmented windows" (หน้า 3): สรุปทั้ง 42,097 หน้าต่าง และ percentile ของห้ากรณีจริงในสถานีของตัวเอง |
| F-35 | เทียบกับพลังงานที่รับได้หรือ baseline เสียงอย่างง่าย และมี control หรือ ablation ด้านสเปกตรัมหรือเวลา | Table 1 (หน้า 3): excess energy, received level, constant ทุก variant; "Controls and ablations" (หน้า 3 ถึง 4) และ Figure A1 (หน้า 9): สลับนาที, เฉลี่ยตามเวลา, เฉพาะ band ไม่เกินหรือเกิน 1 kHz, การเปลี่ยนส่วนผสมห้าแบบ; "AIS is not used" (หน้า 6) |
| F-36 | แผนที่ของ proxy สัมพัทธ์ พร้อม coverage การจัดเวลา หน่วย ความไม่แน่นอน ความสอดคล้องกับสัญญาณ และแยกเสียงรวมจากส่วนของเรือ | "Map" (หน้า 3) และ Figure 2 (หน้า 5): ค่าต่อสถานี ไม่ interpolate; สีแสดงเฉพาะ share ที่ทำนาย (แผง a, b) เสียงรวมแยกไว้ที่แผง c; ช่วง 95%; จำนวนหน้าต่าง วัน และปีต่อสถานีในรูป; "the map is not simultaneous"; สองพิกัดของ Saldanha Bay; กรณีศึกษาระบุสถานีและชี้กลับไปที่แผนที่ |
| F-37 | Interpretability: feature เสียงใดขับค่าทำนาย | "What drives the predictions" (หน้า 4) และ Figure A2 (หน้า 9): share ของสมาชิกเครือข่ายแยกตามเซลล์เทียบกับพลังงานที่เติมจริง, การบัง band และนาที, กลุ่ม feature ของสมาชิก tree; แผงขวาของ Figure 1; ไม่มีข้ออ้างเรื่องจำนวนหรือขนาดเรือ |
| F-38 | โค้ดที่รันได้พร้อมเวอร์ชันและวิธีรัน, ความไม่แน่นอนที่นับการสังเกตซ้ำ, อธิบายความล้มเหลวและหลักฐานที่ยังขาด, รายการ external data | "Reproducibility" (หน้า 6) และ `code.zip`; "Baselines and uncertainty" (หน้า 2): bootstrap ทั้ง cluster; ความล้มเหลว: กรณี 5 และ 6 (หน้า 3), "Public score and validation" ถึง "Order of events" (หน้า 4 ถึง 6), "Interpretation and limitations" (หน้า 6); "What would establish vessel identity or vessel-only energy" (หน้า 6); external data: "Data and scores" (หน้า 1) และรายการ [5], [6] (หน้า 7) |

### C4 (reviewer): รูปและตาราง

| รายการ (หน้า) | Caption | ชื่อแกนและหน่วยที่อยู่ในรูปหรือ caption |
|---|---|---|
| Table 1 (3) | มี | ชื่อคอลัมน์ครบ; caption ระบุว่าทุกค่าไม่มีหน่วย |
| Figure 1 (4) | มี | แกน Band (Hz) และ Minute; แถบสี "Level minus the band's median over the window (dB)" และ "Part of the share the network member assigns to a cell"; caption บอกว่าแถบสีอิ่มตัวและแถบขวาไม่เป็นเชิงเส้น |
| Figure 2 (5) | มี | แผง a: Longitude (°E), Latitude (°S), แถบมาตราส่วน 50 km, 20 km, 5 km; แถบสี Mean predicted share; แผง b: Mean predicted share; แผง c: Median (dB, export convention); คอลัมน์ Windows, Days, Years |
| Table 2 (5) | มี | ชื่อคอลัมน์ครบ; caption ระบุว่าไม่มีหน่วย |
| Table A1, Table A2 (8) | มี | ชื่อคอลัมน์ครบ; เวลาเป็น UTC |
| Figure A1 (9) | มี | แกน "1 − RMSE of the share" และ "ROC AUC of the score"; คำอธิบายสัญลักษณ์ในรูปและ caption |
| Figure A2 (9) | มี | Band centre (Hz), Minute of the window, Mean part of the window share, Rise of the RMSE when blanked, Rise of the RMSE when shuffled |

### C5 (reviewer): วินัยของข้ออ้าง

| ข้อ | ประโยคในบทความ (หน้า) |
|---|---|
| ค่าที่ไม่ได้ calibrate เรียก relative acoustic activity | "reported as relative acoustic activity" (1); "Both quantities are relative acoustic activity: not sound pressure, not a probability, and not a count or size of vessels" (3); ชื่อ Figure 2 (5); ย่อหน้าแรกของ "Interpretation and limitations" (6) |
| ไม่อ้างความดันสัมบูรณ์ ความน่าจะเป็น จำนวนหรือขนาดเรือ | ประโยคเดียวกันในหน้า 3 และ 6; "a case shows what the acoustics support, not an identified vessel" (3) |
| แยกเสียงรวมจากส่วนที่อนุมานว่าเป็นเรือ | "Colour shows only the inferred vessel-like part … Total sound is kept apart in panel c" (3); "it is the energy of an added recording, not ship-only energy" (1); "Nor is the target ship-only energy" (6) |
| ข้อมูลไม่มี label ไม่ใช่ negative ที่ยืนยันแล้ว | "they are errors by construction, not confirmed false alarms" (3); "an unlabelled window is not a confirmed negative" (6) |
| validation ของเราไม่ใช่ค่าประมาณของผลบนชุดที่ใช้ให้คะแนน | "The validation score is therefore not an estimate of the score on the scored data" (4); "the validation score is not an estimate of the score on the challenge's test set, and the cause of that gap is unknown" (6) |
| ไม่อนุมานจากคะแนนของค่าคงที่ (D-038) | "I report it as observed and infer nothing about them from it" (4) |

### C7 (reviewer): external data เทียบ `compliance/DECLARATION.md`

แหล่งเดียว: VTUAD (rebuilt) v1.3.2 โดย Yuan, Wang, Li, Chen, Zeng และ Liu; DOI 10.5281/zenodo.23037895; https://zenodo.org/records/23037895; CC BY 4.0; ต้นทาง Ocean Networks Canada, Oceans 3.0 อยู่ในย่อหน้า "Data and scores" (หน้า 1) พร้อมประโยค "No other external data is used" และในรายการอ้างอิง [5] (ชื่อผู้แต่งเต็มหกคน เวอร์ชัน licence และ DOI) กับ [6] (ONC, https://doi.org/10.17616/R3RW43) (หน้า 7) สคริปต์ของ C3 ยืนยันว่า DOI, URL และชื่อ licence ที่พิมพ์ก่อนรายการ References พบตามตัวอักษรใน DECLARATION

### C8 (reviewer): คะแนน public คู่กับ validation และลำดับเวลาของ PC1

- ตารางคะแนน: **Table 2 หน้า 5** มี 8 แถวตามลำดับการอัปโหลด (c01 ถึง c06, c00 ค่าคงที่, c07) สร้างจากตารางแรกของหัวข้อ 9 ของ `writeup/RESULTS.md` โดยโค้ด (`table_public` ใน `writeup/tex/paper_spec.py`) คำอธิบายอยู่ในหัวข้อ "Public score and validation" (หน้า 4 ถึง 5) และ "What was tested" (หน้า 5 ถึง 6) ซึ่งกล่าวถึงคำอธิบายทั้งหกแถวของ `RESULTS.md` และข้อที่ยังเป็นสมมติฐาน
- การเปิดเผย PC1: ย่อหน้า **"Order of events" หน้า 6** และ **Table A2 หน้า 8** มี 13 แถวตามตารางแรกของหัวข้อ 10 ของ `RESULTS.md` เวลา รหัส commit และตัวเลขคัดตามตัวอักษร คำบรรยายเขียนใหม่ให้ผู้อ่านนอกโปรเจกต์ (ตารางจับคู่ `EVENTS` ในไฟล์เดียวกัน)
- candidate ใดเลือกด้วยอะไร: ย่อหน้า "Candidates and names" (หน้า 2): สูตรที่รวมเป็น c07 มาจากสูตรของ c04 และ c03 ซึ่งเลือกจากคะแนน public และ AUC ของการอัปโหลดก่อนหน้า แล้ว c07 ถูกเลือกเป็นโมเดลของบทความด้วยคะแนน validation สูงสุดบน v8-mix-relchan (0.8883)

## What changed — สิ่งที่เปลี่ยน
- `writeup/final/paper.pdf`, `code.zip`, `FORM.md`, `PACKAGE_README.md`, `make_code_zip.py`, `make_form.py` — ไฟล์ที่ส่งและตัวสร้าง
- `writeup/tex/` — ต้นฉบับ ตัวสร้างตัวเลขจาก `RESULTS.md` และสคริปต์ build
- `writeup/checks/` — check สามตัว เครื่องมือดู PDF โมดูลร่วม และ test 64 ข้อ
- `chain/DECISIONS.md` — D-039 และ D-040; `chain/LEDGER.md` — บรรทัดคำตัดสินของ W1, Current state, Log
- `pyproject.toml`, `uv.lock` — pdfminer.six และ pypdfium2 ใน dev group; `SOURCES.md` — สองแถวของ Tectonic
- `scratch/w2/fresh_reader.md` — รายงานของผู้อ่านใหม่และสิ่งที่แก้

## Findings that affect later stages — ข้อค้นพบที่กระทบ stage ถัดไป
- S5: บทความเขียนว่า ถ้าผู้จัดตอบ U2 ว่าไม่อนุญาต candidate สองตัวของชุด B จะไม่เป็น final (D-101 ข้อ 8) และเปิดเผยว่าคะแนน public มีผลสองทาง คือการเลือกสูตรที่ประกาศแล้ว และจังหวะของการเปลี่ยนแผน `release/REPRODUCE.md` ควรเล่าลำดับเวลาเดียวกับ Table A2
- ถ้าอัป c08 หรือได้คำตอบของ U2 ก่อนส่งฟอร์มและต้องการให้บทความตามทัน ต้องทำตามขั้นตอนในหัวข้อ Caveats ของ handoff แล้วให้ reviewer ตรวจซ้ำ บทความฉบับนี้ยังถูกต้องตามสถานะ ณ เวลาที่ตรึงผล (เขียนว่า c08 ยังไม่อัป และยังไม่มีคำตอบ)

## Deviations from spec — สิ่งที่ต่างจาก spec (และข้อเสนอแก้ spec ถ้ามี)
- ไม่มีข้อใดต่างจาก `SPEC.md`
- ต่างจากแผนที่อนุมัติของ session: รูปผลหลัก (fig_controlled) ไม่อยู่ในบทความ คะแนนของมันเป็น Table 1 แทน และตารางการออกแบบ held-out ย้ายไป Supplementary material เพื่อให้เนื้อหา 6 หน้ามีที่สำหรับคำอธิบายที่ผู้อ่านใหม่ขอ (D-039 ข้อ 2)
- ไฟล์นอกรายการ "เขียนได้" ของ prompt ที่แก้: `pyproject.toml`, `uv.lock`, `SOURCES.md`; และรันคำสั่งนอก sandbox หนึ่งครั้งเพื่อให้ Tectonic ดึงไฟล์ TeX โดยผ่าน permission prompt
- ประโยคเปิดเผยการใช้ AI ครอบคลุมทั้งโค้ดและบทความ (prompt ระบุเฉพาะ AI coding assistant) เพราะบทความร่างด้วยผู้ช่วยตัวเดียวกัน (D-039 ข้อ 10)

## Blocked / waiting on — ติดอยู่ที่ใคร (เจ้าของ)
- Reviewer ของ W2 (Opus 5.5 session ใหม่): ตรวจ C1 ถึง C8
- ผู้ใช้ (H3): อ่าน PDF ยืนยันประโยคเปิดเผยการใช้ AI แล้วส่งฟอร์ม
- ของเดิมที่ยังค้าง ไม่ใช่ของ W2: c00 ค่าคงที่ได้ public สูงกว่าเกณฑ์ของ D-104, c08 ยังไม่มีบรรทัด H2, คำตอบของผู้จัดต่อ U2

## External content used — เนื้อหาภายนอกที่ใช้
- X1 (`research/BRIEF.md` §5 ถึง §6) — มีผลต่อ: รายการตั้งต้นของงานที่อ้าง ทุกรายการยืนยันซ้ำจาก X2
- X2 (Crossref, arXiv, JMLR) — มีผลต่อ: ข้อมูลบรรณานุกรมของ 12 รายการใน `references.bib`
- X3 (template ของผู้จัด) — มีผลต่อ: class ฟอนต์ ขอบ และหัวข้อของบทความ
- X4 (GitHub release และเอกสารของ Tectonic) — มีผลต่อ: การตรวจ SHA-256 ของตัว compile และวิธี compile แบบไม่ใช้เครือข่าย

## Spot-checks for you — จุดให้คุณสุ่มตรวจ (ไม่เกิน 3 ข้อ ราว 2 นาที)
1. เปิด `writeup/final/paper.pdf` หน้า 5 ดู Table 2: แถว c04 ต้องเป็น public 0.686611885 และแถว c00 ต้องเป็น 0.788895253 ตรงกับบรรทัด H2 ใน `chain/LEDGER.md`
2. รัน `shasum -a 256 writeup/final/paper.pdf writeup/final/code.zip` แล้วเทียบกับตารางใน `writeup/final/FORM.md`
3. อ่านหน้า 1 (ชื่อ ผู้เขียน Abstract) และประโยคสุดท้ายของหน้า 6 ว่าเป็นสิ่งที่คุณยินดีลงชื่อ

## Changes after the reviewer's verdict — สิ่งที่เปลี่ยนหลังคำตัดสินของ reviewer (2026-12-12)

- ฟอร์ม research write-up ถูกส่งแล้วเมื่อ 2026-12-11 18:35 UTC โดย session ของ W2 ด้วย Claude in Chrome ตามคำสั่งของผู้ใช้ หน้ายืนยันขึ้นว่า "Thanks for completing this form!"
- `paper.pdf` ที่ส่งคือฉบับที่ reviewer ตรวจ (SHA-256 d6b8b0c9f655caf84d714bbc1fef6fc3f1b223f57c4044bf844fc27ba8702f47)
- `code.zip` ที่ส่ง (192 ไฟล์, SHA-256 dd57092957adfd5c9ed9041ca00f5c5dd436fd7b91596d09611c667655a1376b) ต่างจากฉบับที่ reviewer ตรวจ (190 ไฟล์, SHA-256 5b89c595138b8106aa78461676acf91664ac6cda5db887aa33f7ea7efd3d6573) ที่ README, สคริปต์สองตัวที่เพิ่ม (`build_data.sh`, `rebuild_cache.sh`), `writeup/checks/check_package.py` และ `test_package.py` เหตุผลและหลักฐานอยู่ใน D-041 และใน handoff หัวข้อ Changes after the review ฉบับใหม่ไม่ได้ผ่าน reviewer ซ้ำ
- C6 รันซ้ำกับฉบับที่ส่ง: `./run python writeup/checks/check_package.py` → PASS (192 ไฟล์, fresh yes, บล็อกคำสั่งของ README ผ่าน 5 คำสั่ง) และข้อที่รายงานนี้เคยระบุว่ายังไม่ได้ตรวจ คือการสร้าง cache จากข้อมูลดิบในโฟลเดอร์ที่แตกจาก zip ถูกทดสอบแล้ว: รันครบ 2 ชั่วโมง 25 นาที exit 0 และผลลัพธ์ 68 จาก 71 ไฟล์ตรงทุกไบต์ อีก 3 ไฟล์ต่างเฉพาะเวลาเทรนและช่อง commit
- จุดให้คุณสุ่มตรวจ: เปิด `README.md` ใน `code.zip` หัวข้อ How to run ขั้นที่ 2 และอ่านสคริปต์สองตัว (รวมราว 150 บรรทัด) เพราะประโยคเปิดเผยการใช้ AI ในบทความเขียนว่าผู้เขียนตรวจโค้ดทั้งหมดแล้ว
