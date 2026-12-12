---
stage: S2.5-model-r5
self_checks: PASS     # ผลของ check ที่ session นี้รันเอง (ผลลัพธ์จริงอยู่ใต้ Delivered); คำตัดสินของ gate อยู่ใน ledger และ chain/gates/ ไม่ใช่ที่นี่
checkpoint: s2.5-done-1   # tag ที่ session นี้ใส่บน commit ที่มี handoff นี้
artifacts:
  - {path: "scratch/s2r5/plan.md (commit ด้วย git add -f)", what: "แผนของรอบ: start check, โควตา, เงื่อนไขเปิดรอบของ D-105 และคำตอบของผู้ใช้", verified_by: "อ่านเทียบกับ scratch/s2r5/start_*.txt"}
  - {path: "chain/DECISIONS.md (D-042)", what: "วิธีของรอบที่ 5: ไม่เทรนใหม่ เสนอ candidate ที่ประกาศแล้ว c08 และรายงานสถานะ D-104", verified_by: "./run python -m vnoise.checks candidates → PASS (D-042 ไม่ได้เขียน cid ใน backquote จึงไม่ชนกับ D-035)"}
  - {path: "reports/s2_r5.md", what: "ตาราง leave-one-variant-out สามตาราง, validation 16 ชุดพร้อม CI ของ twin ทุกตัวที่มี, C6 (ก) (ข) (ค) ของ c08", verified_by: "./run python -m vnoise.train_lovo report --inputs scratch/s2r5/report_inputs.json --out reports/s2_r5.md → report written"}
  - {path: "scratch/s2r5/public_vs_val.py, public_vs_val.md (commit ด้วย git add -f)", what: "ตารางคะแนน public เทียบ validation และการนับคู่ที่อันดับตรงกัน (คะแนน public พิมพ์ด้วยมือจากบรรทัด H2; สคริปต์ไม่อ่าน ledger)", verified_by: "./run python scratch/s2r5/public_vs_val.py → exit 0; ruff ผ่าน"}
  - {path: "scratch/s2r5/verify.sh, verify.txt, verify_main.txt (commit ด้วย git add -f)", what: "C1 ถึง C7 ของ c08 และ check ทั้งระบบ บน branch และบน main หลัง merge", verified_by: "ทุกคำสั่ง exit 0; C6 (ค) NOT MET ตามที่คาด"}
  - {path: "chain/gates/02-model-r5-report.md", what: "gate report ของ H2", verified_by: "เสนอ candidate 1 ตัว (เพดาน 4), สถานะ H1 และ D-104"}
decisions: [D-042]
assumptions:
  - "คะแนน validation ทุกตัวมาจาก simulator ของ S1 และ S1b ซึ่งคะแนน public ของ 7 โมเดลแสดงแล้วว่าต่างจากชุดที่ใช้ให้คะแนนมาก"
  - "ส่วนต่างของคะแนน public ไม่เกินราว 0.005 ถึง 0.01 อาจเป็นเพียงความแปรปรวนของส่วน public ราว 450 หน้าต่าง (ไม่ได้วัด)"
open_issues:
  - {issue: "ไม่มีโมเดลใดได้ public สูงกว่า 0.753867825 และ c00-constant ได้ 0.788895253 สูงกว่าตัวเลขที่ D-104 ใช้เป็นเกณฑ์ (D-038): กฎของ D-104 ยังให้ final = c00-constant กับโมเดลที่ดีที่สุด แต่การทบทวนกฎเป็นของผู้ใช้กับ planner", severity: medium, owner_stage: "ผู้ใช้, planner, S5"}
  - {issue: "c08 ยังไม่มีบรรทัดอัปโหลด: gate report เสนอให้อัปด้วยโควตาของวันที่ 12 ธ.ค. UTC (ก่อน 07:00 น. ของวันที่ 13 ตามเวลาไทย)", severity: medium, owner_stage: "ผู้ใช้ที่ H2"}
  - {issue: "รอบนี้เปิดโดยไม่ถึงเงื่อนไขของ D-105 ข้อ 1 (c07 ต่ำกว่า c04 และ c08 ยังไม่อัป); ผู้ใช้เปิดรอบเองและเลือกขอบเขตในแชต", severity: low, owner_stage: "ผู้ใช้"}
  - {issue: "U2 (กระทู้ 37302) ยังไม่มีบรรทัดคำตอบใน ledger และบรรทัด H3 ของ W2 ยังไม่ได้เขียน", severity: medium, owner_stage: "ผู้ใช้"}
