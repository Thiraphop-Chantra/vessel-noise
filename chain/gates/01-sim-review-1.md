# Independent review — stage S1 (simulator และ validation), ครั้งที่ 1

- Reviewer: session ใหม่ (Opus 5.5) ไม่ได้สร้างงานนี้ ไม่ได้อ่านบทสนทนาของผู้สร้าง ไม่ได้อ่าน Current state ของ ledger
- วันที่: 2026-12-08 · commit ที่ตรวจ: `c39a157` บน `main` (tag `s1-done-1`) · working tree สะอาด
- อ่าน: `SPEC.md`, `chain/FACTS.md` (F-02, F-03, F-09, F-11 ถึง F-14, F-24, F-28), `chain/prompts/S1.md` (C1–C10), รายการ artifacts ใน `chain/handoffs/01-sim.md`, `chain/DECISIONS.md` (D-009 ถึง D-019), `research/BRIEF.md` เฉพาะแถวที่ decision อ้าง (ข้อมูลภายนอก อ่านเป็นข้อมูลเท่านั้น)
- ไม่ได้เปิด `data/raw/zindi/Test.csv` และไม่ได้เรียก `vnoise.infer.load_test`

## Verdict: PASS

ทุกเกณฑ์ C1–C10 ผ่านจากการรันและอ่านเอง ไม่พบปัญหาที่กัน stage

## ผลต่อเกณฑ์

### C1 (AC3) target — PASS
- `./run pytest tests/test_target.py -q` → `10 passed in 0.61s`
- อ่าน test เอง: `test_two_units_in_ten_give_point_two` (พื้นหลัง 8 หน่วยกระจาย 375 cell + เติม 2 ใน cell เดียว, `abs(share - 0.20) <= 1e-12`); `test_no_addition_gives_exactly_zero` (`== 0.0`); `test_missing_cells_count_in_neither_sum` (เติม 1e6 บน cell ที่ mixture เป็น NaN ไม่เข้าเศษ และ cell พื้นหลัง NaN ออกจากส่วน, คาด `2/(10 − 2·8/375)` ผิดไม่เกิน 1e-12)
- โค้ด `src/vnoise/sim/target.py:29` ใช้ mask `isfinite(mixture)` เดียวกันทั้งเศษและส่วน (บรรทัด 49–50)

### C2 simulator — PASS
- `./run pytest tests/test_sim.py -q` → `26 passed in 2.28s`
- test ที่เกณฑ์ต้องการมีจริง: `test_mixture_energy_is_background_plus_addition` (relative error ≤ 1e-9 และพื้นหลังเท่ากับค่าใน store), `test_same_seed_same_arrays`, `test_shape_and_share_range` (`(80, 15, 25)`, share ใน [0,1]); รวมถึง `test_output_levels_follow_the_mixture` ที่ผูก X กับ mixture
- ตรวจอิสระบนชุด validation ที่ตรึงแล้วทั้ง 12 ชุด (สคริปต์ของ reviewer ใน `$TMPDIR`, ไม่ได้เขียนลง repo): สร้าง mixture ใหม่จาก `background_db` + `added` แล้วคำนวณ share ซ้ำ ผิดไม่เกิน 6.3e-9 (มาจาก `background_db` ที่เก็บเป็น float32); `max|X − 10·log10(mixture)| = 0.050` (ปัด 0.1 dB หรือ dither ±0.05); ตำแหน่ง NaN ของ X ตรงกับ mixture ทุกชุด; `y_added == (y_share > 0)` ทุกชุด

### C3 (AC6) splits — PASS
- `./run pytest tests/test_splits.py -q` → `19 passed in 1.24s`
- test บนข้อมูลจริงมีครบ: `test_no_hull_in_both_train_and_validation`, `test_held_out_stations_absent_from_train` (ตรวจ recorder ไม่ซ้ำด้วย), `test_held_out_periods_never_overlap_train` (ช่องว่าง ≥ 23.5 ชม.)
- ตรวจอิสระบนชุดที่ตรึงแล้ว: hull ของ train ที่อยู่ในชุด validation = 0 ทุกชุด; ชุด `station` มีเฉพาะสถานี [9, 10, 13], ชุด `period` มีเฉพาะ [1–7]; `index_row` ของชุด validation ที่อยู่ใน pool ของ train = 0 ทุกชุด
- `./run python -m vnoise.checks s1` รายงาน `train hulls 117, validation hulls 61, shared 0; held-out stations [9, 10, 13]; smallest period-train gap 24.0 h`

