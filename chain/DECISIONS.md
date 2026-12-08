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

### D-009 — แกนของ simulator: การผสม, target และแหล่งข้อมูล   (2026-12-08, stage S1, active)
- Decision: หน้าต่างจำลอง = พื้นหลังจริงจาก store I2 (นาทีที่ไม่มีแถวผ่าน QC ครบสามตัวเป็น cell ขาด) + passage reference หนึ่งตัวจาก clip ในโฟลเดอร์ vessel ของ bank I1 วางบนกริด 450 ช่องช่องละ 2 วินาที แล้วเฉลี่ยเชิงเส้น 30 ช่องเป็นหนึ่งนาที; คูณ relative channel; ปรับขนาดด้วย g = s·B/((1 − s)·A) โดย A และ B คือพลังงานของ passage และของพื้นหลังบน cell ที่สังเกตได้ และ s คือ share ที่สุ่มจาก prior ของ variant; ผสมแบบเชิงเส้นบน cell ที่สังเกตได้ แล้วแปลงเป็น dB และปัด 0.1 dB หรือ dither ±0.05 dB แบบเดียวกันทุกหน้าต่างไม่ว่าจะเติมหรือไม่; target = `vnoise.sim.target.share` ของพลังงานที่เติมทั้งหมด (รวม ambient ของ clip) ต่อพลังงานรวม บน cell ที่สังเกตได้; `y_added` = มีพลังงานที่เติมบน cell ที่สังเกตได้; ไม่ใช้หน้าต่างที่มีแถว `MinRes_ERROR`; ไม่ใช้ 16 clip ในโฟลเดอร์ background; หน้าต่างลำดับ i มี RNG ของตัวเอง `SeedSequence([seed, crc32(variant), crc32(split)], spawn_key=(i,))`
- Why: F-02 และ F-28 (เศษและส่วนบน cell เดียวกันในหน่วยเชิงเส้น, เศษคือพลังงานที่เติมตามที่อยู่ในส่วนผสมรวม ambient); F-11 (พื้นหลังจริงบวกการเติมที่มาจากเสียงเรือที่บันทึก, บางหน้าต่างไม่เติม, มีทั้งเรือเล็กและเรือใหญ่, ambient ของ reference นับเป็นพลังงานที่เติม); F-12 (สรุปพลังงานรายนาที, ทิ้ง gain สัมบูรณ์ ดังนั้นขนาดมาจาก prior ไม่ใช่ระดับของ clip, ผสมกับพื้นหลังที่วัดจริง); F-13 (หนึ่งนาที = ค่าเฉลี่ยเชิงเส้นของ 30 segment ราย 2 วินาที); F-01 (cell ว่างคือข้อมูลขาด ไม่ใช่ความเงียบ); F-03 (พื้นหลังอาจมีเสียงเรือธรรมชาติ จึงใช้ตามเดิมโดยไม่กรอง); F-08 และ F-31 (ข้อมูลที่เปิดให้อยู่บนกริด 0.1 dB และความละเอียดของค่าต้องไม่เป็นสัญญาณ จึงใช้การปัดหรือ dither เดียวกันกับทุกหน้าต่าง); `reports/sa_profile.md` §7 (แถว `MinRes_ERROR` มีระดับรวมมัธยฐาน 111 dB เทียบกับ 94 dB, แถว sentinel −156.5 dB ถูก QC ตัด); RNG รายหน้าต่างทำให้ผลไม่ขึ้นกับขนาด batch, process หรือ hash seed (test `test_prefix_stability`, `test_same_seed_across_processes`)
- Rejected: ใช้ระดับสัมบูรณ์ของ clip — ขัด F-12; ลบ ambient ของ clip ก่อนเติม — ขัด F-11 และ F-28; ปัดค่าเฉพาะหน้าต่างที่เติม — กริดของค่าจะบอก label (F-31); RNG ร่วมทั้ง batch — ชุดตรวจจะเปลี่ยนตามขนาด batch
- Affects: `src/vnoise/sim/`, `data/processed/val/`; S2, W1

