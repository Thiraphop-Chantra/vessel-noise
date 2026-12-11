---
stage: S2.4-model-r4
self_checks: PASS     # ผลของ check ที่ session นี้รันเอง (ผลลัพธ์จริงอยู่ใต้ Delivered); คำตัดสินของ gate อยู่ใน ledger และ chain/gates/ ไม่ใช่ที่นี่
checkpoint: s2.4-done-1   # tag ที่ session นี้ใส่บน commit ที่มี handoff นี้
artifacts:
  - {path: "src/vnoise/predict.py", what: "run ชนิด ensemble: เฉลี่ย share ดิบของสมาชิกตามน้ำหนัก (ไม่ใช้ calibration ของสมาชิก) แล้วหดด้วย λ และ μ ของ ensemble เอง; score = ค่าเฉลี่ยที่ไม่หด; โมเดลเดิมทำงานเหมือนเดิม", verified_by: "./run pytest tests/test_predict_ensemble.py -q → ผ่าน (รวมอยู่ใน 538 passed); checks repro: c01–c08 ต่าง 0"}
  - {path: "src/vnoise/train.py", what: "assemble_ensemble และคำสั่ง ensemble (--out หรือ --cid กับ --lovo-table); fit --member-of; card ของ ensemble ระบุสมาชิกทุกตัว", verified_by: "./run pytest tests/test_train_ensemble.py -q → ผ่าน"}
  - {path: "src/vnoise/train_lovo.py", what: "criterion_c (เกณฑ์ C6 ข้อ ค) และรายงานรอบที่รับ method, rule_text, c6c, extra_sections, notes และแถวของ ensemble", verified_by: "./run pytest tests/test_train_lovo_report_r4.py -q → ผ่าน; รายงานรอบที่ 3 สร้างซ้ำได้ตรงทุกไบต์ (diff ว่าง)"}
  - {path: "src/vnoise/checks/candidates.py", what: "จับคำอ้างอิงต้องห้ามภาษาไทยในรายการที่ประกาศ candidate ตั้งแต่ c05 และตรวจว่า card ของ ensemble ตรงกับ run.json", verified_by: "./run pytest tests/test_checks_candidates_r4.py -q → ผ่าน; ./run python -m vnoise.checks candidates → PASS c00–c08"}
  - {path: "scratch/s2r4/lovo-ens-nnrel-gbdt.csv (คู่กับ -mean.csv และ .json; commit ด้วย git add -f ที่ e82c6e1)", what: "ตาราง leave-one-variant-out ของ ensemble สองตระกูล", verified_by: "./run python -m vnoise.train_lovo table … → λ* = 1.0, C6 (ข) PASS; เทียบกับค่าเฉลี่ยตรงของผลทำนายที่รอบที่ 3 เก็บไว้ ต่าง 0"}
  - {path: "candidates/c07-ens-nnrel-gbdt-v6mix/", what: "submission.csv และ card.yaml ของ candidate ลำดับ 1", verified_by: "submit validate → PASS; checks.repro → largest difference 0"}
  - {path: "candidates/c08-ens-gbdt-v6mix-s5/", what: "submission.csv และ card.yaml ของ candidate ลำดับ 2", verified_by: "submit validate → PASS; checks.repro → largest difference 0"}
  - {path: "artifacts/c07-ens-nnrel-gbdt-v6mix/, artifacts/c08-ens-gbdt-v6mix-s5/", what: "สำเนา weights และ run.json ของสมาชิกใต้ members/, run.json ของ ensemble (มี calibration), train.log, MANIFEST.sha256 (อยู่นอก git)", verified_by: "checks candidates: SHA-256 ของ weights ทุกสมาชิกตรง card; calibration ตรงกับตาราง"}
  - {path: "reports/s2_r4.md", what: "ตาราง leave-one-variant-out สามตาราง, validation 16 ชุดพร้อม CI ของทุกโมเดลที่ลอง, C6 (ก) (ข) (ค), smoke ของเวอร์ชันสุดท้าย และการตรวจเสริม", verified_by: "./run python -m vnoise.train_lovo report --inputs scratch/s2r4/report_inputs.json --out reports/s2_r4.md"}
  - {path: "scratch/s2r4/contrast_probe.py, contrast_probe.md, contrast_probe.csv (commit ด้วย git add -f)", what: "การตรวจเสริม: twin 7 ตัวบนชุด v6-mix ที่ดัดแปลง 8 แบบ (inference อย่างเดียว ไม่ใช่เกณฑ์)", verified_by: "./run python scratch/s2r4/contrast_probe.py → exit 0; ตัวเลขของ twin เดิมตรงกับที่วัดช่วงวางแผน"}
  - {path: "chain/gates/02-model-r4-report.md", what: "gate report ของ H2", verified_by: "นับ candidate ใหม่ 2 ตัว, สถานะ H1"}
decisions: [D-033, D-034, D-035]
assumptions:
  - "คะแนน validation ทุกตัวมาจาก simulator ของ S1 และ S1b ซึ่งคะแนน public ของ 6 ตัวแรกแสดงแล้วว่าต่างจากชุดที่ใช้ให้คะแนนมาก"
  - "การตรวจเสริมบอกว่าการเติมแบบใดทำให้ validation ของเรามีอาการแบบคะแนน public ไม่ได้บอกว่าชุดที่ใช้ให้คะแนนสร้างแบบนั้นจริง"
  - "ตารางของ ensemble สองตระกูลใช้สมาชิกเครือข่ายงบย่อ 1,000 จาก 5,000 step และตารางของ ensemble 5 seed ใช้โมเดล 1 seed (ประกาศไว้ใน D-033)"
  - "ตัวเลขคาดการณ์ 0.69–0.70 ของ c07 และ c08 มาจากเหตุผลเรื่องการลดความผิดพลาดส่วนที่ไม่เกี่ยวกับ target ไม่ใช่จากการวัด"