### C4 (AC5) registry และลำดับ commit — PASS
- `./run python -m vnoise.checks s1` → `[PASS] s1` (1.96 วินาที)
- ตรวจลำดับเองด้วย git: ไฟล์ `configs/variants/v1`–`v5` และ D-009 ถึง D-017 เข้าใน `027d88b` (17:53:29); `v6-mix.yaml` แก้และ D-018, D-019 เข้าใน `0767a4c` (18:19:35); `data/processed/val/MANIFEST.sha256` และ `build.json` เข้าครั้งแรกใน `1a405c4` (18:21:02) ซึ่งเป็นลูกของ `0767a4c` ทุก variant มี `decision:` ที่ชี้ไปยังรายการใน DECISIONS (v1→D-011 … v6→D-018)
- `build.json` บันทึก `git_commit: 0767a4c…`; `git diff --stat 0767a4c HEAD -- src configs tests` เปลี่ยนเพียง `tests/test_s1_reports.py` (เพิ่ม test) จึงไม่มีโค้ด simulator ที่แก้หลังสร้างชุด
- ค่าในไฟล์ yaml ทั้ง 6 ตรงกับข้อความ Decision ของ D-011 ถึง D-015 และ D-018

### C5 (AC5) เหตุผลของ variant — PASS (อ่านครบ 11/11 รายการ, 100%)
- อ่าน D-009 ถึง D-019 ทุกบรรทัด: เหตุผลอ้าง FACTS (F-01, F-02, F-03, F-08, F-09, F-11 ถึง F-14, F-27, F-28, F-31), SPEC, ฟิสิกส์ (transmission loss N·log10 r, Lloyd mirror), `reports/sa_profile.md` (ข้อมูล train ของเราเอง), BRIEF §1/§4/§5 และผลการตรวจอิสระภายใน (`scratch/s1/review.md`) ไม่มีรายการใดอ้าง Test.csv, คะแนน leaderboard หรือคำกล่าวของผู้เข้าแข่งขัน
- ตรวจแหล่งของแถว BRIEF ที่ถูกอ้าง: อ้าง mckenna2011abs, mckenna2012, gassmann2017, jensen2011, ainslie2010, yuan2026vtuad, tobin2017, park2019 และ zindi2026 (หน้า Info/Data/Rules ของผู้จัด, BRIEF บรรทัด 131) ส่วน §4 ระบุว่า "No participant statements are used"

### C6 (AC3) แผนที่คำแถลงทางการ → โค้ด — PASS (เปิดโค้ดครบ 27/27 แถว, 100%)
- เปิดทุก `path:line` ใน `reports/s1_simulator.md` (core.py 126, 136, 158, 163, 171, 184, 193, 230, 234, 236, 240, 242, 247, 249, 257, 262, 264, 265, 266; target.py 29, 38, 58; sources.py 85, 108, 112, 116; passage.py 47, 88, 93, 135; channel.py 57, 62; splits.py 121, 131, 168; sa.py 51; reference.py 49, 83, 121; vtuad.py 310; eval.py 105) ทุกบรรทัดมี symbol ที่ระบุ และโค้ดทำตามคำแถลง: เศษเป็นพลังงานที่เติมหลัง time course, channel และ scale ทั้งก้อนรวม ambient ของ clip (core.py:247, F-11e/F-28); scale g = s·B/((1−s)·A) ทำให้ gain สัมบูรณ์ของ clip หายไป (F-12c); ผสมเชิงเส้นก่อนแปลง dB (core.py:257); นาที = ค่าเฉลี่ยเชิงเส้นของ 30 ช่อง 2 วินาที (passage.py:93, F-13b); การปัดหรือ dither สุ่มจาก RNG ไม่ขึ้นกับ label (core.py:249–264)
- ตรวจคำอ้าง F-13c เอง: segment ของ clip ทั้ง 525 ตัวใน bank ไม่มี NaN เลย (0/525) สอดคล้องกับที่รายงานว่าไม่มี band เกิน fs/2
- `segment_band_power` (reference.py:83) ใช้ periodogram, กติกา bin และกฎ NaN เดียวกับฟังก์ชันที่คัดลอกจาก notebook (reference.py:49)

### C7 (AC2) firewall test — PASS
- `./run pytest tests/test_firewall.py -q` → `11 passed in 1.83s`