### D-010 — การแบ่งข้อมูลสำหรับ validation   (2026-12-08, stage S1, active)
- Decision: split `station` = ทุกหน้าต่างของสถานี 9, 10, 13; split `period` = หน้าต่างในบล็อก 7 วันที่กันไว้ของสถานีที่เหลือ (บล็อกนับจากวันแรกของสถานีตามนาฬิกา export, กัน 20% ของบล็อกที่มีข้อมูล อย่างน้อย 1 บล็อกถ้ามี ≥ 3 บล็อก, สุ่มด้วย seed [20261208, site_id]); วันแรกและวันสุดท้ายของบล็อกที่กันไว้ และหน้าต่างที่คร่อมสองบทบาท เป็น `guard` ไม่อยู่ในชุดใด; VTUAD แบ่งตาม `hull_id`: ต่อ label สุ่มลำดับ hull (seed [20261208, crc32(label)]) แล้วกันไว้จนได้อย่างน้อย 25% ของ clip ใน label โดยเหลือ hull ใน train อย่างน้อยหนึ่ง (label ที่มี hull เดียวอยู่ใน train ทั้งหมด); split ของ simulator: `train` (พื้นหลัง train, hull train), `period` และ `station` (พื้นหลังที่กันไว้, hull validation), `all` (ทุกอย่าง สำหรับเทรนรอบสุดท้ายหลัง validation)
- Why: SPEC Constraints ("Validation แบ่งกลุ่มตามสถานีและช่วงเวลาของ South African data และตาม `hull_id` ของ VTUAD") และ AC6; F-09 (พื้นหลังของ test อาจมาจากช่วงเวลาและอาจมาจากสถานีที่ไม่เคยเห็น); recorder ที่ย้ายระหว่างสถานีในกลุ่ม 9, 10, 13 ไม่เคยอยู่สถานีอื่น จึงไม่มี recorder ของสถานีที่กันไว้ในชุด train และกลุ่มนี้มีหน้าต่างพอ (138,406 anchor ที่มี 15 นาทีใช้ได้); วันกั้นทำให้หน้าต่าง `period` ห่างจาก train อย่างน้อย 24 ชั่วโมง (test `test_held_out_periods_never_overlap_train`); ไม่มีสอง recorder ใช้วันเดียวกันในสถานีใด (ตรวจแล้วตอนออกแบบ); hull หนึ่งมีได้ถึง 33 clip (handoff 00); F-27 (เทรนด้วย clip ทั้งหมดได้หลัง validation)
- Rejected: leave-one-station-out หลาย fold — S2 ต้องเทรนหลายโมเดลต่อ candidate เกินเวลาที่มี; สุ่มรายหน้าต่าง — หน้าต่างที่ติดกันซ้อนกัน 14 นาที; บล็อกแยกตาม recorder — บล็อกตามปฏิทินของสถานีกันทุก recorder ของสถานีพร้อมกันซึ่งเข้มกว่า; split 369/80/76 ของ VTUAD เอง — SPEC กำหนดให้แบ่งตาม `hull_id`
- Affects: `src/vnoise/splits.py`; S2 (เทรนบน split `train` เมื่อรายงานผล validation)

