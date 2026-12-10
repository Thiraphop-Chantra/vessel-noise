# Gate report: S2.3 — Modelling round 3, รอบแรกหลัง PC1 (H2)      2026-12-10
**Self-check result:** PASS     **Decision needed:** อัปโหลด `c05-gbdt-v7relchan` แล้ว `c06-gbdt-v8mixrel` ด้วยโควตาของวันที่ 10 ธ.ค. UTC หรือไม่
(การตัดสินใจของผู้ใช้คือคำตัดสินของ gate ผู้ใช้เป็นคนบันทึกใน ledger)

## ข้อค้นพบหลักของรอบ (อ่านก่อน)

1. **ตาราง leave-one-variant-out ไม่ให้หด (λ* = 1.0) ทั้งสองตระกูล**
   - gbdt-hgb ได้ค่าเฉลี่ยบน 12 ชุดที่ถูกกันออก 0.8778 [CI 0.8734, 0.8825] เทียบค่าคงที่ μ 0.6583
   - nn-tfmixer-rel (งบย่อ 1,000 step) ได้ 0.8631 [0.8577, 0.8682] เทียบ 0.6584
   - โมเดลที่เทรนโดยไม่เห็น variant หนึ่งยังชนะค่าคงที่ของตัวเองบน variant นั้นห่างมาก เป้าขั้นแรกของ D-103 จึงผ่านบน validation ของเรา
   - การหดเข้าหา μ ทำให้แย่ลงทุกขั้น share ที่ส่งออกของ c05 และ c06 จึงเท่ากับคำทำนายของต้นไม้
   - ข้อจำกัด: ตารางวัดได้เฉพาะความไม่ตรงที่ variant ที่ตรึงไว้บรรยายได้ คะแนน public ที่ต่ำของ c01 ถึง c04 บอกว่าชุดที่ใช้ให้คะแนนต่างจากทุก variant มากกว่านั้น
2. **ตระกูลและคู่เป็นไปตามกฎที่ประกาศไว้ก่อนเทรน (D-030)**
   - gbdt-hgb ได้ค่าเฉลี่ยในตารางสูงกว่า จึงเทรนทั้งสองตัว
   - เพราะ λ* = 1.0 ต้นไม้บน v6-mix จะได้ไฟล์เดียวกับ c04 ทุกค่า ตามกฎที่คุณเลือก คู่จึงเป็น v7-relchan กับ v8-mix-relchan
   - candidate สามตัวของตระกูลและสูตรเดียวกันจึงต่างกันเฉพาะสัดส่วนของ H-R ในข้อมูลเทรน: c04 ไม่มีเลย, c06 หนึ่งในสี่ของหน้าต่าง, c05 ทุกหน้าต่าง
3. **อันดับตาม validation กลับกันกับอันดับ public (กรณีเฉพาะของ prompt)**
   - validation ของ twin (เฉลี่ย 12 ชุดของชุด A) เรียง c01 > c03 > c04 > c02
   - public เรียง c04 > c03 > c02 > c01 จึงกลับกันครบใน c01, c03, c04
   - เทียบราย variant ว่าการเรียงของ twin ตรงกับ public กี่คู่จาก 6 คู่ (ตารางข้างล่าง)
     - v7-relchan 4/6 และ v8-mix-relchan 3/6
     - variant ของชุด A ทุกตัวไม่เกิน 2/6 และ v1-base กับ v5-data กลับกันครบ
   - **variant ที่เสนอให้เน้น: v7-relchan** (ประกาศไว้แล้วใน D-027 และรอบนี้ c05 ใช้มันอยู่แล้ว) ไม่มีการสร้าง variant ใหม่
   - หลักฐานยังอ่อน: มีเพียง 4 candidate และ c01 กับ c02 ต่างกันบน public เพียง 0.003
   - ไม่มี variant ใดจำลองความล้มเหลวของ score ได้: twin ทั้งสี่ได้ AUC ไม่ต่ำกว่า 0.881 บนทุกชุดที่ตรึงทั้ง 16 ชุด แต่ public ได้ 0.501–0.543