open_issues:
  - {issue: "ไม่มีโมเดลใดชนะค่าคงที่ของ benchmark และหลักฐานของรอบนี้บอกว่าภายใต้ variant ที่ตรึงไว้ไม่น่ามี (ดู plan_changes)", severity: high, owner_stage: "ผู้ใช้, planner"}
  - {issue: "W1 ยังไม่เริ่มใน repo ณ ตอนจบรอบนี้ (ไม่มี branch chain/W1 และไม่มี writeup/) ขณะที่ ledger กำหนดให้ผ่าน gate ก่อน 2026-12-11 18:00 น.", severity: high, owner_stage: "ผู้ใช้"}
  - {issue: "c00-constant ยังไม่มีบรรทัดอัปโหลดใน ledger ณ ตอนเขียน handoff: gate report เสนอให้อัปด้วยโควตาของวันที่ 11 ธ.ค. UTC", severity: medium, owner_stage: "ผู้ใช้"}
  - {issue: "U2 (กระทู้ 37302) ยังไม่มีบรรทัดคำตอบใน ledger", severity: medium, owner_stage: "ผู้ใช้"}
  - {issue: "c08 ไม่ถึงเกณฑ์ C6 (ค) บนชุด period ของ v8-mix-relchan (0.8657 เทียบ 0.8729) และใช้ข้อยกเว้นตาม D-002 ใน gate report", severity: low, owner_stage: "ผู้ใช้ที่ H2"}
  - {issue: "การตรวจเสริมเป็นสคริปต์ใน scratch/ ไม่มี unit test: ถ้า W1 จะใช้ตัวเลขนี้ใน write-up ควรย้ายเป็นโค้ดของ W1 พร้อม test", severity: low, owner_stage: W1}
  - {issue: "สมาชิกเครือข่ายที่เทรนก่อนรอบที่ 3 ไม่มี train_mean_share ใน run.json การประกอบ ensemble ที่มีสมาชิกแบบนี้จึงคำนวณซ้ำจาก seed ราว 4 นาทีทุกครั้ง", severity: low, owner_stage: S2}
plan_changes:
  - {finding: "candidate ทั้ง 6 ตัวที่อัปแล้ว (สองตระกูล สี่ variant) ได้ AUC ราว 0.5 และต่ำกว่าค่าคงที่ 0.7539; การตรวจเสริมของรอบนี้พบว่าในเงื่อนไขที่ลอง 8 แบบ มีแบบเดียวที่ให้อาการนี้กับทุกตระกูลบน validation ของเรา คือการเติมที่คงที่ตลอดหน้าต่างและมีรูปสเปกตรัมของพื้นหลัง ซึ่งไม่มี variant ที่ตรึงไว้ตัวใดสร้างและการแปลงรายหน้าต่างมองไม่เห็น; λ* ยังเป็น 1.0 การหดของ D-103 จึงไม่ช่วย; ภายใต้ชุด variant ที่ตรึงถาวร (D-101 ข้อ 6) รอบ S2 ที่เหลือจึงไม่น่าได้โมเดลที่ชนะค่าคงที่", affected_stages: "S2.5, S2.6, S5, W1, W2, H4", proposed_change: "session นี้ไม่แก้แผน ทางเลือกสำหรับผู้ใช้กับ planner: (1) ไม่แก้แผน: ปิดงานตาม D-104 คือ c00-constant กับโมเดลที่ดีที่สุด ให้ S2.5 เหลือเพียงการอ่านคะแนนของ c07 และ c08 กับรายงานสถานะ D-104 แล้วใช้เวลาที่เหลือกับ W1 และ W2 ซึ่งข้อค้นพบนี้เป็นข้อจำกัดและ control ที่รายงานได้; (2) ถ้าจะแก้แผน ต้องให้ planner ประเมินกับ F-24, F-31 และ U2 ก่อน เช่น ให้ตารางที่เลือก λ ของ D-103 รวมชุดที่การเติมไม่มีความต่างภายในหน้าต่างซึ่งสร้างจากชุด validation ของเราเอง ผลคือ share ที่ส่งออกถูกดึงเข้าหา μ ของข้อมูลเทรน ซึ่งจะดีขึ้นหรือแย่ลงบนชุดที่ใช้ให้คะแนนขึ้นกับค่าเฉลี่ย share จริงที่เราไม่รู้; การเปิดชุด variant อีกครั้งขัดกับ D-101 ข้อ 6"}
external_content: none
---
# Handoff S2.4-model-r4 → S2.5 (และ W1, S5)

**ผลสำคัญ**
- รอบนี้ส่ง candidate สองตัวที่เป็น ensemble น้ำหนักเท่ากันของสูตรที่ประกาศแล้ว ตามที่ผู้ใช้เลือกตอนวางแผน
  - `c07-ens-nnrel-gbdt-v6mix`: เครือข่าย nn-tfmixer-rel กับต้นไม้ gbdt-hgb บน v6-mix ใช้ weights เดิมของ c03 และ c04 ไม่เทรนใหม่ twin ได้ 0.9082 บน 16 ชุด เทียบ 0.9033 และ 0.8884 ของสมาชิก ผ่าน C6 ครบสามข้อ
  - `c08-ens-gbdt-v6mix-s5`: ต้นไม้ gbdt-hgb บน v6-mix 5 seed twin ได้ 0.8904 เทียบ 0.8873–0.8891 ของ seed เดี่ยว ผ่าน C6 (ก) และ (ข) แต่ไม่ถึงเกณฑ์ (ค) บนชุด period (0.8657 เทียบ 0.8729) ซึ่ง gate report ให้เหตุผลตาม D-002
