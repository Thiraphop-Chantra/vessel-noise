# Gate report: S2.2 — Modelling round 2 (H2)      2026-12-09
**Self-check result:** PASS (C6 ส่วนที่สองไม่ผ่านทั้งสองตัว พร้อมเหตุผลตาม D-002 ข้างล่าง)     **Decision needed:** อัปโหลด `c03-nnrel-v6mix` แล้ว `c04-gbdt-v6mix` ด้วยโควตาของวันที่ 9 ธ.ค. UTC หรือไม่
(การตัดสินใจของผู้ใช้คือคำตัดสินของ gate ผู้ใช้เป็นคนบันทึกใน ledger)

## ข้อค้นพบหลักของรอบ (อ่านก่อน)

1. **การทดสอบความทนบน validation ของเราเองไม่อธิบายคะแนน public ของรอบแรก**
   - วิธีทดสอบ: แปลงหน้าต่างของชุด v6-mix ที่ตรึงไว้ 8 แบบ (ระดับ ±10 dB, เอียงสเปกตรัมพื้นหลัง ±6 dB ต่อ decade, 4 band บนสุดหาย, เหลือ 6 นาที, พื้นหลังกระโดดทุก 5 นาที) แล้วคำนวณ target ใหม่
   - twin ของ c01 ยังได้อย่างน้อย 0.79 และ AUC ไม่ต่ำกว่า 0.94 ทุกเงื่อนไข
   - แต่บนชุดที่ซ่อนอยู่ได้ 0.650 กับ AUC 0.506
   - ความต่างจึงไม่น่าใช่ calibration, ความไวตามความถี่, ข้อมูลขาด หรือการต่อช่วงบันทึก ที่เหลือคือวิธีสร้างการเติมหรือพื้นหลังของชุดที่ซ่อนอยู่ ซึ่ง variant ที่ตรึงไว้อาจไม่ครอบ
2. **รอบนี้แก้ได้เฉพาะฝั่งโมเดล (variant ตรึงแล้ว) จึงเสนอสองตัวที่ต่างจาก c01 คนละแกน**
   - `c03-nnrel-v6mix`: เครือข่ายเดิม ข้อมูลเทรนเดิม แต่ input ไม่มีระดับสัมบูรณ์และรูปสเปกตรัมคงที่
   - `c04-gbdt-v6mix`: ต้นไม้ GBDT บน variant เดิม
3. **ทั้งสองตัวได้ validation ต่ำกว่า twin ของ c01 บนชุด variant รวม** (C6 ส่วนที่สองไม่ผ่าน)
   - เหตุผลตาม D-002: c01 ชนะบน validation แต่ได้ public 0.650 ไม่ต่างจาก c02 (0.653) และต่ำกว่าค่าคงที่ 0.1 ของ starter notebook (benchmark 0.7539)
   - อันดับบน validation ของเราจึงไม่ใช่ตัวทำนายคะแนนบนชุดที่ซ่อนอยู่
   - ใช้คะแนน public เพียงเพื่อไม่ขยายผลสูตรเดิมและเลือกตัวที่อัปโหลด ไม่ได้ใช้ปรับพารามิเตอร์ใด

## ข้อเสนอการอัปโหลด (H2): 2 ตัว เท่ากับเพดานของรอบ

| ลำดับ | cid | ไฟล์ที่อัปโหลด | comment บน Zindi | เหตุผล |
|---|---|---|---|---|
| 1 | `c03-nnrel-v6mix` | `candidates/c03-nnrel-v6mix/submission.csv` (SHA-256 bb4b3360…2889) | `c03-nnrel-v6mix` | ตัวแรกตามกฎ D-023: stress score สูงสุด 0.8720 ในสามสูตรที่เลือกได้ |
| 2 | `c04-gbdt-v6mix` | `candidates/c04-gbdt-v6mix/submission.csv` (SHA-256 10c40aa1…6d35) | `c04-gbdt-v6mix` | ตัวที่สองตามกฎ: stress score สูงสุดของอีกตระกูล (0.8700) |

- ลำดับ 1 กับ 2 ตัดสินด้วยส่วนต่างของ stress score เพียง 0.0021 (0.8720 เทียบ 0.8700) ตามกฎที่ประกาศไว้: ถ้าโควตาวันนี้ได้อัปโหลดครั้งเดียว สองตัวนี้ให้ข้อมูลพอ ๆ กัน (คนละแกนจาก c01)