### D-011 — Variant v1-base   (2026-12-08, stage S1, active)
- Decision: `configs/variants/v1-base.yaml`: passage จาก clip ยืดหรือหดเวลา 0.5–3 เท่า (log-uniform) ไม่กลับทิศ วางจุดเริ่มแบบสุ่มโดยทับหน้าต่างอย่างน้อย 1 นาที (passage ล้นขอบหน้าต่างได้); channel แบบ mild (tilt −3 ถึง +3 dB/decade, ripple 1 dB); share ~ U(0.001, 0.999); หน้าต่างไม่เติม 25%; สุ่มสถานีเท่ากันแล้วสุ่มหน้าต่างในสถานี; หน้าต่างที่มีอย่างน้อย 12 นาทีที่ใช้ได้; ไม่มี cell ขาดสังเคราะห์; ปัด 0.1 dB; สุ่ม hull เท่ากันแล้วสุ่ม clip ใน hull
- Why: F-12 (time trajectory, relative channel และ energy ถูกแปร จึงสุ่มทั้งสามรอบค่ากลาง); F-14 (target ไม่ได้ถือว่า passage ยาวคงที่ จึงยืดหดเวลาหลายเท่า); BRIEF §1 แถว "Range–time geometry around CPA" (passage ที่อยู่ในหน้าต่างบางส่วนเกิดขึ้นได้) และแถว "Length of usable VTUAD passages" (clip ส่วนใหญ่ยาวไม่กี่นาที จึงยืดหดรอบความยาวที่บันทึก); BRIEF §1 แถว "Relative channel shape across the 25 bands" (ใช้ช่วงกลางที่แคบกว่าช่วงเต็มของแถวนี้); F-11 ("some windows have no addition" อ่านเป็นส่วนน้อย จึงใช้ 25%); F-14 (การตั้งค่าที่ใช้สร้างเป็นความลับ จึงใช้ prior ของ share ที่ไม่เอียงไปทางใดบน (0, 1)); F-09 (สถานีที่ไม่เคยเห็นเป็นไปได้ จึงไม่ให้สถานีใดครองชุด); F-01 (cell ว่างคือข้อมูลขาด จึงใช้ช่องว่างตามธรรมชาติของพื้นหลังจริง); F-08 กับ F-01 (ค่าอยู่บนกริด 0.1 dB ตามธรรมเนียม export) และ F-31 (ปัดทุกหน้าต่างเหมือนกัน); F-11 (มีทั้งเรือเล็กและเรือใหญ่ จึงสุ่มตาม hull ไม่ให้ hull ที่มี clip มากครอง)
- Rejected: passage ยาวคงที่ — ขัด F-14; สัดส่วนหน้าต่างที่ไม่เติม 50% เป็นค่ากลาง — "some" อ่านเป็นส่วนน้อย (v4-prior ครอบ 50%); ไม่ปัดค่า — กริดของค่าบอก label (F-31)
- Affects: `configs/variants/v1-base.yaml`, `data/processed/val/v1-base/`; S2

### D-012 — Variant v2-trajectory   (2026-12-08, stage S1, active)
- Decision: `configs/variants/v2-trajectory.yaml` = v1-base ยกเว้น time trajectory: ครึ่งหนึ่งเป็น `native` (ความยาวและลำดับเวลาตามที่บันทึก 2 ถึง 23 นาที) อีกครึ่งเป็น `envelope` คือเส้นระดับรอบจุดเข้าใกล้ที่สุด (CPA) ตลอดทั้งหน้าต่าง: ระยะ CPA 0.1–5 km (log-uniform), ความเร็ว 2–10 m/s, เลขชี้กำลังการแผ่ N 10–20, เวลา CPA −30 ถึง +45 นาทีจากต้นหน้าต่าง, ท้ายเรือดังกว่า 0–10 dB หลัง CPA; สเปกตรัมมาจาก clip ที่ถอดแนวโน้มระดับช้าของ clip ออก
- Why: BRIEF §1 แถว "Audible duration, large ship (>100 m), one hydrophone" (10–90 นาที มักยาวกว่าหน้าต่าง), "Audible duration, small craft (<25 m)" (1–15 นาที), "Range–time geometry around CPA" (r(t) = √(d² + v²(t − t0)²), d 0.1–5 km, v 2–10 m/s, t0 ในหน้าต่างหรือนอกหน้าต่างไม่เกิน 30 นาที), "Spreading exponent N" (10–20) และ "Aspect asymmetry" (ท้ายเรือดังกว่าหัวเรือ 5–10 dB); ฟิสิกส์: transmission loss N·log10 r ทำให้ความเข้มเป็นสัดส่วนกับ r^(−N/10); F-12 และ F-14 (time trajectory ถูกแปร ไม่มีความยาวคงที่); F-12 (การเติมมาจาก VTUAD จึงใช้สเปกตรัมจาก clip จริง)
- Rejected: เส้น CPA แบบเดียว — ไม่ครอบ passage สั้นตามที่บันทึก; สเปกตรัมเรือสังเคราะห์ — ขัด F-12
- Affects: `configs/variants/v2-trajectory.yaml`, `data/processed/val/v2-trajectory/`; S2