- ตาราง leave-one-variant-out ให้ λ* = 1.0 อีกครั้ง share ที่ส่งออกจึงเท่ากับค่าเฉลี่ยของสมาชิก
- การตรวจเสริมพบว่าเงื่อนไขเดียวที่ทำให้ทุกตระกูลได้ AUC ราว 0.5 บน validation ของเรา คือการเติมที่ไม่มีความต่างภายในหน้าต่าง (คงที่ตลอด 15 นาทีและมีรูปสเปกตรัมของพื้นหลัง) ซึ่งไม่มี variant ที่ตรึงไว้ครอบ และ feature รายหน้าต่างมองไม่เห็น
  - ภายใต้ variant ที่ตรึงไว้ จึงไม่มีเหตุให้คาดว่าโมเดลใดจะชนะค่าคงที่ 0.7539 และ c07 กับ c08 ก็คาดว่าได้เพียงราว 0.69–0.70
  - ข้อนี้อยู่ใต้ `plan_changes` ข้างบน: session นี้ไม่แก้แผน

คำนำหน้าคำสั่ง: รันจาก root ของ repo ด้วย `./run <คำสั่ง>` (= `uv run --locked`)

## Delivered — สิ่งที่ส่งมอบ

### Start check (รอบที่ 4)

| ข้อ | คำสั่งหรือสิ่งที่อ่าน | ผล |
|---|---|---|
| ก่อนเริ่ม | commit ไฟล์ของ reviewer ของ S1b ตามย่อหน้าแรกของข้อความที่วางมา | ทำไปแล้วในรอบที่ 3 (985cc31) และ working tree สะอาด จึงไม่มีอะไรให้ commit |
| 1 | บรรทัด "S1b review: PASS" ใน ledger | มี: "S1b review: PASS 2026-12-10 (reviewer; chain/gates/01b-sim-b-review-1.md)" |
| 2 | `./run python -m vnoise.checks candidates`; `./run pytest -q` | c00-constant, c01 ถึง c06 PASS (`scratch/s2r4/start_candidates.txt`); `504 passed` (`scratch/s2r4/start_pytest.txt`); เพิ่มบรรทัด "S2.3 script gate: PASS 2026-12-11" ใน ledger (3465577) |
| 3 | บรรทัด H2 | c01 0.650029874, c02 0.653424844, c03 0.664866347, c04 0.686611885, c05 0.670460021, c06 0.672549878; `c00-constant` ยังไม่มีบรรทัด จึงถือว่ายังไม่อัป |
| 4 | โควตา ณ 2026-12-11 07:55 UTC | ใช้ไป 6 เหลือ 6 = 2 (11 ธ.ค. UTC ยังไม่ใช้) + 2 (12) + 2 (13 ถึง 11:30 UTC) เขียนไว้ใน `scratch/s2r4/plan.md` (commit ที่ 3465577) |

### คำถามที่ผู้ใช้ตอบในช่วงวางแผน (2026-12-11)

- คู่ของรอบ: "สองตระกูล + 5 seed" (บันทึกเป็น D-033 ข้อ 2 และ 3)
- ลำดับอัปโหลดที่ gate report เสนอ: "อัป c00 วันนี้"
- ช่วงวางแผน session อ่านอย่างเดียว: ให้คะแนนผลทำนายที่รอบที่ 3 เก็บไว้ และรัน inference ของ twin เดิมบนชุดที่ตรึง (ไม่เทรน ไม่เขียนไฟล์) ตัวเลขชุดนั้นสร้างซ้ำแล้วด้วย `scratch/s2r4/contrast_probe.py`

### ตาราง leave-one-variant-out (`reports/s2_r4.md`)

| ตระกูล | โมเดลในตาราง | λ* | ค่าเฉลี่ย 12 ชุดที่ λ* [CI 95%] | ที่ λ = 0 (ค่าคงที่ μ) | C6 (ข) |
|---|---|---|---|---|---|
| ensemble nn-tfmixer-rel + gbdt-hgb (ใหม่) | ค่าเฉลี่ยของโมเดลในตารางของรอบที่ 3 ของสองตระกูล ไม่เทรนใหม่ (เครือข่ายงบย่อ 1,000 step) | 1.0 | 0.8806 [0.8760, 0.8852] | 0.6584 | PASS (ห่าง 0.2222 > ครึ่ง CI 0.0046) |
| gbdt-hgb (ของรอบที่ 3; ใช้กับ c08 เป็นตารางงบย่อ 1 จาก 5 seed) | เต็ม 300,000 หน้าต่าง, 1 seed | 1.0 | 0.8778 [0.8734, 0.8825] | 0.6583 | PASS (0.2195 > 0.0045) |
| nn-tfmixer-rel (ของรอบที่ 3; แสดงเทียบ) | ย่อ 1,000 จาก 5,000 step | 1.0 | 0.8631 [0.8577, 0.8682] | 0.6584 | PASS (0.2047 > 0.0053) |

- แถวที่อ่อนที่สุดของ ensemble สองตระกูลคือเมื่อไม่เห็น v2-trajectory (period 0.8348, station 0.7888) ซึ่งต่ำกว่าต้นไม้อย่างเดียวในแถวนั้น (0.8622, 0.8124) เพราะสมาชิกเครือข่ายงบย่ออ่อนในแถวนี้
- ตารางใหม่ตรงกับค่าเฉลี่ยตรงของผลทำนายที่รอบที่ 3 เก็บไว้ทุกค่าที่สุ่มเทียบ (ต่าง 0)

### Twin ของ candidate และ C6