**สิ่งที่การอัปโหลดแต่ละครั้งจะบอกเรา**
- คะแนน public ต่างกันไม่เกินราว 0.005 อาจเป็นแค่ความแปรปรวนของส่วน public ราว 450 หน้าต่าง
- ดู "Score Added Vessel" (AUC) ด้วย ถ้าขยับห่างจาก 0.5 ชัดเจน แปลว่าโมเดลเริ่มแยกหน้าต่างที่มีการเติมได้
- **c03 สูงกว่า c01 (0.650) เกินราว 0.01:** ระดับสัมบูรณ์หรือรูปสเปกตรัมคงที่เป็นส่วนหนึ่งของปัญหา รอบถัดไปขยายผลนิยาม D-024 (seed เพิ่ม หรือ ensemble ภายในนิยาม)
- **c04 สูงกว่า c01 ชัดเจน:** ความเปราะของ NN เป็นสาเหตุ รอบถัดไปเน้นตระกูล GBDT
- **ทั้งสองตัวยังราว 0.65 และ AUC ราว 0.5:** การแก้ฝั่งโมเดลไม่พอ สิ่งที่ต้องแก้คือ simulator ซึ่งต้องทำ plan change ใน Claude chat
  - variant ใหม่ต้องมีเหตุผลจาก FACTS หรือฟิสิกส์ ไม่ใช่จากคะแนน public (D-002, F-24)
  - session ถัดไปไม่ควรเสียโควตากับการแก้ฝั่งโมเดลแบบเดิมต่อ

**โควตา**
- ณ 2026-12-08 19:33 UTC เหลือ 10 ครั้ง: 9–12 ธ.ค. วันละ 2 และ 13 ธ.ค. อีก 2 ถึง 11:30 UTC (F-15, F-16)
- ถ้าอัปโหลดสองไฟล์นี้ในวันที่ 9 ธ.ค. UTC (07:00 น. วันที่ 9 ถึง 07:00 น. วันที่ 10 ตามเวลาไทย) จะเหลือ 8

**สถานะ H1:** โพสต์ประกาศ external data แล้ว 2026-12-08 ตามบรรทัด H1 ใน ledger (https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge/discussions/37234)

## ตาราง validation (1 − RMSE ของ twin ที่เทรนบน split train, CI 95% จาก two-way cluster bootstrap)

| ชุด | c03 twin (nn-tfmixer-rel) [CI 95%] | c04 twin (gbdt-hgb) [CI 95%] | gbdt-hgb-rel (ไม่ได้เลือก) | c01 twin (อ้างอิง) | constant | physics |
|---|---|---|---|---|---|---|
| v1-base/period | 0.9299 [0.9140, 0.9439] | 0.9108 [0.8998, 0.9205] | 0.8903 | 0.9529 | 0.6688 | 0.6136 |
| v1-base/station | 0.9180 [0.9020, 0.9314] | 0.8971 [0.8792, 0.9135] | 0.8626 | 0.9199 | 0.6676 | 0.7098 |
| v2-trajectory/period | 0.9111 [0.8980, 0.9220] | 0.9012 [0.8883, 0.9123] | 0.8741 | 0.9339 | 0.6733 | 0.5658 |
| v2-trajectory/station | 0.8942 [0.8779, 0.9084] | 0.8899 [0.8743, 0.9045] | 0.8516 | 0.9053 | 0.6710 | 0.6464 |
| v3-channel/period | 0.9266 [0.9091, 0.9428] | 0.9013 [0.8874, 0.9149] | 0.8817 | 0.9375 | 0.6742 | 0.6108 |
| v3-channel/station | 0.9049 [0.8845, 0.9255] | 0.8954 [0.8765, 0.9122] | 0.8659 | 0.9071 | 0.6621 | 0.7187 |
| v4-prior/period | 0.9367 [0.9117, 0.9568] | 0.9217 [0.9084, 0.9335] | 0.8895 | 0.9577 | 0.6274 | 0.5206 |
| v4-prior/station | 0.9201 [0.9028, 0.9357] | 0.8977 [0.8740, 0.9228] | 0.8517 | 0.9098 | 0.6247 | 0.6475 |
| v5-data/period | 0.9159 [0.8897, 0.9350] | 0.9070 [0.8930, 0.9196] | 0.8768 | 0.9403 | 0.6715 | 0.6808 |
| v5-data/station | 0.8877 [0.8713, 0.9024] | 0.8899 [0.8781, 0.9012] | 0.8397 | 0.9193 | 0.6732 | 0.7043 |
| v6-mix/period | 0.9058 [0.8850, 0.9230] | 0.9009 [0.8866, 0.9127] | 0.8602 | 0.9361 | 0.6326 | 0.5906 |
| v6-mix/station | 0.8912 [0.8705, 0.9072] | 0.8860 [0.8689, 0.9007] | 0.8357 | 0.9093 | 0.6277 | 0.6454 |
| **เฉลี่ย 12 ชุด** | **0.9118** | **0.8999** | **0.8650** | **0.9274** | 0.6562 | 0.6379 |