| ลำดับตาม validation (เฉลี่ย period และ station ของ twin) | การเรียง | คู่ที่ตรงกับ public จาก 6 |
|---|---|---|
| เฉลี่ย 12 ชุดของชุด A | c01 > c03 > c04 > c02 | 2 |
| v1-base | c01 > c02 > c03 > c04 | 0 |
| v2-trajectory | c01 > c03 > c04 > c02 | 2 |
| v3-channel | c01 > c03 > c04 > c02 | 2 |
| v4-prior | c02 > c01 > c03 > c04 | 1 |
| v5-data | c01 > c02 > c03 > c04 | 0 |
| v6-mix | c01 > c03 > c04 > c02 | 2 |
| v7-relchan | c03 > c04 > c01 > c02 | 4 |
| v8-mix-relchan | c03 > c01 > c04 > c02 | 3 |
| public (บรรทัด H2) | c04 0.6866 > c03 0.6649 > c02 0.6534 > c01 0.6500 | — |

ที่มา: validation จาก `scratch/s2r3/eval/ref-*/scores16.csv` (`reports/s2_r3.md` หัวข้อ "Per variant") การเทียบกับ public ทำด้วยมือในรายงานนี้ ไม่มีโค้ดหรือ config ใดอ่านบรรทัดอัปโหลด

## ข้อเสนอการอัปโหลด (H2): 2 ตัว เท่ากับเพดานของรอบ

| ลำดับ | cid | ไฟล์ที่อัปโหลด | comment บน Zindi | เหตุผล |
|---|---|---|---|---|
| 1 | `c05-gbdt-v7relchan` | `candidates/c05-gbdt-v7relchan/submission.csv` (SHA-256 3eed8ae0…d8fb) | `c05-gbdt-v7relchan` | ตัวแรกตามกฎคู่ของ D-030: ฝั่งที่มี H-R ทุกหน้าต่าง เทียบตรงกับ c04 (สูตรและ seed เดียวกัน ต่างเฉพาะ variant ที่ใช้เทรน); variant นี้คือตัวที่เสนอให้เน้นในข้อค้นพบข้อ 3 |
| 2 | `c06-gbdt-v8mixrel` | `candidates/c06-gbdt-v8mixrel/submission.csv` (SHA-256 5235dbcc…eac2) | `c06-gbdt-v8mixrel` | ตัวที่สองตามกฎคู่: H-R หนึ่งในสี่ของหน้าต่างพร้อมทุกตัวเลือกของ v6-mix เป็นจุดกลางระหว่าง c04 กับ c05 |

- ถ้าวันนี้อัปโหลดได้ครั้งเดียว ให้อัป c05 ก่อน เพราะเป็นการทดสอบ H-R โดยตรงเทียบกับ c04
- ทั้งสองไฟล์ผ่าน validator, สร้างซ้ำจาก weights ได้ต่าง 0 และเป็นไปตาม C6 (ก) (ข)

**สิ่งที่การอัปโหลดแต่ละครั้งจะบอกเรา** (เทียบกับ c04-gbdt-v6mix ที่ได้ 0.6866, AUC 0.501)
- **c05 สูงกว่า c04 เกินราว 0.01 หรือ AUC ขยับสูงกว่า 0.5 ชัดเจน:** relative channel ที่อิงพื้นหลัง (H-R) พาโมเดลเข้าใกล้ชุดที่ใช้ให้คะแนน
  - รอบถัดไปขยายผลนิยามของตัวที่ดีที่สุด (seed เพิ่มหรือ ensemble ภายในนิยาม D-031 หรือ D-032 ตาม D-002)
- **c06 อยู่ระหว่าง c04 กับ c05:** ผลของ H-R เพิ่มตามสัดส่วนในข้อมูลเทรน
  - ถ้า c06 ดีที่สุดในสามตัว: การครอบหลายสมมติฐานพร้อมกันดีกว่า H-R ล้วน