| candidate | twin (split train) | C6 (ก): twin บน v6-mix เฉลี่ย period และ station | constant | physics | C6 (ค): v8-mix-relchan period / station (เกณฑ์ 0.8729 / 0.8572) | เฉลี่ยชุด A | เฉลี่ยชุด B | เฉลี่ย 16 ชุด |
|---|---|---|---|---|---|---|---|---|
| `c07-ens-nnrel-gbdt-v6mix` | `scratch/s2r4/runs/ens-nnrel-gbdt-v6-mix-train` (ensemble ของ twin เดิมสองตัว) | 0.9098 (0.9171, 0.9024) | 0.6301 | 0.6180 | 0.8900 / 0.8867 → ผ่าน | 0.9179 | 0.8790 | 0.9082 |
| `c08-ens-gbdt-v6mix-s5` | `scratch/s2r4/runs/ens-gbdt-v6-mix-train-s5` (seed 1 เดิม และ seed 2–5 ใหม่ ตัวละราว 86 วินาที) | 0.8948 (0.9027, 0.8868) | 0.6301 | 0.6180 | 0.8657 / 0.8637 → period ไม่ถึงเกณฑ์ | 0.9020 | 0.8556 | 0.8904 |

- λ = 1.0 ค่าที่หดแล้วจึงเท่ากับค่าที่ไม่หด
- twin เดี่ยวของต้นไม้ seed 1 ถึง 5 ได้เฉลี่ย 16 ชุด 0.8884, 0.8883, 0.8873, 0.8891, 0.8885 การเฉลี่ย 5 seed จึงเพิ่มราว 0.002

### Candidate ที่เสนอ (เวอร์ชันสุดท้ายบน split `all` ประกอบที่ commit f8ee032)

| ลำดับ | cid | decision | สมาชิก (weights, SHA-256 ย่อ) | submission (SHA-256) | λ | μ ใน card | inference |
|---|---|---|---|---|---|---|---|
| 1 | `c07-ens-nnrel-gbdt-v6mix` | D-034 | สำเนาของ c03 (`model.pt` f32c1fe6…) และ c04 (`model.joblib` cdf7fba5…) น้ำหนักตัวละ 0.5; รวม 7,898,641 ไบต์ | 88aa8c6e…1f62 | 1.0 | 0.350019 | 2.5 วินาที, 602 MB |
| 2 | `c08-ens-gbdt-v6mix-s5` | D-035 | สำเนาของ c04 และต้นไม้ seed 2–5 ที่เทรนใหม่ (b7ce3167…, 0d15d50a…, 0677cf43…, 5ef43bea…) น้ำหนักตัวละ 0.2; รวม 38,633,158 ไบต์ | eaf601b1…a2aa | 1.0 | 0.349987 | 1.3 วินาที, 299 MB |

- μ ของ c07 คือค่าเฉลี่ยของ 0.350062 (เครือข่าย คำนวณซ้ำจาก seed) และ 0.349975 (ต้นไม้ จาก `run.json`)
- Smoke ของตัว `all` บน 16 ชุด (ไม่ใช่ validation): c07 ชุด A 0.9346 และชุด B 0.8881; c08 ชุด A 0.9213 และชุด B 0.8610 ทั้งสองไม่ต่ำกว่า twin จึงถือว่าการประกอบและการเทรนปกติ

ลำดับ commit ที่ C4 ตรวจ (เวลาไทย 11 ธ.ค.):
- D-033 (d1a5c47, 15:09) → แถวของตารางและ twin ทุกตัวสร้างที่ d1a5c47
- ตาราง (e82c6e1, 15:23)
- D-034 และ D-035 (f8ee032, 15:25) → สมาชิก seed 2–5 เทรนที่ f8ee032 ด้วย `--member-of` และ ensemble ทั้งสองประกอบที่ f8ee032
- card (6f80f9a, 15:36)

งบคำนวณของรอบ:

| งาน | วินาที |
|---|---|
| twin ต้นไม้ seed 2–5 (split train) 4 ตัว | 346.5 |
| สมาชิก seed 2–5 ของ c08 (split all) 4 ตัว | 342.8 |
| **รวมการเทรน** | **689.3 (11.5 นาที; เพดาน 4 ชั่วโมง)** |
| คำนวณ μ ของสมาชิกเครือข่ายซ้ำจาก seed 2 ครั้ง (ไม่ใช่การเทรน) | 446 |
| ประเมิน 16 ชุดของแถวตาราง 6 แถว, twin 6 ตัว, smoke 2 ตัว และการตรวจเสริม | ราว 6 นาที |

ครั้งที่นานที่สุดคือ 88.8 วินาที ไม่มีการเทรนเครือข่ายในรอบนี้

### เกณฑ์ C1 ถึง C8: คำสั่งที่รันและผลลัพธ์จริง (`scratch/s2r4/verify.txt`, บน branch `chain/S2.4` ที่ 9335da9 ก่อน merge)