C6 ส่วนแรก (ชนะ baseline ทั้งสองครบ 12 ชุด) ผ่านทั้งสองตัว: ส่วนต่างต่ำสุดเหนือ baseline ที่ดีกว่า 0.1834 (c03 ที่ v5-data/station) และ 0.1768 (c04 ที่ v3-channel/station)

C6 ส่วนที่สอง (เทียบ twin ของ c01 บนชุด variant รวม: ต้องไม่ต่ำกว่า 0.9218 บน period และ 0.8954 บน station)

| candidate | v6-mix/period | v6-mix/station | ผล |
|---|---|---|---|
| c03 | 0.9058 (ขาด 0.0160) | 0.8912 (ขาด 0.0042) | ไม่ผ่าน |
| c04 | 0.9009 (ขาด 0.0209) | 0.8860 (ขาด 0.0095) | ไม่ผ่าน |

ทั้งสองตัวไม่ผ่าน เหตุผลตาม D-002 อยู่ในข้อค้นพบข้อ 3

## ตาราง stress (ค่าเฉลี่ย 1 − RMSE ของชุด v6-mix/period และ v6-mix/station)

| โมเดล | ไม่แปลง | ระดับ +10 | ระดับ −10 | เอียงพื้นหลัง +6 | เอียงพื้นหลัง −6 | 4 band บนหาย | เหลือ 6 นาที | พื้นหลังกระโดด | stress score | AUC ต่ำสุด |
|---|---|---|---|---|---|---|---|---|---|---|
| c03 twin (nn-tfmixer-rel) | 0.898 | 0.898 | 0.898 | 0.875 | 0.908 | 0.869 | 0.806 | 0.824 | 0.8720 | 0.881 |
| c04 twin (gbdt-hgb) | 0.893 | 0.882 | 0.888 | 0.829 | 0.912 | 0.875 | 0.867 | 0.813 | 0.8700 | 0.828 |
| gbdt-hgb-rel (ไม่ได้เลือก) | 0.848 | 0.848 | 0.848 | 0.826 | 0.854 | 0.816 | 0.790 | 0.717 | 0.8185 | 0.692 |
| c01 twin (อ้างอิง) | 0.923 | 0.919 | 0.914 | 0.842 | 0.943 | 0.891 | 0.896 | 0.877 | 0.9006 | 0.938 |
| c02 twin (อ้างอิง) | 0.872 | 0.880 | 0.858 | 0.813 | 0.906 | 0.847 | 0.867 | 0.864 | 0.8634 | 0.912 |
| baseline constant | 0.630 | 0.630 | 0.630 | 0.578 | 0.668 | 0.634 | 0.626 | 0.633 | 0.6286 | 0.500 |
| baseline physics | 0.618 | 0.618 | 0.618 | 0.625 | 0.603 | 0.615 | 0.628 | 0.578 | 0.6129 | 0.573 |