plan_changes: []
external_content: none
---
# Handoff S2.5-model-r5 → S5 (และ H2)

**ผลสำคัญ**
- รอบนี้ไม่เทรนและไม่ประเมินโมเดลใหม่ ตามที่ผู้ใช้เลือกในแชตก่อนเริ่มงาน ("c08 อย่างเดียว (แนะนำ)") และตามก้าวแรกที่แนะนำของ handoff รอบที่ 4 ซึ่ง D-105 ข้อ 1 อ้าง
- candidate ที่เสนอมีตัวเดียว: `c08-ens-gbdt-v6mix-s5` (D-035) ซึ่งประกาศและสร้างไว้แล้วในรอบที่ 4 แต่ยังไม่อัป เป็นการขยายผลสูตรของ c04 ซึ่งได้ public สูงสุดในบรรดาโมเดล (0.6866)
  - ผ่าน C1 ถึง C5, C7, C8 และ C6 (ก), (ข)
  - C6 (ค) ไม่ถึงเกณฑ์เมื่อเทียบ twin ของ c07 บน v8-mix-relchan (period 0.8657 เทียบ 0.8726, station 0.8637 เทียบ 0.8721) gate report ให้เหตุผลตาม D-002
- สถานะ D-104: โมเดลที่ได้ public สูงกว่า 0.753867825 มี 0 จาก 7 ตัว; `c00-constant` อัปแล้ว (0.788895253) จึงไม่ต้องกันโควตาของวันที่ 13 ธ.ค. ไว้ให้มัน; final ตาม D-104 คือ `c00-constant` กับโมเดลที่ดีที่สุด (ตอนนี้ c04)
- โควตาเหลือ 4 ครั้ง (2 ของวันที่ 12 ธ.ค. UTC, 2 ของวันที่ 13 จนถึง 11:30 UTC) ข้อเสนอใช้ 1 ครั้ง

คำนำหน้าคำสั่ง: รันจาก root ของ repo ด้วย `./run <คำสั่ง>` (= `uv run --locked`)

## Delivered — สิ่งที่ส่งมอบ

### ก่อน start check และ start check (รอบที่ 5)

| ข้อ | คำสั่งหรือสิ่งที่อ่าน | ผล |
|---|---|---|
| ก่อนเริ่ม | commit `chain/LEDGER.md` และ `chain/gates/01b-sim-b-review-1.md` ของ reviewer ของ S1b | ทำไปแล้วในรอบที่ 3 (985cc31) และ working tree บน `main` สะอาด จึงไม่มีอะไรให้ commit |
| 1 | บรรทัด "S1b review: PASS" | มี: "S1b review: PASS 2026-12-10 (reviewer; chain/gates/01b-sim-b-review-1.md)" |
| 2 | `./run python -m vnoise.checks candidates`; `./run pytest -q` | c00 ถึง c08 PASS, exit 0 (`scratch/s2r5/start_candidates.txt`); `655 passed`, exit 0 (`scratch/s2r5/start_pytest.txt`); บรรทัด "S2.4 script gate: PASS 2026-12-11" มีอยู่แล้ว (เขียนโดย start check ของ W1) จึงไม่เพิ่มบรรทัดซ้ำ |
| 3 | บรรทัด H2 | c01 0.650029874, c02 0.653424844, c03 0.664866347, c04 0.686611885, c05 0.670460021, c06 0.672549878, `c00-constant` 0.788895253, c07 0.679822677; c08 ไม่มีบรรทัด จึงถือว่ายังไม่อัป |
| 4 | โควตา ณ 2026-12-12 06:10 UTC | ใช้ไป 8 จาก 200 เหลือ 4 = 2 (12 ธ.ค. UTC ถึง 07:00 น. ของวันที่ 13 ตามเวลาไทย) + 2 (13 ธ.ค. UTC ถึง 11:30 UTC = 18:30 น.) เขียนไว้ใน `scratch/s2r5/plan.md` (commit 603d134) |