- **ทั้งสองตัวราว 0.65–0.69 และ AUC ราว 0.5 เท่า c04:** H-R ไม่อธิบายช่องว่าง
  - ชุด variant ตรึงถาวรแล้ว (D-101 ข้อ 6) จึงต้องรายงานว่าไม่มี variant ใดตรงกับชุดที่ใช้ให้คะแนน
  - โควตาที่เหลือควรกันไว้ตาม D-104 (c00-constant เป็นพื้นขั้นต่ำ) และโมเดลที่น่าเชื่อถือที่สุด
- ส่วนต่างไม่เกินราว 0.005 ถึง 0.01 อาจเป็นเพียงความแปรปรวนของส่วน public ราว 450 หน้าต่าง

**โควตา**
- ณ 2026-12-10 10:36 UTC เหลือ 8 ครั้ง: วันที่ 10, 11, 12 ธ.ค. UTC วันละ 2 และวันที่ 13 ธ.ค. อีก 2 จนถึง 11:30 UTC (F-15, F-16)
- วันที่ 10 ธ.ค. UTC ยังไม่ใช้ (ช่วง 07:00 น. วันที่ 10 ถึง 07:00 น. วันที่ 11 ตามเวลาไทย) ถ้าอัปโหลดสองไฟล์นี้วันนี้จะเหลือ 6
- ledger บันทึกว่าหน้า submit แสดงเวลาปิดต่างจาก F-16 รายงานนี้ยังถือเวลาของ F-16 ซึ่งเร็วกว่า
- D-104: `c00-constant` ยังไม่อัปโหลด ต้องใช้โควตาหนึ่งครั้งในวันที่ไม่มี candidate ใหม่ หรือหนึ่งครั้งของวันที่ 13 ธ.ค.

**สถานะ H1:** โพสต์ประกาศ external data แล้ว 2026-12-08 ตามบรรทัด H1 ใน ledger (https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge/discussions/37234)

**สถานะ U2:**
- คำถามโพสต์แล้ว 2026-12-09 (กระทู้ 37302) และ ledger ยังไม่มีบรรทัดคำตอบ
- ถ้าผู้จัดตอบว่าไม่อนุญาต c05 และ c06 ซึ่งพึ่งชุด B จะเลือกเป็น final ไม่ได้ (D-101 ข้อ 8) แต่ยังอัปโหลดเพื่อเทียบคะแนนได้

## ตาราง validation (1 − RMSE ของ share ที่ส่งออกของ twin ที่เทรนบน split train, λ = 1.0, CI 95% จาก two-way cluster bootstrap)

| ชุด | c05 twin (gbdt-hgb, v7-relchan) [CI 95%] | c06 twin (gbdt-hgb, v8-mix-relchan) [CI 95%] | c04 twin (อ้างอิง, v6-mix) | constant | physics |
|---|---|---|---|---|---|
| v1-base/period | 0.9039 [0.8926, 0.9150] | 0.9056 [0.8937, 0.9159] | 0.9108 | 0.6688 | 0.6136 |
| v1-base/station | 0.8882 [0.8736, 0.9008] | 0.8885 [0.8724, 0.9018] | 0.8971 | 0.6676 | 0.7098 |
| v2-trajectory/period | 0.8534 [0.8399, 0.8666] | 0.8995 [0.8882, 0.9105] | 0.9012 | 0.6733 | 0.5658 |
| v2-trajectory/station | 0.8043 [0.7901, 0.8183] | 0.8821 [0.8708, 0.8916] | 0.8899 | 0.6710 | 0.6464 |
| v3-channel/period | 0.8876 [0.8721, 0.9013] | 0.9001 [0.8855, 0.9127] | 0.9013 | 0.6742 | 0.6108 |
| v3-channel/station | 0.8760 [0.8591, 0.8911] | 0.8894 [0.8746, 0.9020] | 0.8954 | 0.6621 | 0.7187 |
| v4-prior/period | 0.9102 [0.8982, 0.9215] | 0.9196 [0.9065, 0.9308] | 0.9217 | 0.6274 | 0.5206 |
| v4-prior/station | 0.8780 [0.8613, 0.8917] | 0.8790 [0.8648, 0.8928] | 0.8977 | 0.6247 | 0.6475 |
| v5-data/period | 0.8802 [0.8652, 0.8933] | 0.9008 [0.8860, 0.9141] | 0.9070 | 0.6715 | 0.6808 |
| v5-data/station | 0.8641 [0.8519, 0.8751] | 0.8781 [0.8651, 0.8909] | 0.8899 | 0.6732 | 0.7043 |
| v6-mix/period | 0.8436 [0.8278, 0.8591] | 0.8959 [0.8836, 0.9063] | 0.9009 | 0.6326 | 0.5906 |
| v6-mix/station | 0.8070 [0.7868, 0.8250] | 0.8730 [0.8563, 0.8858] | 0.8860 | 0.6277 | 0.6454 |
| v7-relchan/period | **0.8955** [0.8810, 0.9086] | 0.8779 [0.8630, 0.8916] | 0.8438 | 0.6716 | 0.6209 |
| v7-relchan/station | **0.8842** [0.8682, 0.8956] | 0.8724 [0.8586, 0.8853] | 0.8443 | 0.6718 | 0.7149 |
| v8-mix-relchan/period | 0.8352 [0.8191, 0.8518] | **0.8865** [0.8724, 0.8996] | 0.8646 | 0.6271 | 0.6109 |
| v8-mix-relchan/station | 0.8045 [0.7874, 0.8215] | **0.8702** [0.8567, 0.8828] | 0.8620 | 0.6302 | 0.6494 |
| **เฉลี่ยชุด A (12 ชุด)** | **0.8664** | **0.8926** | **0.8999** | 0.6562 | 0.6379 |
| **เฉลี่ยชุด B (4 ชุด)** | **0.8548** | **0.8767** | **0.8537** | 0.6502 | 0.6490 |