```
C1  $ ./run python -m vnoise.submit validate candidates/c07-ens-nnrel-gbdt-v6mix/submission.csv
    PASS candidates/c07-ens-nnrel-gbdt-v6mix/submission.csv rows=1500 sha256=88aa8c6e291822cf7c9a6b4a521e621dc8ee44a1b7fdf814ded7c15ce0c11f62
    $ ./run python -m vnoise.submit validate candidates/c08-ens-gbdt-v6mix-s5/submission.csv
    PASS candidates/c08-ens-gbdt-v6mix-s5/submission.csv rows=1500 sha256=eaf601b15cf16abacc30de73336270820db714591cb1e0d762399ef4bdfba2aa
C2  $ ./run python -m vnoise.checks.repro c07-ens-nnrel-gbdt-v6mix c08-ens-gbdt-v6mix-s5
    PASS c07-ens-nnrel-gbdt-v6mix: 1500 rows, largest difference 0 (tolerance 1e-06)
    PASS c08-ens-gbdt-v6mix-s5: 1500 rows, largest difference 0 (tolerance 1e-06)
    $ ./run python -m vnoise.checks repro   → c01 ถึง c08 ทุกตัว largest difference 0; [PASS] repro
C3  $ ./run pytest tests/test_firewall.py -q   → 11 passed
C4  $ ./run python -m vnoise.checks candidates
    PASS c07-ens-nnrel-gbdt-v6mix: variants ['v6-mix'], decision D-034, family ensemble(nn-tfmixer-rel + gbdt-hgb)
    PASS c08-ens-gbdt-v6mix-s5: variants ['v6-mix'], decision D-035, family ensemble(5 x gbdt-hgb)
    (c00–c06 PASS เหมือนเดิม; cards checked: 9; [PASS] candidates)
C5  (check เดียวกัน) ledger reads in code (src/), configuration (configs/) and cards: none
    calibration_split ของทั้งสอง card ขึ้นต้นด้วย data/processed/val; ช่อง calibration ตรงกับตารางที่ commit แล้ว
    (c07: scratch/s2r4/lovo-ens-nnrel-gbdt.csv ที่ e82c6e1; c08: scratch/s2r3/lovo-gbdt-hgb.csv ที่ e25f921; λ* คำนวณใหม่ = 1.0) และกับ run.json
C6  reports/s2_r4.md:
    40: Criterion C6 (b): mean at lambda* 0.8806 − mean at lambda = 0 0.6584 = 0.2222 against half the interval width 0.0046: PASS   (ตารางของ c07)
    62: Criterion C6 (b): mean at lambda* 0.8778 − mean at lambda = 0 0.6583 = 0.2195 against half the interval width 0.0045: PASS   (ตารางของ c08)
    206: C6 (a) for `c07-ens-nnrel-gbdt-v6mix`: PASS        233: C6 (a) for `c08-ens-gbdt-v6mix-s5`: PASS
    265: C6 (c) for `c07-ens-nnrel-gbdt-v6mix`: PASS        266: C6 (c) for `c08-ens-gbdt-v6mix-s5`: NOT MET
    262: | twin of c08 … | v8-mix-relchan/period | 0.8657 | 0.8865 | 0.0136 | 0.8729 | no |   → ข้อยกเว้นตาม D-002 ใน gate report
C7  $ ./run python -m vnoise.checks deps → [PASS] deps (exit 0); denied packages (AutoML, paid-service or API clients): none; ไม่มีแพ็กเกจใหม่
C8  gate report เสนอ candidate ใหม่ 2 ตัว (เพดาน 2 ของรอบที่รันวันที่ 11 ธ.ค. ตามเวลาไทย) และระบุสถานะ H1 (โพสต์แล้ว 2026-12-08)
ทั้งระบบ $ ./run pytest -q → 538 passed (test เดิม 504 และใหม่ 34 ใน 4 ไฟล์ใหม่)
       $ ./run python -m vnoise.checks all → [PASS] candidates, deps, firewall, repro, s0, s1, s1b
       $ ./run ruff check src tests → All checks passed!; ./run ruff format --check src tests → 88 files already formatted
ไฟล์ที่ต้องคงไว้ $ git diff --stat main -- SPEC.md chain/FACTS.md configs/variants configs/variants-b configs/models data/processed/val data/processed/val-b
    candidates/c00…c06 src/vnoise/{reference,io,infer,submit,sim,splits,eval,baselines}* src/vnoise/checks/{s1,s1b,__init__,__main__,deps,firewall,s0}.py → (ว่าง)
    $ git diff --diff-filter=MD --stat main -- tests → (ว่าง)
```

หลัง merge เข้า `main` (commit 7681fcd, `scratch/s2r4/verify_main.txt`): C1 ถึง C7 ให้ผลเดียวกับบน branch; `./run pytest -q` → `538 passed`; `./run python -m vnoise.checks all` → `[PASS]` candidates, deps, firewall, repro (c01 ถึง c08 largest difference 0), s0, s1, s1b; `git diff --stat e8bb2b1 --` ของไฟล์ที่ต้องคงไว้ → ว่าง; `git diff --diff-filter=MD --stat e8bb2b1 -- tests` → ว่าง

### การตรวจอิสระ

ผู้ตรวจอิสระหนึ่งตัว (subagent Opus 5.5 อ่านอย่างเดียว ตามที่ prompt อนุญาตไม่เกิน 2 ตัว) ตรวจทั้งสอง candidate 10 ข้อ **ผ่านทุกข้อ** (รายงานเต็มที่ `scratch/s2r4/independent_check.md` และคำสั่งงานที่ `scratch/s2r4/independent_check_brief.md`)
- validator, repro (ต่าง 0), `checks candidates` และ firewall ผ่าน
- weights ของสมาชิกทุกตัวตรงกับ `run.json` และ card และเป็นสำเนาทุกไบต์ของ c03, c04 และของ `scratch/s2r4/finals/` (ตรวจด้วย `cmp`) น้ำหนักคือ 0.5 สองตัว และ 0.2 ห้าตัว
- คำนวณค่าเฉลี่ยของสมาชิกเองบน v6-mix/station แล้วเทียบกับ `load_predictor` ของ candidate ได้ต่าง 0 ทั้งสองตัว และสร้างคะแนนของ twin ซ้ำได้ตรงกับ `scores16.csv`
- คำนวณ λ* ใหม่ได้ 1.0 ทั้งสองตาราง ตัวเลขของเกณฑ์ (ข) ตรง และ μ เท่ากับค่าเฉลี่ยถ่วงน้ำหนักของสมาชิก
- คำนวณแถว v2-trajectory/station ของตารางใหม่ซ้ำจากผลทำนายของรอบที่ 3 ได้ตรงที่ λ 1.0, 0.5 และ 0
- ลำดับ commit ถูก: D-033 มาก่อน run ทุกตัวของรอบ, ตารางอยู่ใน `train_commit`, D-034 และ D-035 มาก่อน card
- C6 ในรายงานตรงกับไฟล์ประเมิน: (ค) ผ่านสำหรับ c07 และไม่ถึงเกณฑ์สำหรับ c08 ตามที่รายงานเขียน
- ไฟล์ที่ต้องคงไว้ไม่เปลี่ยน และ D-034 กับ D-035 ไม่มีคำอ้างอิงต้องห้ามทั้งไทยและอังกฤษ