### เงื่อนไขเปิดรอบและคำตอบของผู้ใช้
- D-105 ข้อ 1 และ RUN.md ให้เปิด S2.5 เฉพาะเมื่อ c07 หรือ c08 ได้ public สูงกว่า c04 ราว 0.01 ขึ้นไป ซึ่งไม่เกิดขึ้น (c07 ได้ 0.6798 ต่ำกว่า c04; c08 ยังไม่อัป) ผู้ใช้เปิดรอบเองด้วย prompt ของ S2
- session ถามผู้ใช้ในแชตก่อนเริ่มงานว่ารอบนี้ควรมี candidate ใหม่แค่ไหน สามทางเลือก: c08 อย่างเดียว (แนะนำ), c08 กับต้นไม้ใหม่ 1 ถึง 3 ตัว, c08 กับเครือข่ายงบเต็ม → ผู้ใช้เลือก **"c08 อย่างเดียว (แนะนำ)"** บันทึกเป็น D-042 (commit 603d134 ก่อนสร้างรายงาน)

### รายงานของรอบ (`reports/s2_r5.md`)
- สร้างจากโฟลเดอร์ประเมินที่รอบที่ 1 ถึง 4 เก็บไว้ ไม่มีการประเมินใหม่: ตาราง leave-one-variant-out สามตาราง, twin ของ c08 เป็น twin ของรอบ, twin อื่นอีก 11 ตัวเป็นตัวอ้างอิง, smoke ของตัว `all` ของ c08
- λ ที่เลือกของ c08 มาจากตาราง gbdt-hgb (`scratch/s2r3/lovo-gbdt-hgb.csv`, SHA-256 6475577c…7614, ตารางงบย่อ 1 seed จาก 5 ตาม D-033)

| ตาราง | λ* | ค่าเฉลี่ย 12 ชุดที่ถูกกันออก ที่ λ* [CI 95%] | ที่ λ = 0 (ค่าคงที่ μ) | C6 (ข) |
|---|---|---|---|---|
| gbdt-hgb (ของ c08) | 1.0 | 0.8778 [0.8734, 0.8825] | 0.6583 | PASS (ห่าง 0.2195 > ครึ่ง CI 0.0045) |
| ensemble nn-tfmixer-rel + gbdt-hgb (ของ c07, แสดงเทียบ) | 1.0 | 0.8806 [0.8760, 0.8852] | 0.6584 | PASS |
| nn-tfmixer-rel งบย่อ (แสดงเทียบ) | 1.0 | 0.8631 [0.8577, 0.8682] | 0.6584 | PASS |

C6 ของ c08 (λ = 1.0 ค่าที่หดแล้วจึงเท่ากับค่าที่ไม่หด):

| เกณฑ์ | ค่า | เทียบ | ผล |
|---|---|---|---|
| (ก) twin บน v6-mix เฉลี่ย period และ station | 0.8948 (0.9027, 0.8868) | constant 0.6301, physics 0.6180 | PASS |
| (ข) ตาราง gbdt-hgb | λ* = 1.0; 0.8778 − 0.6583 = 0.2195 | ครึ่ง CI 0.0045 | PASS |
| (ค) twin บน v8-mix-relchan เทียบ twin ของ c07 | period 0.8657, station 0.8637 | เกณฑ์ 0.8726 (0.8900 − 0.0173), 0.8721 (0.8867 − 0.0145) | NOT MET → เหตุผลตาม D-002 ใน gate report |

### เกณฑ์ C1 ถึง C8: คำสั่งที่รันและผลลัพธ์จริง (`scratch/s2r5/verify.txt` บน branch `chain/S2.5` ที่ 603d134; `scratch/s2r5/verify_main.txt` บน `main` ที่ b1f09f2 หลัง merge ผลเหมือนกันทุกบรรทัดยกเว้นเวลา)