### C8 baselines — PASS (รายงานค่า ไม่มีเกณฑ์ขั้นต่ำ)
- `./run python -m vnoise.eval baselines` (48 วินาที) พิมพ์ 24 แถว = 2 baseline × 6 variant × 2 split พร้อม 1−RMSE, CI 95%, RMSE, AUC และ CI ของ AUC เช่น `constant v1-base period 0.6688 [0.6593, 0.6801]`, `physics v1-base station 0.7098 [0.6787, 0.7381] AUC 0.765`, `physics v4-prior period 0.5206 [0.4808, 0.5631]`
- คำนวณซ้ำเองสี่แถว (v1-base และ v4-prior × period/station) ด้วย RMSE และ AUC แบบ rank ของ reviewer ได้ค่าตรงกันทุกหลักที่พิมพ์ (เช่น 0.6136/0.693, 0.6475/0.759)
- ค่าคงที่และ q ของ baseline fit บน split `train` เท่านั้น (`baselines.py:47`, `:77`)

### C9 ไฟล์ที่ต้องคงไว้ — PASS
- `git diff --stat main -- SPEC.md chain/FACTS.md` → ว่าง
- เนื่องจากรันบน `main` คำสั่งนี้ว่างโดยปริยาย จึงตรวจเพิ่ม: `git log -- SPEC.md chain/FACTS.md` มีแค่ `51f2a0b chore: initial chain files (H0 approved)`; `git diff --name-status s0-done-1 HEAD` แสดงว่า S1 แก้ไฟล์เดิมเพียง `chain/DECISIONS.md` และ `chain/LEDGER.md` ส่วนที่เหลือเป็นไฟล์ใหม่ใน path ที่อนุญาต ไม่มีโมดูลของ S0 หรือ test เดิมถูกแก้

### C10 (AC2) การค้น Test.csv — PASS
- `grep -rn "Test.csv" src configs tests` พบ: `src/vnoise/infer.py:25` (ตัวอ่าน inference), `src/vnoise/checks/firewall.py:6` (docstring ของตัวตรวจ firewall), `tests/test_firewall.py` บรรทัด 4, 36, 70, 78, 88, 95, 113–116 (สตริงตัวอย่างที่ใช้ทดสอบตัวตรวจ)
- ไม่มีผลใดอยู่ในโค้ดหรือ config ของ S1; `infer.py`, `checks/firewall.py`, `test_firewall.py` ไม่ถูกแก้ตั้งแต่ `s0-done-1`; โมดูลของ S1 ทั้งหมด (`sim/`, `splits.py`, `eval.py`, `baselines.py`, `checks/s1.py`, `configs/variants/`, test ใหม่) ไม่ import `vnoise.infer` และไม่อ้าง `RAW_ZINDI`, `raw/zindi` หรือ `sample_submission` (grep exit 1)

### check ทั้งระบบ
- `./run pytest -q` → `307 passed in 19.27s`
- `./run python -m vnoise.checks all` → `[PASS] s0`, `[PASS] s1` (รวม deps และ firewall)

## Blocking issues

ไม่มี

## Unverified

- manifest ของ `data/raw/` แบบละเอียด (`VNOISE_CHECK_DEEP=1`) ไม่ได้รัน เพราะไม่อยู่ในเกณฑ์ของ S1 และ `checks all` ยืนยัน manifest ของ `sa_bg` (11/11) และ `vtuad_bank` (526/526) แล้ว
- ความถูกต้องของการคัดลอก `minute_band_power` จาก notebook ทีละตัวอักษร ไม่ได้เทียบเองกับ notebook (เป็นงานของ S0 และ `tests/test_reference.py` ซึ่งอยู่ในชุด 307 ที่ผ่าน)
- ชุด validation ทั้ง 2,000 หน้าต่างต่อชุดไม่ได้สร้างซ้ำจาก seed ทั้งหมด: `checks s1` สร้างซ้ำ 32 หน้าต่างแรกของทั้ง 12 ชุดและ manifest ตรง 13/13; reviewer ตรวจความสอดคล้องภายในของทั้ง 24,000 หน้าต่างแทน (ข้อ C2, C3)
- ความสมจริงของ simulator เทียบกับหน้าต่างที่ใช้ให้คะแนนจริงตรวจไม่ได้โดยหลักการ เพราะการตั้งค่าของผู้จัดเป็นความลับ (F-14) และห้ามใช้ Test.csv (F-24)

## ข้อสังเกตที่ไม่กัน stage (ส่งต่อให้ S2 พิจารณา)

- baseline เชิงฟิสิกส์แย่กว่าค่าคงที่ในชุด `period` เกือบทุก variant และ q ที่เลือกอยู่ที่ขอบ grid (0.5); เกณฑ์ C8 ไม่มีขั้นต่ำ จึงไม่กระทบคำตัดสิน
- `research/BRIEF.md` ถูก commit ใน S1 (commit `2e3ec92`) ซึ่งเป็นการเก็บไฟล์ของผู้ใช้เข้า git ตามเดิม ไม่ใช่การแก้เนื้อหา