ข้อสังเกต (ไม่กันงาน):
1. λ = 1.0 การหดจึงคงค่าเดิม ผู้ตรวจยืนยันสูตรการหดได้ผ่านแถวของตารางที่ λ 0.5 และ 0 เท่านั้น ไม่ใช่ผ่านไฟล์ที่ส่งออก
2. สมาชิกที่นำมาใช้ซ้ำมี commit เก่ากว่า D-033 (c03, c04, twin เดิม และโมเดลในตารางของรอบที่ 3) ตามที่ D-033 ข้อ 2 และ 4 ประกาศไว้
3. ประโยค "สมาชิกเทรนบน split all หลังมีคะแนน validation ของ twin" ใน D-034 เป็นจริงในความหมายว่า weights ของ c03 และ c04 เทรนหลัง twin ของสูตรนั้นเอง ไม่ใช่หลัง twin ของ ensemble
4. ไฟล์ untracked ที่ผู้ตรวจเห็นตอนจบคือ gate report ที่ session นี้กำลังเขียนอยู่พร้อมกัน ไม่ใช่ไฟล์ที่ผู้ตรวจสร้าง
5. ผู้ตรวจไม่ได้รัน bootstrap ซ้ำ ไม่ได้รัน test ทั้งชุดหรือ `checks all` (session นี้รันเอง) และไม่ได้อ่านค่าในไฟล์ที่ใช้ให้คะแนนหรือใน submission

### การตรวจเสริม: twin บนชุด v6-mix ที่ดัดแปลง (ไม่ใช่เกณฑ์; ตารางเต็มท้าย `reports/s2_r4.md`)

ค่าเฉลี่ยของชุด period และ station (ชุดละ 2,000 หน้าต่าง): 1 − RMSE และ AUC ในวงเล็บ

| เงื่อนไข | twin ของ c01 (เครือข่าย) | twin ของ c03 (เครือข่าย input สัมพัทธ์) | twin ของ c04 (ต้นไม้) | twin ของ c07 | twin ของ c08 | ค่าคงที่ที่ดีที่สุดของชุด |
|---|---|---|---|---|---|---|
| ไม่ดัดแปลง | 0.9227 (0.983) | 0.8985 (0.964) | 0.8935 (0.929) | 0.9098 (0.941) | 0.8948 (0.932) | 0.6302 |
| สลับลำดับนาที | 0.9040 (0.977) | 0.7812 (0.912) | 0.8696 (0.924) | 0.8409 (0.930) | 0.8712 (0.926) | 0.6302 |
| พื้นหลังแกว่งรายนาที 3 dB | 0.8526 (0.949) | 0.8576 (0.926) | 0.8139 (0.824) | 0.8526 (0.848) | 0.8159 (0.827) | 0.6366 |
| พื้นหลังแกว่งรายนาที 6 dB | 0.7820 (0.939) | 0.8192 (0.901) | 0.6973 (0.682) | 0.7799 (0.731) | 0.6907 (0.677) | 0.6564 |
| พื้นหลังแกว่งราย cell 3 dB | 0.8905 (0.947) | 0.8524 (0.865) | 0.8684 (0.884) | 0.8744 (0.892) | 0.8689 (0.883) | 0.6385 |
| การเติมคงที่ตลอดหน้าต่าง (สเปกตรัมของเรือ) | 0.7882 (0.920) | 0.5154 (0.178) | 0.7688 (0.875) | 0.6605 (0.839) | 0.7673 (0.873) | 0.6302 |
| การเติมคงที่และมีรูปสเปกตรัมของพื้นหลัง | 0.5062 (0.479) | 0.4954 (0.344) | 0.5271 (0.517) | 0.5134 (0.479) | 0.5267 (0.501) | 0.6302 |

- แถวสุดท้ายคือแถวเดียวที่ทุกโมเดลได้ AUC ราว 0.5 และแพ้ค่าคงที่ โมเดลทำนายราว 0.02–0.09 ทั้งหน้าต่างที่เติมและไม่เติม
- c07 ทนพื้นหลังที่แกว่งได้ดีกว่าต้นไม้ แต่แย่กว่าเมื่อการเติมคงที่ เพราะสมาชิกเครือข่ายใช้ input สัมพัทธ์กับ band

### คะแนน public เทียบ validation ของเรา (candidate ที่อัปโหลดแล้วทุกตัว)

| cid | public 1 − RMSE | public AUC (Score Added Vessel) | twin: เฉลี่ย 12 ชุดของชุด A | twin: v6-mix | twin: v7-relchan | twin: v8-mix-relchan | AUC ต่ำสุดของ twin บน 16 ชุด |
|---|---|---|---|---|---|---|---|
| c01-nn-v6mix | 0.6500 | 0.506 | 0.9274 | 0.9227 | 0.8246 | 0.8745 | 0.912 |
| c02-nn-v4prior | 0.6534 | 0.515 | 0.8966 | 0.8722 | 0.7674 | 0.8169 | 0.921 |
| c03-nnrel-v6mix | 0.6649 | 0.543 | 0.9118 | 0.8985 | 0.8698 | 0.8852 | 0.936 |
| c04-gbdt-v6mix | 0.6866 | 0.501 | 0.8999 | 0.8935 | 0.8440 | 0.8633 | 0.881 |
| c05-gbdt-v7relchan | 0.6705 | 0.495 | 0.8664 | 0.8253 | 0.8898 | 0.8198 | 0.877 |
| c06-gbdt-v8mixrel | 0.6725 | 0.503 | 0.8926 | 0.8845 | 0.8752 | 0.8783 | 0.869 |