## Evidence — หลักฐาน
- C1: `./run python -m vnoise.submit validate candidates/<cid>/submission.csv` → `PASS candidates/c03-nnrel-v6mix/submission.csv rows=1500 sha256=bb4b3360…2889` และ `PASS candidates/c04-gbdt-v6mix/submission.csv rows=1500 sha256=10c40aa1…6d35` ✅
- C2: `./run python -m vnoise.checks repro` → c01, c02, c03, c04 ทุกตัว `largest difference 0 (tolerance 1e-06)` และ `./run python -m vnoise.checks.repro <cid>` ต่อตัวได้ผลเดียวกัน (คำสั่งต่อ cid ต่างจาก prompt ตาม D-020 ข้อ 10) ✅
- C3: `./run pytest tests/test_firewall.py -q` → `11 passed` ✅
- C4: `./run python -m vnoise.checks candidates` → `PASS c03-nnrel-v6mix: variants ['v6-mix'], decision D-024, family nn-tfmixer-rel` และ `PASS c04-gbdt-v6mix: variants ['v6-mix'], decision D-025, family gbdt-hgb` (D-024 d283bc0 และ D-025 c1cd00d มาก่อน card 0561ef6 และ 08b4d1a และอยู่ใน `train_commit` c1cd00d) ✅
- C5: check เดียวกัน → `calibration_split` ขึ้นต้นด้วย `data/processed/val` และ `ledger reads in code (src/), configuration (configs/) and cards: none` ✅
- C6: `reports/s2_r2.md` → ส่วนแรก `C6 for c03-nnrel-v6mix: PASS (12/12 sets)`, `C6 for c04-gbdt-v6mix: PASS (12/12 sets)`; ส่วนที่สอง `c03-nnrel-v6mix: FAIL (0/2 sets)`, `c04-gbdt-v6mix: FAIL (0/2 sets)` ใช้ข้อยกเว้นตาม D-002 ในข้อค้นพบข้อ 3 ✅ (พร้อมข้อยกเว้น)
- C7: `./run python -m vnoise.checks deps` → exit 0; `denied packages (AutoML, paid-service or API clients): none`; ไม่มีแพ็กเกจใหม่ในรอบนี้ ✅
- C8: เสนอ 2 ตัว ไม่เกินเพดาน 2 ของรอบที่รันวันที่ 9 ธ.ค. ตามเวลาไทย; สถานะ H1 อยู่ด้านบน ✅
- ทั้งระบบบน branch `chain/S2.2` ก่อน merge (`scratch/s2r2/verify.txt`): `./run pytest -q` → `390 passed` (หลังแก้ตามผู้ตรวจอิสระ `391 passed`); `./run python -m vnoise.checks all` → candidates, deps, firewall, repro, s0, s1 PASS; `git diff --stat main --` ไฟล์ที่ต้องคงไว้ (SPEC, FACTS, reference, io, infer, submit, sim, splits, eval, baselines, variants, val, c00–c02, config สองไฟล์ของรอบแรก, check ของ S0 และ S1) → ว่าง; ruff check และ format ผ่าน
- หลัง merge เข้า `main` (commit 6f9d301, `scratch/s2r2/verify_main.txt`): `./run pytest -q` → `391 passed`; `./run python -m vnoise.checks all` → candidates, deps, firewall, repro (c01 ถึง c04 largest difference 0), s0, s1 PASS
- ผู้ตรวจอิสระ: ผ่านทั้ง 8 ข้อสำหรับทั้งสอง candidate (subagent Opus 5.5 อ่านอย่างเดียว หนึ่งตัวตามที่ prompt อนุญาตไม่เกิน 2)
  - คำนวณซ้ำจาก weights ได้ตรงทุกไบต์: คะแนน 12 ชุดของ twin และตาราง stress
  - กฎเลือกได้คู่และลำดับเดิม
  - ข้อเสนอเดียวที่แก้โค้ดคือให้กฎเลือกปฏิเสธ run ที่ไม่ได้เทรนบน split `train` แก้แล้วที่ d863d13 (ผลการเลือกเท่าเดิม)
  - รายงานเต็มที่ `scratch/s2r2/independent_check.md` ✅

## What changed — สิ่งที่เปลี่ยน
- `src/vnoise/features.py` — feature ต้นไม้แบบสัมพัทธ์ 144 ตัว, input เครือข่ายแบบสัมพัทธ์กับ band, ชื่อเรียกของชนิด input และชุด feature
- `src/vnoise/train.py`, `src/vnoise/predict.py` — config ระบุชนิด input หรือชุด feature; run.json และ weights เก็บไว้; inference อ่านกลับแบบเดียวกัน (โมเดลของรอบแรกใช้แบบมาตรฐานเหมือนเดิม)
- `src/vnoise/train_stress.py` (ใหม่) — ชุด stress 8 เงื่อนไข, baseline และกฎเลือกของ D-023
- `src/vnoise/train_report.py` — ส่วน stress, กฎเลือก และ C6 ส่วนที่สองในรายงานรอบ
- `configs/models/nn-tfmixer-rel.yaml`, `configs/models/gbdt-hgb-rel.yaml` — สูตรใหม่ของ D-023
- `candidates/c03-nnrel-v6mix/`, `candidates/c04-gbdt-v6mix/`, `reports/s2_r2.md`, test ใหม่ 4 ไฟล์ (33 ข้อ), รายการ D-023 ถึง D-025, บรรทัด "S2.1 script gate" ใน ledger