ตัวหนาในแถวของชุด B คือชุดของ variant ที่ candidate ประกาศใช้ (เกณฑ์ C6 (ก))

C6 ต่อ candidate (ค่าเฉลี่ยของชุด period และ station ของ variant ที่ประกาศ):

| candidate | (ก) twin เทียบ constant / physics | (ข) ตาราง gbdt-hgb | (ค) |
|---|---|---|---|
| `c05-gbdt-v7relchan` | 0.8898 เทียบ 0.6717 / 0.6679 → ผ่าน | λ* = 1.0 > 0; 0.8778 − 0.6583 = 0.2195 > ครึ่ง CI 0.0045 → ผ่าน | ไม่ใช้ (รอบแรกหลัง PC1) |
| `c06-gbdt-v8mixrel` | 0.8783 เทียบ 0.6287 / 0.6302 → ผ่าน | ผ่าน (ตารางเดียวกัน) | ไม่ใช้ (รอบแรกหลัง PC1) |

## Evidence — หลักฐาน

คำสั่งและผลลัพธ์เต็มอยู่ใน `scratch/s2r3/verify.txt` และ handoff `chain/handoffs/02-model-r3.md`

- **C1:** `./run python -m vnoise.submit validate candidates/<cid>/submission.csv` ✅
  - `PASS candidates/c05-gbdt-v7relchan/submission.csv rows=1500 sha256=3eed8ae0…d8fb`
  - `PASS candidates/c06-gbdt-v8mixrel/submission.csv rows=1500 sha256=5235dbcc…eac2`
- **C2:** ✅
  - `./run python -m vnoise.checks.repro <cid>` → ทั้งสองตัว `largest difference 0 (tolerance 1e-06)`
  - `./run python -m vnoise.checks repro` → c01 ถึง c06 ต่าง 0 ทุกตัว
  - รูปคำสั่งต่อ cid ต่างจาก prompt ตาม D-020 ข้อ 10
- **C3:** `./run pytest tests/test_firewall.py -q` → `11 passed` ✅
- **C4:** `./run python -m vnoise.checks candidates` → `PASS c05-gbdt-v7relchan: variants ['v7-relchan'], decision D-031, family gbdt-hgb` และ `PASS c06-gbdt-v8mixrel: variants ['v8-mix-relchan'], decision D-032, family gbdt-hgb` ✅
  - ลำดับ commit: D-031 และ D-032 (a1b0b30) มาก่อน card (2f239bb) และอยู่ใน `train_commit` a1b0b30
  - check รู้จัก variant ชุด B แล้ว