### D-013 — Variant v3-channel   (2026-12-08, stage S1, active)
- Decision: `configs/variants/v3-channel.yaml` = v1-base ยกเว้น channel แบบ wide: tilt −10 ถึง +10 dB/decade, ripple 3 dB, roll-off ลึก 0–30 dB ใต้ความถี่มุม 30–300 Hz (log-uniform) ความชัน 20–60 dB/decade, และ drift ไปครึ่งทางสู่ channel ที่สุ่มอีกตัวตลอด 15 นาที
- Why: F-12 (relative acoustic channel ถูกแปรก่อนผสม); BRIEF §1 แถว "Relative channel shape across the 25 bands" (roll-off 0–30 dB ใต้มุม 30–300 Hz, tilt ±10 dB/decade, ripple ±3 dB ต่อ band, เปลี่ยนช้าตามนาที) และ "Shallow-water low-frequency cutoff" (f_c ≈ 800/h Hz คือราว 16–80 Hz ที่ความลึก 10–50 m และ loss สูงใต้ f_c); ฟิสิกส์: Lloyd mirror ลดราว 6 dB ต่อ octave (20 dB ต่อ decade) ใต้ความถี่ที่ขึ้นกับเรขาคณิต จึงใช้ความชัน 20–60 dB/decade
- Rejected: gain ราย band สุ่มอิสระ — channel จริงเรียบตามความถี่; roll-off ลึกกว่า 30 dB — เกินช่วงใน BRIEF
- Affects: `configs/variants/v3-channel.yaml`, `data/processed/val/v3-channel/`; S2

### D-014 — Variant v4-prior   (2026-12-08, stage S1, active)
- Decision: `configs/variants/v4-prior.yaml` = v1-base ยกเว้น energy: หน้าต่างไม่เติม 50% และ share มาจาก SNR ของหน้าต่างที่สุ่ม uniform −25 ถึง +25 dB ด้วย s = 1/(1 + 10^(−SNR/10)) (s ราว 0.003–0.997 หนาแน่นใกล้ 0 และ 1)
- Why: BRIEF §1 แถว "Window share ↔ SNR mapping" (s = E_v/(E_v + E_b), SNR −25 ถึง +25 dB, ต้องมีหน้าต่าง s = 0 ซึ่งอัตราเป็นความลับ); F-11 (บางหน้าต่างไม่เติม ไม่ระบุสัดส่วน) และ F-14 (การตั้งค่าเป็นความลับ) จึงใช้ราวครึ่งเป็นขอบบนของ "some"
- Rejected: SNR กว้างกว่า ±25 dB — share ใกล้ 0 หรือ 1 จนแยกไม่ออกจากกรณีไม่เติมหรือเติมทั้งหมด; prior เดียวกับ v1 — ไม่ครอบรูปแบบ share แบบสองยอด
- Affects: `configs/variants/v4-prior.yaml`, `data/processed/val/v4-prior/`; S2