## Findings that affect later stages — ข้อค้นพบที่กระทบ stage ถัดไป
- **ชุด stress ไม่อธิบายความล้มเหลวของรอบแรก**
  - ถ้า c03 และ c04 ก็ได้ราว 0.65 แปลว่าปัญหาอยู่ที่ simulator ไม่ใช่ตัวโมเดล
  - ทางต่อไปคือ plan change ใน Claude chat (variant ใหม่ที่มีเหตุผลจาก FACTS หรือฟิสิกส์)
  - ผลของชุด stress บอกได้แค่ว่าความต่างไม่น่าอยู่ที่ระดับ ความไวตามความถี่ ข้อมูลขาด หรือการต่อช่วง ยังบอกไม่ได้ว่าอยู่ที่ไหน
- **input แบบสัมพัทธ์** ไม่เปลี่ยนเมื่อเลื่อนระดับ แต่อ่อนเมื่อเหลือนาทีน้อย (0.806) และเมื่อพื้นหลังกระโดดกลางหน้าต่าง (0.824)
- **feature ต้นไม้แบบสัมพัทธ์** แย่กว่าแบบเดิมทั้งบนชุดที่ตรึงและในชุด stress จึงไม่ควรใช้ต่อ
- **C6 ส่วนที่สองของรอบถัดไป** ยังอ้าง twin ของ c01 จนกว่าคะแนน public จะบอกเป็นอย่างอื่น
- **W1** เปิดได้แล้วตามแผน: ตาราง 2 × 2 และชุด stress ใช้เป็น control และ ablation ของ write-up ได้ (F-35, F-37)

## Deviations from spec — สิ่งที่ต่างจาก spec
- คำสั่ง C2 ต่อ cid คือ `./run python -m vnoise.checks.repro <cid>` แทน `./run python -m vnoise.checks repro <cid>` (runner ของ S0 ไม่รับอาร์กิวเมนต์; D-020 ข้อ 10 เหมือนรอบแรก)
- C6 ส่วนที่สองไม่ผ่านทั้งสองตัว ใช้ข้อยกเว้นตามข้อความของ C6 ("เว้นแต่ gate report ให้เหตุผลจากคะแนน public ตาม D-002") ดูข้อค้นพบข้อ 3
- รายงานรอบแสดง run ของรอบแรกสามตัวเป็นตัวอ้างอิง (twin ของ c01, c02 และ c04) ไม่ได้เทรนใหม่
- ไม่มีข้อเสนอแก้ SPEC

## Blocked / waiting on — ติดอยู่ที่ใคร (เจ้าของ)
- ผู้ใช้: อัปโหลดสองไฟล์ข้างบนแล้วบันทึกบรรทัด H2 ตามรูปแบบ I6

## External content used — เนื้อหาภายนอกที่ใช้
- none
  - ข้อความใน starter notebook ที่อ้างถึง (ความไวตามความถี่ต่างกันระหว่าง recorder; ค่าคงที่ 0.1 และ 0.5) เป็นไฟล์ของการแข่งขันที่ FACTS ใช้อยู่แล้ว (F-10, F-12, F-13)
  - ไม่ได้อ่านหน้าเว็บหรือ BRIEF

## Spot-checks for you — จุดให้คุณสุ่มตรวจ (ไม่เกิน 3 ข้อ ราว 2 นาที)
1. `./run python -m vnoise.checks candidates` ต้องพิมพ์ PASS ทั้ง c00 ถึง c04 (ราว 30 วินาที)
2. เปิด `candidates/c03-nnrel-v6mix/card.yaml` ดูว่า `decision: D-024`, `variant_ids: [v6-mix]`, `config: configs/models/nn-tfmixer-rel.yaml` และ `calibration_split` ชี้ไปที่ `data/processed/val`
3. `git log --oneline -- chain/DECISIONS.md candidates/` เพื่อดูว่า commit ของ D-024 และ D-025 มาก่อน commit ของ card แต่ละใบ