ที่มาของตัวเลข:
- คะแนน public และ AUC มาจากบรรทัด H2 และ Log ของ ledger
- validation คือค่าเฉลี่ยของชุด period และ station ของ twin จาก `scratch/s2r3/eval/*/scores16.csv`
- c07 และ c08 ยังไม่อัปโหลด จึงยังไม่อยู่ในตาราง (validation ของ twin อยู่ในหัวข้อ Twin ข้างบน)

**ข้อจำกัดที่ write-up ต้องรายงาน:**
- candidate ทั้งหกที่อัปโหลดแล้วได้ 1 − RMSE บน validation ของเรา 0.87 ถึง 0.93 แต่ได้คะแนน public 0.650 ถึง 0.687 ต่ำกว่าค่าคงที่ 0.1 ของ starter notebook (benchmark 0.754)
- AUC ของ score บน public อยู่ที่ 0.49 ถึง 0.54 ขณะที่ twin ได้ไม่ต่ำกว่า 0.87 บนทุกชุดที่ตรึงทั้ง 16 ชุด
- อันดับระหว่าง candidate ตรงกับ public เพียง 5 จาก 15 คู่บนชุด A และมากที่สุด 10 จาก 15 คู่บน v7-relchan
- ช่องว่างนี้แปลว่าชุดที่ใช้ให้คะแนนต่างจาก simulator ทุก variant ที่เราประกาศ ผลบน validation ของเราจึงไม่ใช่ค่าประมาณของคะแนนบนข้อมูลจริง และ write-up ต้องรายงานคะแนนทั้งสองแบบคู่กัน พร้อมบอกว่าตัวใดเลือกด้วยอะไร
- คำอธิบายที่ตรวจแล้วตัดออกมีสี่ข้อ: บั๊กการอ่านหรือเขียนไฟล์ (Log 2026-12-08); ระดับ ความไวตามความถี่ ข้อมูลขาด และการต่อช่วง (ชุด stress ของ D-023); relative channel ที่อิงพื้นหลังตามนิยามของ D-102 (c05, c06); ลำดับนาทีและพื้นหลังที่แกว่ง (การตรวจเสริมของรอบนี้)
- คำอธิบายที่ validation ของเราสร้างอาการเดียวกันได้มีข้อเดียว คือการเติมที่ไม่มีความต่างภายในหน้าต่าง แต่ยังเป็นสมมติฐาน: เราไม่ได้ดูไฟล์ที่ใช้ให้คะแนนและไม่มี variant ที่ประกาศไว้สำหรับกรณีนี้ สาเหตุที่แท้จริงจึงยังไม่รู้

## Facts the next stage can rely on — ข้อเท็จจริงที่ stage ถัดไปใช้ได้

```sh
./run python -m vnoise.train ensemble --members RUN RUN … --out DIR             # ensemble ของ run ที่เทรนบน split เดียวกัน น้ำหนักเท่ากัน
./run python -m vnoise.train fit --config <cfg> --variant V --split all --seed S --member-of <cid> --out DIR
./run python -m vnoise.train ensemble --cid <cid> --members artifacts/<cid เดิม> DIR … --lovo-table <csv ที่ commit แล้ว>
./run python -m vnoise.train_lovo evaluate DIR --out-root scratch/s2r<n>/eval     # ใช้กับ ensemble ได้เหมือน run ปกติ
./run python -m vnoise.train_lovo table --family NAME --runs-root DIR --evals-root DIR --out CSV   # แถวเป็น ensemble ได้
./run python -m vnoise.train card <cid> --twin <ensemble ของ twin> --twin-eval <โฟลเดอร์ประเมินของ twin>
./run python -m vnoise.train_lovo report --inputs scratch/s2r4/report_inputs.json --out reports/s2_r4.md
./run python scratch/s2r4/contrast_probe.py                                     # การตรวจเสริม (รายชื่อโมเดลอยู่ในตัวแปร RUNS)
```
- ensemble คือโฟลเดอร์ที่มี `run.json` ชนิด `ensemble` และสำเนาสมาชิกใต้ `members/` จึงใช้กับ `load_predictor`, `evaluate`, `table`, `card`, `checks repro` ได้เหมือน run ปกติ
  - `ensemble --cid` รับเฉพาะสมาชิกที่เทรนบน split `all` ภายใต้รายการที่ประกาศแล้ว (เวอร์ชันสุดท้ายของ candidate เดิม หรือ run ที่ทำด้วย `fit --member-of`)
  - key ใหม่ของไฟล์ inputs ของรายงาน: `method`, `rule_text`, `c6c`, `extra_sections`, `notes`
- **เกณฑ์ C6 (ค) ของรอบถัดไป:** candidate ที่ดีที่สุดหลัง PC1 บน v8-mix-relchan คือ twin ของ c07 (`scratch/s2r4/eval/ens-nnrel-gbdt-v6-mix-train`, λ 1.0)
  - period 0.8900 (ครึ่ง CI 0.0173) → ต้องไม่ต่ำกว่า 0.8726
  - station 0.8867 (ครึ่ง CI 0.0145) → ต้องไม่ต่ำกว่า 0.8721