### D-015 — Variant v5-data   (2026-12-08, stage S1, active)
- Decision: `configs/variants/v5-data.yaml` = v1-base ยกเว้น: เลือกพื้นหลังตามปริมาณข้อมูล (สุ่ม anchor เท่ากันทั้ง pool ซึ่งสถานี 1 ครองส่วนใหญ่); ยอมหน้าต่างที่มีอย่างน้อย 8 นาทีที่ใช้ได้; ครึ่งหนึ่งของหน้าต่างมี cell ขาดสังเคราะห์ (นาทีหาย 1–4 นาทีเป็นช่วงที่ต้นหรือท้ายหรือกระจาย, cell กระจาย 2–10%, หรือ band บนสุด 1–3 band) โดยเหลือ cell อย่างน้อย 50%; dither ±0.05 dB แทนการปัด
- Why: F-09 (ไม่ทราบสัดส่วนของแต่ละสถานีในพื้นหลังของ test จึงใช้ปริมาณข้อมูลที่เปิดให้เป็นอีกทางเลือก); F-01 (cell ว่างคือข้อมูลขาด รูปแบบไม่ระบุ); F-08 (`dur` 1–360 วินาที และมีนาทีไม่เต็ม จึงมีช่วงหายที่ต้นหรือท้าย); F-13 (band ที่สูงกว่า fs/2 เป็น NaN จึงมีแบบ band บนสุดหาย); BRIEF §4 ข้อ 3 (ปิดนาทีและ band แบบ SpecAugment เพื่อเลียนแบบ NaN); F-01 และ F-31 (ธรรมเนียม export อาจไม่ปัดค่า และความละเอียดต้องไม่เป็นสัญญาณ จึง dither ทุกหน้าต่างเหมือนกัน)
- Rejected: cell ขาดที่ขึ้นกับว่าเติมหรือไม่ — ทำให้รูปแบบ NaN บอก label; ทิ้งหน้าต่างที่มีช่องว่างทั้งหมด — ตัดสถานี 3 และ 6 ออก
- Affects: `configs/variants/v5-data.yaml`, `data/processed/val/v5-data/`; S2

### D-016 — Variant v6-mix (variant รวม)   (2026-12-08, stage S1, superseded by D-018)
- Decision: `configs/variants/v6-mix.yaml` (`combined: true`) สุ่มทุกทางเลือกต่อหน้าต่าง: สุ่ม clip หรือ hull; native, stretch, envelope เท่ากัน; ยืดหด 0.5–4 เท่า; กลับทิศเวลา 25%; channel none, mild, wide เท่ากัน; ไม่เติม 30%; prior ของ share แบบ uniform หรือ SNR เท่ากัน; สถานีเท่ากันหรือตามปริมาณข้อมูลเท่ากัน; เกณฑ์ 15, 12 หรือ 8 นาทีเท่ากัน; cell ขาดสังเคราะห์ 30%; ปัดหรือ dither เท่ากัน
- Why: F-14 (การตั้งค่าที่ใช้สร้างเป็นความลับ) และ F-12 (ทั้งสามแกนถูกแปร) จึงสุ่มครอบทุกทางเลือกที่ v1–v5 ประกาศ (BRIEF §4 ข้อ 3: domain randomisation เป็นเกราะหลักต่อความไม่ตรงของ simulator); การกลับทิศเวลาเป็นการแปร time trajectory อีกแบบตาม F-12; สัดส่วนไม่เติม 30% อยู่ระหว่าง 25% ของ v1 และ 50% ของ v4; ความเป็นไปได้ของ "none" สำหรับ channel ครอบกรณีที่ channel ต่างจากต้นทางน้อย
- Rejected: variant รวมที่สุ่มค่าเดียวต่อชุด — ไม่ครอบการผสมของทางเลือก; ช่วงกว้างกว่า v1–v5 — ไม่มีเหตุผลจาก FACTS หรือ BRIEF รองรับ
- Affects: `configs/variants/v6-mix.yaml`, `data/processed/val/v6-mix/`; S2

