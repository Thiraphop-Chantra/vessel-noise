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

### D-005 — เครื่องมือและสภาพแวดล้อม   (2026-12-08, stage S0, active)
- Decision: ใช้ uv กับ Python 3.13 (`requires-python = ">=3.13,<3.14"`) ล็อกทุกแพ็กเกจใน `uv.lock` และรันทุกคำสั่งผ่าน `./run` ซึ่งคือ `uv run --locked`; dependency ของ S0 คือ numpy, scipy, pandas, pyarrow, soundfile, pyyaml, torch และ pytest กับ ruff สำหรับพัฒนา
- Why: กฎของเครื่องผู้ใช้กำหนด uv; `uv.lock` มี hash ของทุกไฟล์จึงสร้างสภาพแวดล้อมซ้ำได้ (AC8, F-19, F-22); Python 3.13 ติดตั้งอยู่แล้วและมี wheel ครบ; torch ใส่เพราะ prompt ของ S0 ให้รายงานว่าใช้ MPS ได้หรือไม่; ตรวจด้วย `./run python -m vnoise.checks deps`
- Rejected: pip กับ requirements.txt — ไม่มี hash และขัดกฎของเครื่อง; conda — ต้องติดตั้งระดับเครื่อง; Python 3.14 — ไม่มีประโยชน์เพิ่มสำหรับงานนี้
- Affects: `pyproject.toml`, `uv.lock`, `run`; ทุก stage ที่มีโค้ด (stage ถัดไปเพิ่มแพ็กเกจด้วย `uv add`)

### D-006 — รูปแบบของ reference bank (I1)   (2026-12-08, stage S0, active)
- Decision: เก็บ band power เชิงเส้นของทุก segment 2 วินาทีที่ครบของแต่ละ clip เป็น float64 ที่ `seg/<clip_id>.npy` (`n_seg = n_samples // 64000`, `n_minutes = n_seg // 30`) โดยอ่านตัวอย่างเสียงเป็นค่า full-scale; `bank_index.parquet` มีคอลัมน์ตามสัญญา I1 และคอลัมน์เสริม `kind, sample_rate_hz, n_samples, utc_begin, utc_end, class_code, length_m, beam_m`; ไม่ใช้ `metadata.csv` ซึ่งมี MMSI
- Why: I1 และ F-13; float64 จำเป็นต่อเกณฑ์ 1e-9 ของ C3 (วัดได้ต่างกัน 0.0 บน clip สุ่ม 5 ตัว); segment ที่เลยนาทีสุดท้ายเก็บไว้เพื่อให้ S1 เลื่อนจุดเริ่มนาทีได้; `kind` (โฟลเดอร์ของ archive) ต่างจาก `label` เพราะมี 22 clip ในโฟลเดอร์ vessel ที่ label เป็น background
- Rejected: เก็บเฉพาะค่าเฉลี่ยรายนาที — เสียความละเอียดราย 2 วินาทีที่ I1 กำหนด; float32 — ไม่ผ่านเกณฑ์ 1e-9
- Affects: `src/vnoise/reference.py`, `src/vnoise/io/vtuad.py`, `data/processed/vtuad_bank/`; S1, S2, W1

### D-007 — Background store และนิยามหน้าต่าง 15 นาที (I2)   (2026-12-08, stage S0, active)
- Decision: เก็บทุกแถวของทุกสถานีโดยไม่ตัดแถวใด เรียงตาม recorder แล้วเวลา; `windows_index.parquet` มีหนึ่งแถวต่อ anchor (ทุกแถวเป็น anchor ได้) ตำแหน่งนาทีของแถวคือ floor((t − t0) / 60 วินาที + 0.5) และหน้าต่างคือตำแหน่ง 0 ถึง 14 ภายใน (site, recorder) เดียวกัน; แถวที่ valid ต้องผ่าน QC flag ของ archive ครบทั้งสามตัว; ถ้าหลายแถวตกตำแหน่งเดียวกัน แถว valid แรกเป็นตัวแทน; เพิ่มคอลัมน์ `file_kind` ใน store และ `n_present_minutes, row0, n_rows, n_error_rows` ใน index
- Why: I2 และ `reports/sa_profile.md`: มี 653 แถวที่ทุก band อ่านได้ −156.5 dB (ค่า sentinel) ซึ่งมีเฉพาะ flag `qc_25band_spread_ge6` ที่คัดออก; มี 8,684 แถวจากไฟล์ชนิด `MinRes_ERROR`; timestamp 98.77% อยู่ที่วินาที :00 ที่เหลือเป็นนาทีไม่เต็มตรงรอยต่อไฟล์
- Rejected: นิยาม valid ด้วย duration กับ finite เท่านั้น (ตามแผนของ S0) — รับแถว sentinel เข้าเป็นนาทีที่ใช้ได้; ตัดแถวที่ไม่ผ่าน QC ออกจาก store — เกณฑ์ C4 ต้องการจำนวนแถวเท่า `stations.csv`; index แบบหน้าต่างไม่ซ้อนกัน — S1 เลือกชุดย่อยจาก anchor ได้เอง
- Affects: `src/vnoise/io/sa.py`, `data/processed/sa_bg/`, `reports/sa_profile.md`; S1, S2, W1

### D-008 — กลไกของ test firewall   (2026-12-08, stage S0, active)
- Decision: `vnoise.infer.load_test()` เป็นโค้ดเดียวที่เปิด Test.csv; `./run python -m vnoise.checks firewall` สแกนไฟล์โค้ดและ config ทุกไฟล์ด้วยสองกฎ คือชื่อไฟล์ Test.csv และชื่อของตัวอ่าน โดยอนุญาตตาม path ที่ลงท้ายตรงกับรายการใน `src/vnoise/checks/firewall.py` ซึ่งจอง `src/vnoise/predict.py` กับ `tests/test_predict.py` ไว้ให้ S2; test ของ S0 ตรวจไฟล์จริงเฉพาะ schema ผ่าน `load_test(values=False)` ซึ่งอ่านแค่ header กับคอลัมน์ ID; checksum ของไฟล์ต้นฉบับ 6 ไฟล์ทำด้วยคำสั่ง `shasum` ไม่ใช่โค้ดของ pipeline
- Why: AC2, D-001, F-21; S2 ต้องเรียกตัวอ่านได้โดยไม่แก้ไฟล์ check ของ S0
- Rejected: ตรวจเฉพาะชื่อไฟล์ — ไม่จับโมดูลอื่นที่เรียกตัวอ่าน; ให้ check แฮชไฟล์ต้นฉบับเอง — เท่ากับโค้ดของ pipeline เปิดไฟล์ test นอกตัวอ่าน
- Affects: `src/vnoise/infer.py`, `src/vnoise/checks/firewall.py`, `tests/test_firewall.py`; S2 และทุก stage ที่มีโค้ด