```
C1  $ ./run python -m vnoise.submit validate candidates/c08-ens-gbdt-v6mix-s5/submission.csv
    PASS candidates/c08-ens-gbdt-v6mix-s5/submission.csv rows=1500 sha256=eaf601b15cf16abacc30de73336270820db714591cb1e0d762399ef4bdfba2aa
    exit 0
C2  $ ./run python -m vnoise.checks.repro c08-ens-gbdt-v6mix-s5
    PASS c08-ens-gbdt-v6mix-s5: 1500 rows, largest difference 0 (tolerance 1e-06)
    [PASS] repro; exit 0
C3  $ ./run pytest tests/test_firewall.py -q → 11 passed
C4  $ ./run python -m vnoise.checks candidates
    PASS c08-ens-gbdt-v6mix-s5: variants ['v6-mix'], decision D-035, family ensemble(5 x gbdt-hgb)
    (c00–c07 PASS; cards checked: 9; [PASS] candidates; exit 0)
    ลำดับ commit: D-035 ที่ f8ee032 (2026-12-11 15:25 +07) ก่อน card ที่ 6f80f9a (15:36 +07); variant_ids = ['v6-mix'] อยู่ใน configs/variants
C5  (check เดียวกัน) ledger reads in code (src/), configuration (configs/) and cards: none
    calibration_split: 'data/processed/val and data/processed/val-b (frozen validation sets of vnoise.eval) …'
    calibration: lambda 1.0, prior_mean 0.3499868157656109, table_path scratch/s2r3/lovo-gbdt-hgb.csv, table_sha256 6475577c…7614
C6  reports/s2_r5.md
    40:  Criterion C6 (b): mean at lambda* 0.8778 − mean at lambda = 0 0.6583 = 0.2195 against half the interval width 0.0045: PASS
    204: | v6-mix | 0.8948 | 0.6301 | 0.6180 | yes |      206: C6 (a) for `c08-ens-gbdt-v6mix-s5`: PASS
    233: | … | v8-mix-relchan/period | 0.8657 | 0.8900 | 0.0173 | 0.8726 | no |
    234: | … | v8-mix-relchan/station | 0.8637 | 0.8867 | 0.0145 | 0.8721 | no |
    236: C6 (c) for `c08-ens-gbdt-v6mix-s5`: NOT MET   → ข้อยกเว้นตาม D-002 ใน gate report
C7  $ ./run python -m vnoise.checks deps → denied packages (AutoML, paid-service or API clients): none; [PASS] deps; exit 0
C8  gate report เสนอ candidate 1 ตัว (เพดาน 4 ของรอบที่รันวันที่ 12 ธ.ค. ตามเวลาไทย) และระบุสถานะ H1 (โพสต์แล้ว 2026-12-08)
ทั้งระบบ $ ./run pytest -q → 655 passed; exit 0
       $ ./run python -m vnoise.checks all → [PASS] candidates, deps, firewall, repro, s0, s1, s1b; exit 0
       $ ./run ruff check src tests → All checks passed!; ./run ruff format --check src tests → 104 files already formatted
ไฟล์ที่ต้องคงไว้ $ git diff --stat 752ce29 -- SPEC.md chain/FACTS.md configs src tests data/processed/val data/processed/val-b candidates → (ว่าง)
submission ของ c08 ไม่เปลี่ยนตั้งแต่รอบที่ 4: SHA-256 eaf601b1…a2aa ตรงกับ submission_sha256 ใน card
```

### คะแนน public เทียบ validation ของเรา (ทุก candidate ที่อัปโหลดแล้ว; `scratch/s2r5/public_vs_val.md`)

| cid | public 1 − RMSE | public AUC | validation: เฉลี่ยชุด A 12 ชุด | v6-mix | v7-relchan | v8-mix-relchan | เฉลี่ย 16 ชุด | AUC ต่ำสุดใน 16 ชุด |
|---|---|---|---|---|---|---|---|---|
| c00-constant (share 0.1) | 0.7889 | 0.500 | 0.5723 | 0.5516 | 0.5723 | 0.5510 | 0.5696 | — |
| c04-gbdt-v6mix | 0.6866 | 0.501 | 0.8999 | 0.8935 | 0.8440 | 0.8633 | 0.8884 | 0.881 |
| c07-ens-nnrel-gbdt-v6mix | 0.6798 | 0.510 | 0.9179 | 0.9098 | 0.8698 | 0.8883 | 0.9082 | 0.896 |
| c06-gbdt-v8mixrel | 0.6725 | 0.503 | 0.8926 | 0.8845 | 0.8752 | 0.8783 | 0.8887 | 0.869 |
| c05-gbdt-v7relchan | 0.6705 | 0.495 | 0.8664 | 0.8253 | 0.8898 | 0.8198 | 0.8635 | 0.877 |
| c03-nnrel-v6mix | 0.6649 | 0.543 | 0.9118 | 0.8985 | 0.8698 | 0.8852 | 0.9033 | 0.936 |
| c02-nn-v4prior | 0.6534 | 0.515 | 0.8966 | 0.8722 | 0.7674 | 0.8169 | 0.8705 | 0.921 |
| c01-nn-v6mix | 0.6500 | 0.506 | 0.9274 | 0.9227 | 0.8246 | 0.8745 | 0.9080 | 0.912 |
| c08-ens-gbdt-v6mix-s5 (ยังไม่อัป) | — | — | 0.9020 | 0.8948 | 0.8465 | 0.8647 | 0.8904 | 0.889 |