- ชุด variant ตรึงถาวร ตารางทั้งสามใช้ซ้ำได้: `scratch/s2r4/lovo-ens-nnrel-gbdt.csv`, `scratch/s2r3/lovo-gbdt-hgb.csv`, `scratch/s2r3/lovo-nn-tfmixer-rel.csv`
- twin และการประเมินของรอบนี้อยู่ที่ `scratch/s2r4/runs/` และ `scratch/s2r4/eval/`; สมาชิก seed 2–5 ของ c08 อยู่ที่ `scratch/s2r4/finals/`
- รายการใน DECISIONS ห้ามเขียน cid เดิมไว้ในเครื่องหมาย backquote และรายการที่ประกาศ candidate ตั้งแต่ c05 ห้ามมีคำที่ตัวสแกนจับ ทั้งอังกฤษ (`vnoise.checks.s1.FORBIDDEN_PATTERNS`) และไทย (`vnoise.checks.candidates.THAI_CITATIONS`)
- โค้ดใต้ `src/` และ card ห้ามมีคำที่ตัวสแกน C5 จับ (ดู `LEDGER_PATTERNS` ใน `src/vnoise/checks/candidates.py`)
- คำเตือน `OMP: Warning #179` และคำเตือนจำนวน core ของ joblib เกิดจาก sandbox ไม่มีผลต่อผลลัพธ์
- บรรทัด Log ที่เก่าที่สุด 6 บรรทัดของ ledger (8 ธ.ค.: planner, S0, H1, S1, S2.1) ย้ายไป `chain/log-archive.md` ตามตัวอักษร ตามกติกาของหัวข้อ Log; บรรทัด H2 ทุกบรรทัดยังอยู่ใน ledger

## Caveats and limitations — ข้อควรระวังและข้อจำกัด

- λ* = 1.0 ทำให้ share ที่ส่งออกของ c07 และ c08 เท่ากับค่าเฉลี่ยของสมาชิก การหดของ D-103 ไม่ได้เปลี่ยนไฟล์
- c07 ไม่ได้เทรนใหม่: ถ้า c03 หรือ c04 มีข้อบกพร่อง c07 รับมาด้วย ข้อดีคือคะแนน public ของ c07 เทียบกับสองตัวนั้นได้ตรง
- ตารางของ c07 ใช้สมาชิกเครือข่ายงบย่อ จึงประเมินประโยชน์ของ ensemble บน variant ที่ไม่เคยเห็นต่ำกว่าที่สมาชิกงบเต็มน่าจะให้ ส่วนตารางของ c08 ใช้โมเดล 1 seed
- ประโยชน์ของการเฉลี่ยบน validation เล็ก (c08 เพิ่ม 0.002 จาก seed เดี่ยว; c07 เพิ่ม 0.005 จากสมาชิกที่ดีกว่า) และการตรวจเสริมบอกว่าเมื่อการเติมไม่มีความต่างภายในหน้าต่าง ensemble ก็ล้มเหมือนสมาชิก
- การเทรนใส่ seed ทุกจุด แต่ไม่รับประกันว่าได้ weights เดิมทุกบิตข้ามเครื่องหรือข้ามจำนวน thread ส่วน inference รับประกันได้และ `checks repro` ตรวจไว้
- เงื่อนไขของการตรวจเสริมเป็นการดัดแปลงที่เราเลือกเอง ขนาด 1, 3, 6 dB ไม่ได้มาจากการวัดข้อมูลจริง

## Not done / out of scope — ยังไม่ได้ทำหรือนอกขอบเขต

- ไม่ได้อัปโหลด (ผู้ใช้ทำที่ H2) และไม่ได้เลือก final
- ไม่ได้สร้างหรือแก้ variant ไม่ได้เพิ่ม feature และไม่ได้เทรนเครือข่ายใหม่
- ไม่ได้ทำ ensemble ที่รวม seed ของเครือข่าย (seed ละราว 32 นาที) หรือ ensemble ข้าม variant (ไม่ดีกว่าตัวเดี่ยวบน validation)
- ไม่ได้ใช้งบคำนวณที่เหลือราว 3.8 ชั่วโมง เพราะหลักฐานของรอบไม่ชี้ไปที่การทดลองใดที่คาดว่าจะเปลี่ยนผล
- ไม่ได้เปิด อ่าน หรือคำนวณสถิติใดจากค่าในไฟล์ที่ใช้ให้คะแนน ค่าในไฟล์ถูกอ่านเฉพาะผ่าน `vnoise.predict` (ตอนเขียน card และตอน repro)
- ไม่ได้แก้แผน: ข้อค้นพบอยู่ใต้ `plan_changes`

## Suggested first step for the next stage — ก้าวแรกที่แนะนำ

1. **S2.5 start check:** รัน `./run python -m vnoise.checks candidates` และ `./run pytest -q` เพิ่มบรรทัด "S2.4 script gate" ใน ledger แล้วอ่านบรรทัด H2 ของ `c00-constant`, c07 และ c08
2. **อ่านคะแนนตาม gate report ของรอบนี้**
   - `c00-constant` ควรได้ 0.753867825: ถ้าไม่ตรงให้รายงานก่อนทำอย่างอื่น เพราะกฎของ D-104 อ้างตัวเลขนี้
   - ถ้า c07 หรือ c08 สูงกว่า c04 (0.6866) เกินราว 0.01: ขยาย ensemble ภายในนิยามของ D-033 (seed เพิ่ม) ตาม D-002
   - ถ้าทั้งสองยังไม่เกินราว 0.70 กับ AUC ราว 0.5: ไม่ต้องมี candidate ใหม่ ให้รายงานสถานะ D-104 (มีโมเดลกี่ตัวที่สูงกว่า 0.753867825 และโควตาของวันที่ 13 ต้องกันไว้ให้ `c00-constant` หรือไม่) แล้วจบรอบ
3. **ถ้าผู้ใช้กับ planner แก้แผนตาม `plan_changes`:** ทำตาม prompt ฉบับใหม่ ไม่ใช่ข้อ 2
4. **W1:** ใช้ตาราง public เทียบ validation, ตาราง leave-one-variant-out และการตรวจเสริมเป็น control และข้อจำกัดของ write-up (F-34, F-35, F-38)