### D-017 — ชุด validation, metric และ baseline   (2026-12-08, stage S1, active)
- Decision: ชุด validation 6 variant × 2 split (`period`, `station`) × 2,000 หน้าต่าง ที่ `data/processed/val/<variant>/<split>.npz` สร้างด้วย `make_batch(variant, 2000, split, seed, components=True)` จาก commit ที่ไม่มีการแก้ค้าง โดย seed = 1,000,000 + 1000 × เลขของ variant + (1 สำหรับ period, 2 สำหรับ station); `build.json` และ `MANIFEST.sha256` อยู่ใน `data/processed/val/` และ commit ด้วย `git add -f` (ไฟล์ชุดข้อมูลอยู่นอก git); metric: RMSE และ 1 − RMSE ของ share โดยทุกหน้าต่างน้ำหนักเท่ากัน และ ROC AUC ของ score เทียบกับ `y_added`; CI 95% จาก two-way cluster bootstrap 1,000 รอบ (สุ่มวันของพื้นหลังและ hull พร้อมกัน, seed 20261208); baseline: constant = ค่าเฉลี่ย target ของ batch split `train` 20,000 หน้าต่าง (seed 20261208) ของ variant เดียวกัน, physics = สัดส่วนพลังงานส่วนเกินเหนือ quantile q ต่อ band ภายในหน้าต่าง โดยเลือก q จาก {0, 0.1, 0.2, 0.3, 0.5} บน split `train` ของ v6-mix
- Why: SPEC I4; F-04 (metric และน้ำหนักเท่ากันทุกหน้าต่าง); F-38 (uncertainty ต้องคำนึงถึงการสังเกตซ้ำ) และ BRIEF §5 ("Uncertainty with repeated measurements": bootstrap แบบกลุ่ม) เพราะหน้าต่างจากวันหรือ hull เดียวกันไม่อิสระต่อกัน; `compliance/` ไม่อยู่ในรายการที่ S1 เขียนได้ จึงเก็บ manifest ไว้กับชุดข้อมูล; baseline ไม่ใช้ข้อมูล validation ในการ fit
- Rejected: bootstrap แบบ iid — ช่วงแคบเกินจริง; fit ค่าคงที่บนชุด validation — ใช้ข้อมูล validation ในการ fit; ชุดเล็กกว่า 2,000 — CI กว้างจนเทียบ candidate ไม่ได้
- Affects: `src/vnoise/eval.py`, `src/vnoise/baselines.py`, `data/processed/val/`; S2, W1, S5

### D-018 — Variant v6-mix (variant รวม) แทน D-016   (2026-12-08, stage S1, active)
- Decision: `configs/variants/v6-mix.yaml` (`combined: true`) คงค่าเดิมของ D-016 ทุกค่า: สุ่มทุกทางเลือกต่อหน้าต่าง (สุ่ม clip หรือ hull; native, stretch, envelope เท่ากัน; ยืดหดเวลา 0.5–4 เท่า; กลับทิศเวลา 25%; channel none, mild, wide เท่ากัน; ไม่เติม 30%; prior ของ share แบบ uniform หรือ SNR เท่ากัน; สถานีเท่ากันหรือตามปริมาณข้อมูลเท่ากัน; เกณฑ์ 15, 12 หรือ 8 นาทีเท่ากัน; cell ขาดสังเคราะห์ 30%; ปัดหรือ dither เท่ากัน) แก้เฉพาะเหตุผลของช่วงยืดหดเวลาซึ่ง D-016 ขัดกับตัวเอง
- Why: F-14 (การตั้งค่าที่ใช้สร้างเป็นความลับ) และ F-12 (time trajectory, channel และ energy ถูกแปร) จึงสุ่มครอบทุกทางเลือกที่ v1–v5 ประกาศ (BRIEF §4 ข้อ 3: domain randomisation); ช่วงยืดหด 0.5–4 เท่า: clip เรือใน bank ยาว 2 ถึง 23 นาที เมื่อยืดหดแล้วได้ราว 1 ถึง 92 นาที ตรงกับระยะเวลาที่ได้ยินใน BRIEF §1 แถว "Audible duration, small craft (<25 m)" (1–15 นาที) และ "Audible duration, large ship (>100 m), one hydrophone" (10–90 นาที) ส่วน 0.5–3 เท่าของ v1–v5 ให้ราว 1–69 นาที; การกลับทิศเวลาเป็นการแปร time trajectory อีกแบบตาม F-12; สัดส่วนไม่เติม 30% อยู่ระหว่าง 25% ของ v1 และ 50% ของ v4; channel แบบ none ครอบกรณีที่ channel ต่างจากต้นทางน้อย
- Rejected: ยืดหดเกิน 4 เท่า — clip ที่ยาวที่สุดจะยาวเกินขอบบน 90 นาทีของ BRIEF; ใช้ 0.5–3 เท่าเหมือน v1–v5 — ไม่ครอบเรือใหญ่ที่ได้ยินนานที่สุด; variant รวมที่สุ่มค่าเดียวต่อชุด — ไม่ครอบการผสมของทางเลือก
- Affects: `configs/variants/v6-mix.yaml`, `data/processed/val/v6-mix/`; S2
- Supersedes: D-016