ที่มา: คะแนน public จากบรรทัด H2 และ AUC จากบรรทัด Log ที่คัดจากหน้า Submissions (พิมพ์ด้วยมือในสคริปต์); validation ของโมเดลคือ twin ที่เทรนบน split `train` (λ = 1.0) จาก `scores16.csv` ของรอบที่ 1 ถึง 4; validation ของค่าคงที่คำนวณจาก share 0.1 บนชุดที่ตรึงทั้ง 16 ชุด

การนับคู่ที่อันดับตรงกับ public ใน 21 คู่ของ 7 โมเดล: v1-base 7, v2-trajectory 10, v3-channel 11, v4-prior 7, v5-data 6, v6-mix 10, v7-relchan 12, v8-mix-relchan 13, เฉลี่ยชุด A 9, เฉลี่ยชุด B 14, เฉลี่ย 16 ชุด 10

**ข้อจำกัดที่ write-up ต้องรายงาน (ช่องว่างระหว่าง validation กับคะแนน public):** โมเดลทั้ง 7 ตัวที่อัปแล้ว (สองตระกูล, สี่ variant ที่ใช้เทรน และ ensemble ข้ามตระกูลหนึ่งตัว) ได้ 1 − RMSE บน validation ของเรา 0.86 ถึง 0.91 เฉลี่ย 16 ชุด แต่ได้คะแนน public เพียง 0.650 ถึง 0.687 และ AUC ของ score บน public 0.49 ถึง 0.54 ขณะที่ twin ทุกตัวได้ AUC ไม่ต่ำกว่า 0.869 บนทุกชุดที่ตรึง ส่วนค่าคงที่ share 0.1 กลับเป็นทิศตรงข้าม: ได้เพียง 0.57 บน validation ของเรา แต่ได้ 0.789 บน public สูงกว่าโมเดลทุกตัว ช่องว่างสองทิศนี้แปลว่าชุดที่ใช้ให้คะแนนต่างจาก simulator ทุก variant ที่เราประกาศ ทั้งในการกระจายของ share และในสัญญาณที่โมเดลใช้ตรวจการเติม คะแนน validation ของเราจึงไม่ใช่ค่าประมาณของคะแนนบนข้อมูลจริง อันดับระหว่างโมเดลตรงกับ public เพียง 9 จาก 21 คู่บนชุด A และมากที่สุด 14 จาก 21 คู่บนค่าเฉลี่ยของชุด B write-up ต้องรายงานคะแนนทั้งสองแบบคู่กัน บอกว่าแต่ละ candidate ถูกเลือกด้วยอะไร และบอกว่าสาเหตุของช่องว่างยังไม่รู้: คำอธิบายที่ตรวจแล้วตัดออกและสมมติฐานที่เหลืออยู่ใน handoff รอบที่ 4 และ `writeup/RESULTS.md` รอบนี้ไม่ได้ใช้ช่องว่างนี้กำหนดหรือปรับค่าใด

## Facts the next stage can rely on — ข้อเท็จจริงที่ stage ถัดไปใช้ได้