- **C5:** check เดียวกัน ✅
  - `calibration_split` ชี้ `data/processed/val` และ `val-b`
  - ช่อง `calibration` ตรงกับตาราง `scratch/s2r3/lovo-gbdt-hgb.csv`: λ* คำนวณใหม่ = 1.0, SHA-256 ตรง, commit e25f921 อยู่ใน `train_commit`, และตรงกับ `run.json`
  - `ledger reads in code (src/), configuration (configs/) and cards: none`
- **C6:** `reports/s2_r3.md` ✅
  - (ก) `C6 (a) for c05-gbdt-v7relchan: PASS`, `C6 (a) for c06-gbdt-v8mixrel: PASS`
  - (ข) `Criterion C6 (b): … 0.2195 against half the interval width 0.0045: PASS`
  - (ค) ไม่ใช้ในรอบนี้
- **C7:** `./run python -m vnoise.checks deps` → exit 0 และ `denied packages (AutoML, paid-service or API clients): none`; ไม่มีแพ็กเกจใหม่ ✅
- **C8:** เสนอ 2 ตัว ไม่เกินเพดาน 2 ของรอบที่รันวันที่ 10 ธ.ค. ตามเวลาไทย; สถานะ H1 อยู่ด้านบน ✅
- **ทั้งระบบ:** `./run pytest -q` → `504 passed`; `./run python -m vnoise.checks all` → candidates, deps, firewall, repro, s0, s1, s1b PASS; ruff check และ format ผ่าน; `git diff --stat main --` ไฟล์ที่ต้องคงไว้ → ว่าง
- **หลัง merge เข้า `main` (176b34b):** `./run pytest -q` → `504 passed`; `./run python -m vnoise.checks all` → candidates, deps, firewall, repro, s0, s1, s1b PASS; ไฟล์ที่ต้องคงไว้เทียบกับ 985cc31 → ว่าง (`scratch/s2r3/verify_main.txt`) ✅
- **ผู้ตรวจอิสระ** (subagent Opus 5.5 อ่านอย่างเดียว หนึ่งตัว): ผ่านทั้ง 10 ข้อ ✅
  - คำนวณ λ* และแถวของตารางใหม่ด้วยสคริปต์ของตัวเองได้ตรง และลำดับ commit ถูก
  - เทรนสูตรของตัวสุดท้ายซ้ำได้ weights ตรงทุกไบต์
  - ข้อสังเกต 6 ข้อไม่กันงาน รายงานเต็มที่ `scratch/s2r3/independent_check.md`
  - ข้อที่มีผลต่อรอบถัดไป: การสแกนคำอ้างอิงต้องห้ามจับเฉพาะภาษาอังกฤษ

## What changed — สิ่งที่เปลี่ยน
- `src/vnoise/train.py`
  - เทรนบน variant ชุด B และบนหลาย variant ในสัดส่วนเท่ากัน
  - บันทึก `train_mean_share`
  - `fit --lovo-table` บันทึกการหด และ card มีช่อง `calibration`
- `src/vnoise/predict.py` — หด share ที่ส่งออกเมื่อ `run.json` มี calibration (score ไม่หด; โมเดลเดิมเหมือนเดิม)
- `src/vnoise/train_lovo.py` (ใหม่)
  - ตาราง leave-one-variant-out, λ*, เกณฑ์ (ก) (ข)
  - กฎตระกูลและคู่
  - การประเมิน 16 ชุด และรายงานรอบ
- `src/vnoise/checks/candidates.py` — รู้จักชุด B, ตรวจการหดของ candidate ตั้งแต่ c05 และการอ้างอิงในรายการ DECISIONS
- `candidates/c05-gbdt-v7relchan/`, `candidates/c06-gbdt-v8mixrel/`, `reports/s2_r3.md`, test ใหม่ 4 ไฟล์ (37 ข้อ)
- รายการ D-030 ถึง D-032
- ตารางสองตารางและแผนของรอบใน `scratch/s2r3/` (commit ด้วย `git add -f`)
- การ commit บรรทัดของ reviewer ของ S1b