### D-019 — สิ่งที่ตัดสินจากการตรวจอิสระก่อนตรึงชุด validation   (2026-12-08, stage S1, active)
- Decision: (1) คงการเลือกพื้นหลังตามที่ประกาศ แม้ใน v1–v4 ราว 2 ใน 3 ของชุด `station` มาจาก 7 วันของสถานี 9 และ 10 และ recorder หลักของสถานี 9 (ST300_201650217 ซึ่งบันทึกเป็นช่วงราว 5 นาที) ไม่ผ่านเกณฑ์ 12 นาที; เพิ่มผลรายสถานีในทุกชุด (`vnoise.eval.evaluate_by_station`) และในรายงาน baseline; (2) `ripple_db` คือส่วนเบี่ยงเบนมาตรฐานของ ripple ในแต่ละ band (Gaussian ที่ทำให้เรียบแล้วปรับให้ทุก band มีขนาดเท่ากัน รวม band ริม) ไม่ใช่ขอบเขต ±; (3) ป้าย `missing` เป็น `natural` เมื่อรูปแบบสังเคราะห์ไม่ได้ลบ cell ที่สังเกตได้เพิ่ม
- Why: ผลการตรวจอิสระของ S1 (`scratch/s1/review.md`); สถานี 9 และ 10 มีข้อมูลที่ผ่านเกณฑ์เพียง 3–4 วัน การสุ่มรายวันภายในสถานีจึงไม่ช่วย และการถ่วงตามปริมาณข้อมูล (ซึ่งให้สถานี 13 และ recorder ดังกล่าวมากขึ้น) มีอยู่แล้วใน v5 และ v6; F-09 (ไม่ทราบว่าพื้นหลังที่ใช้ให้คะแนนมาจากสถานีใดและสัดส่วนเท่าใด จึงเก็บทั้งสองแบบ); BRIEF §1 แถว "Relative channel shape across the 25 bands" ให้ ripple ±3 dB ต่อ band ซึ่งอ่านเป็นขนาดทั่วไปของ ripple จึงใช้เป็นส่วนเบี่ยงเบนมาตรฐาน; ป้ายที่ถูกต้องจำเป็นต่อการวิเคราะห์ข้อมูลขาดของ W1
- Rejected: เปลี่ยน v1–v4 เป็นสุ่มตามวันหรือตามปริมาณข้อมูล — ไม่แก้การที่สถานี 9 และ 10 มีข้อมูลน้อยและซ้ำกับ v5; ตัดสถานี 9 และ 10 ออกจากชุดที่กันไว้ — ลดจำนวนสถานีที่ไม่เคยเห็น
- Affects: `src/vnoise/eval.py`, `src/vnoise/baselines.py`, `src/vnoise/sim/channel.py`, `src/vnoise/sim/core.py`, `reports/s1_baselines.md`; S2, W1