```sh
./run python -m vnoise.train_lovo report --inputs scratch/s2r5/report_inputs.json --out reports/s2_r5.md   # สร้างรายงานรอบนี้ซ้ำ (ไม่เทรน ไม่ประเมิน)
./run python scratch/s2r5/public_vs_val.py > scratch/s2r5/public_vs_val.md    # ตาราง public เทียบ validation (ต้องแก้ตัวแปร UPLOADED ด้วยมือเมื่อมีบรรทัด H2 ใหม่)
sh scratch/s2r5/verify.sh 752ce29                                              # C1–C7 ของ c08 และ check ทั้งระบบ
```
- candidate ทั้งหมดของ chain คือ c00 ถึง c08 (9 card) ไม่มี candidate ใหม่ในรอบนี้; รายการ DECISIONS ที่ประกาศ candidate ยังเป็น D-021, D-022, D-024, D-025, D-031, D-032, D-034, D-035 (D-042 ไม่ได้ประกาศ candidate และไม่ได้เขียน cid ใน backquote)
- Zindi ID ของไฟล์ที่อาจถูกเลือกเป็น final: `c00-constant` f7QiaKob (0.788895253), c04 2HfL53YD (0.686611885), c07 WzG8sTq2 (0.679822677); c08 ยังไม่มี
- ถ้า c08 ถูกอัป: ไฟล์คือ `candidates/c08-ens-gbdt-v6mix-s5/submission.csv` (SHA-256 eaf601b15cf16abacc30de73336270820db714591cb1e0d762399ef4bdfba2aa) และ comment บน Zindi คือ `c08-ens-gbdt-v6mix-s5`
- เกณฑ์ C6 (ค) ถ้ามีรอบถัดไป: ตัวอ้างอิงยังเป็น twin ของ c07 (period ≥ 0.8726, station ≥ 0.8721) เพราะรอบนี้ไม่มี candidate ใหม่
- คำเตือน `OMP: Warning #179` และคำเตือนจำนวน core ของ joblib เกิดจาก sandbox ไม่มีผลต่อผลลัพธ์ (`verify.sh` กรองออกและพิมพ์ exit code จริง)

## Caveats and limitations — ข้อควรระวังและข้อจำกัด
- รอบนี้ไม่มีโมเดลใหม่ ตัวเลข validation ทุกตัวเป็นของรอบที่ 1 ถึง 4 และ c08 ไม่เปลี่ยนตั้งแต่รอบที่ 4
- ไม่ได้ใช้ผู้ตรวจอิสระ (subagent) ในรอบนี้: c08 ผ่านการตรวจอิสระ 10 ข้อในรอบที่ 4 (`scratch/s2r4/independent_check.md`) และไม่เปลี่ยนตั้งแต่นั้น (SHA-256 ของ submission ตรง card, repro ต่าง 0) สิ่งใหม่ของรอบนี้คือรายงานที่สร้างด้วยโค้ดที่มี test และ gate report
- ตาราง λ ของ c08 เป็นงบย่อ (โมเดลในตาราง 1 seed จาก 5) ตาม D-033
- ตาราง public เทียบ validation ใช้คะแนนที่พิมพ์ด้วยมือ ถ้าบรรทัด H2 เปลี่ยนต้องแก้สคริปต์ด้วย
- การนับคู่ที่อันดับตรงกันเป็นการรายงาน ไม่ได้ใช้เลือกสิ่งใดในรอบนี้

## Not done / out of scope — ยังไม่ได้ทำหรือนอกขอบเขต
- ไม่ได้อัปโหลด (ผู้ใช้ทำที่ H2) และไม่ได้เลือก final (H4)
- ไม่ได้เทรน ไม่ได้ประเมินโมเดลใหม่ ไม่ได้สร้าง candidate ใหม่ ตามที่ผู้ใช้เลือก (D-042) งบคำนวณที่ใช้ในการเทรน: 0 นาที
- ไม่ได้สร้างหรือแก้ variant และไม่ได้แก้โค้ดใต้ `src/`
- ไม่ได้เปิด อ่าน หรือคำนวณสถิติใดจากค่าในไฟล์ที่ใช้ให้คะแนน ค่าในไฟล์ถูกอ่านเฉพาะผ่าน `vnoise.predict` ตอน `checks repro`

## Suggested first step for the next stage — ก้าวแรกที่แนะนำ
1. **ผู้ใช้ (H2):** อัป c08 ด้วยโควตาของวันที่ 12 ธ.ค. UTC (ก่อน 07:00 น. ของวันที่ 13 ตามเวลาไทย) แล้วบันทึกบรรทัด H2 ตามรูปแบบ I6 ตามที่ gate report เสนอ
2. **S5 start check:** รัน `./run python -m vnoise.checks candidates` และ `./run pytest -q` แล้วเพิ่มบรรทัด "S2.5 script gate" ใน ledger อ่านบรรทัด H2 ทั้งหมด (รวมของ c08 ถ้ามี) แล้วเสนอ final ตาม D-104: `c00-constant` (f7QiaKob) กับโมเดลที่ดีที่สุดระหว่าง c04 (2HfL53YD) และ c08
3. **S5:** `release/REPRODUCE.md` เปิดเผยลำดับเวลาของ PC1 ให้ตรงกับ Table A2 ของบทความ และระบุว่ารอบที่ 5 ไม่มี candidate ใหม่ (D-042)