## Findings that affect later stages — ข้อค้นพบที่กระทบ stage ถัดไป
- **การหดของ D-103 ใช้ไม่ได้ผลกับ variant ที่ตรึงไว้**
  - λ* = 1.0 ทั้งสองตระกูล และชุด variant ตรึงถาวร ตารางนี้จึงจะให้ λ* เดิมในรอบถัดไปสำหรับสูตรเดิม
  - สิ่งที่ป้องกันกรณีที่ simulator ไม่ตรงได้จริงคือพื้นขั้นต่ำของ D-104 (`c00-constant`)
- **เกณฑ์ C6 (ค) ของรอบถัดไป:** twin ของ c06 บน v8-mix-relchan: period 0.8865 (ครึ่ง CI 0.0136 → เกณฑ์ 0.8729) และ station 0.8702 (ครึ่ง CI 0.0130 → เกณฑ์ 0.8572)
- **variant ที่เสนอให้เน้นคือ v7-relchan** (ข้อค้นพบข้อ 3) ถ้าคะแนนของ c05 ไม่ดีกว่า c04 ให้รายงานว่าไม่มี variant ที่ประกาศไว้ตัวใดตรง
- **W1:** ตาราง leave-one-variant-out และตาราง public เทียบ validation ใน handoff ใช้เป็น control และข้อจำกัดของ write-up ได้ (F-35, F-38, F-39)
- **ตัวสแกนคำอ้างอิงต้องห้ามของ `checks candidates` จับเฉพาะวลีภาษาอังกฤษ:** รอบถัดไปควรเพิ่มรูปแบบภาษาไทย (ข้อสังเกตของผู้ตรวจอิสระ; D-031 และ D-032 ตรวจด้วยตาแล้วไม่พบ)

## Deviations from spec — สิ่งที่ต่างจาก spec
- คำสั่ง C2 ต่อ cid คือ `./run python -m vnoise.checks.repro <cid>` แทน `./run python -m vnoise.checks repro <cid>` (runner ของ S0 ไม่รับอาร์กิวเมนต์; D-020 ข้อ 10)
- การประเมิน 16 ชุดอยู่ที่ `./run python -m vnoise.train_lovo evaluate` แทน `vnoise.train evaluate --all-sets` ตามที่เขียนไว้ในแผน พฤติกรรมเหมือนกัน
- ตาราง NN ใช้งบย่อ 1,000 จาก 5,000 step ตามที่ prompt อนุญาตและประกาศไว้ใน D-030
- ไม่มีข้อเสนอแก้ SPEC

## Blocked / waiting on — ติดอยู่ที่ใคร (เจ้าของ)
- ผู้ใช้: อัปโหลดสองไฟล์ข้างบนแล้วบันทึกบรรทัด H2 ตามรูปแบบ I6 (`H2 <วันที่ UTC> uploaded <cid> → public <คะแนน> (Zindi ID <id>)`)
- ผู้ใช้: คำตอบของผู้จัดต่อ U2 (กระทู้ 37302) ถ้ามี

## External content used — เนื้อหาภายนอกที่ใช้
- none
  - ไม่ได้อ่านหน้าเว็บหรือ BRIEF ในรอบนี้
  - คะแนน public ที่อ้างมาจากบรรทัด H2 ใน ledger

## Spot-checks for you — จุดให้คุณสุ่มตรวจ (ไม่เกิน 3 ข้อ ราว 2 นาที)
1. `./run python -m vnoise.checks candidates` ต้องพิมพ์ PASS ทั้ง c00 ถึง c06 (ราว 40 วินาที)
2. เปิด `candidates/c05-gbdt-v7relchan/card.yaml` แล้วดูว่า:
   - `decision: D-031` และ `variant_ids: [v7-relchan]`
   - `calibration.lambda: 1.0` และ `calibration.table_path: scratch/s2r3/lovo-gbdt-hgb.csv`
3. `git log --oneline -- chain/DECISIONS.md candidates/ scratch/s2r3/lovo-gbdt-hgb.csv` เพื่อดูลำดับ D-030 → ตาราง → D-031 และ D-032 → card
