---
stage: S2.1-model-r1
self_checks: PASS     # ผลของ check ที่ session นี้รันเอง (ผลลัพธ์จริงอยู่ใต้ Delivered); คำตัดสินของ gate อยู่ใน ledger และ chain/gates/ ไม่ใช่ที่นี่
checkpoint: s2.1-done-1   # tag ที่ session นี้ใส่บน commit ที่มี handoff นี้
artifacts:
  - {path: "src/vnoise/features.py", what: "การแปลงคงที่รายหน้าต่าง: 199 feature ของ GBDT, input 5 ช่องของ NN, น้ำหนักพลังงานราย cell, สัดส่วนที่เติมราย cell", verified_by: "./run pytest tests/test_features.py -q → 9 passed"}
  - {path: "src/vnoise/models/nn.py, src/vnoise/models/gbdt.py", what: "TF-Mixer พร้อม mask (share = Σ f̂·w) และ HistGradientBoosting", verified_by: "./run pytest tests/test_models.py -q → 6 passed"}
  - {path: "src/vnoise/train.py, src/vnoise/train_report.py", what: "การเทรน (ข้อมูลสดจาก simulator), การประเมินบน 12 ชุดที่ตรึง, กฎเลือกคู่, card, รายงานรอบ", verified_by: "./run pytest tests/test_train.py -q → 12 passed"}
  - {path: "src/vnoise/predict.py", what: "inference บน CPU ผ่าน vnoise.infer.load_test เท่านั้น", verified_by: "./run pytest tests/test_predict.py -q → 5 passed"}
  - {path: "src/vnoise/checks/candidates.py, src/vnoise/checks/repro.py", what: "check C4, C5 และการสร้างซ้ำ (C2)", verified_by: "./run pytest tests/test_repro.py tests/test_checks_candidates.py -q → 6 + 13 passed; ./run python -m vnoise.checks candidates repro → PASS"}
  - {path: "configs/models/gbdt-hgb.yaml, configs/models/nn-tfmixer.yaml", what: "hyperparameter ที่ประกาศ (D-020)", verified_by: "checks candidates: ไม่มีการอ่าน ledger"}
  - {path: "candidates/c01-nn-v6mix/", what: "submission.csv และ card.yaml ของ candidate อันดับ 1", verified_by: "submit validate → PASS; checks.repro c01-nn-v6mix → largest difference 0"}
  - {path: "candidates/c02-nn-v4prior/", what: "submission.csv และ card.yaml ของ candidate อันดับ 2", verified_by: "submit validate → PASS; checks.repro c02-nn-v4prior → largest difference 0"}
  - {path: "artifacts/c01-nn-v6mix/, artifacts/c02-nn-v4prior/", what: "weights, run.json, train.log, MANIFEST.sha256 (อยู่นอก git)", verified_by: "checks candidates: SHA-256 ของ weights ตรง card"}
  - {path: "reports/s2_r1.md", what: "ตาราง validation ข้าม variant พร้อม CI ของทุกโมเดลที่ลอง (10 ตัว) และ baseline", verified_by: "C6 ของทั้งสอง candidate: PASS (12/12 sets) ในรายงาน"}
  - {path: "chain/gates/02-model-r1-report.md", what: "gate report ของ H2", verified_by: "นับ candidate 2 ตัว, สถานะ H1"}
decisions: [D-020, D-021, D-022]
assumptions:
  - "คะแนน validation ทุกตัวมาจาก simulator ของ S1 ซึ่งค่า prior เป็นการตีความ (handoff 01) คะแนนจริงบน Zindi อาจต่างได้มาก"
  - "C6 อ่านว่า 1 − RMSE ของ twin ในแต่ละชุดสูงกว่าทั้ง baseline constant และ physics ครบ 12 ชุด (D-020 ข้อ 6)"
  - "weights ที่อัปโหลดเทรนบน split all จึงไม่มีคะแนน validation ของตัวเอง; ใช้คะแนนของ twin (สูตรและ seed เดียวกันบน split train) ตามที่ผู้ใช้เลือก"
open_issues: []
plan_changes: []
external_content: none
---
# Handoff S2.1-model-r1 → S2.2 (และ W1)

รอบนี้สร้าง pipeline การเทรนทั้งชุด (feature, สองตระกูลโมเดล, การเทรนด้วยข้อมูลสดจาก simulator, inference, card, รายงาน และ check ของ candidate) เทรนและประเมิน 10 โมเดลบนชุด validation 12 ชุดที่ตรึงไว้ แล้วเสนอ candidate 2 ตัวที่เป็นเครือข่ายตระกูลเดียวกัน ต่างกันเฉพาะ variant: `c01-nn-v6mix` (variant รวม) และ `c02-nn-v4prior` (variant ที่ทำนายต่างจาก variant รวมมากที่สุด) ทั้งสองเทรนใหม่บน split `all` หลังมีคะแนน validation ของ twin ตามที่ผู้ใช้เลือก

คำนำหน้าคำสั่ง: รันจาก root ของ repo ด้วย `./run <คำสั่ง>` (= `uv run --locked`)

## Delivered — สิ่งที่ส่งมอบ

### Start check (รอบที่ 1)

| ข้อ | คำสั่งหรือสิ่งที่อ่าน | ผล |
|---|---|---|
| 1 | บรรทัด "S1 review: PASS" ใน `chain/LEDGER.md` | มี: `S1 review: PASS 2026-12-08 (reviewer; chain/gates/01-sim-review-1.md)` |
| 2 | `./run pytest -q` | `307 passed in 20.27s` (`scratch/s2r1/start_pytest.txt`) |
| 3 | บรรทัด H2 ใน ledger | ไม่มี จึงยังไม่มี candidate ใดอัปโหลด (รวม `c00-constant`) |
| 4 | โควตา ณ 2026-12-08 12:06 UTC | เหลือ 12 = 2 (8 ธ.ค. UTC) + 2 × 4 (9–12 ธ.ค.) + 2 (13 ธ.ค. ถึง 11:30 UTC) |

### อุปกรณ์ (กฎที่ประกาศในแผน: ใช้ MPS ถ้าเร็วกว่า CPU ≥ 1.2 เท่า; ขนาด M ถ้า ≥ 4,000 หน้าต่างต่อวินาที)

| ขนาด | CPU 6 thread | CPU 8 thread | CPU 10 thread | MPS batch 512 | MPS batch 2048 |
|---|---|---|---|---|---|
| S (37,218 weights) | 1,471 | 1,555 | 1,653 | 1,740 | 1,794 |
| M (149,394 weights) | 290 | — | — | 559 | — |

MPS เร็วกว่า CPU 8 thread เพียง 1.12 เท่า จึงใช้ CPU ใน sandbox ขนาด S (ไฟล์ `scratch/s2r1/bench_*.txt`); simulator พร้อม input ของ NN ได้ 8,100 หน้าต่างต่อวินาทีต่อ process

### โมเดลที่เทรนทั้งหมด (split `train`, seed 1; ตารางเต็มพร้อม CI ใน `reports/s2_r1.md`)

| run | ตระกูล | variant | หน้าต่างที่ใช้เทรน | เวลา | 1 − RMSE เฉลี่ย 12 ชุด |
|---|---|---|---|---|---|
| gbdt-v6-mix-train-s1 | gbdt-hgb | v6-mix | 300,000 | 98 วินาที | 0.8999 |
| gbdt-v1-base-train-s1 | gbdt-hgb | v1-base | 300,000 | 95 วินาที | 0.8849 |
| gbdt-v2-trajectory-train-s1 | gbdt-hgb | v2-trajectory | 300,000 | 89 วินาที | 0.8922 |
| gbdt-v3-channel-train-s1 | gbdt-hgb | v3-channel | 300,000 | 92 วินาที | 0.8822 |
| gbdt-v4-prior-train-s1 | gbdt-hgb | v4-prior | 300,000 | 87 วินาที | 0.8755 |
| gbdt-v5-data-train-s1 | gbdt-hgb | v5-data | 300,000 | 102 วินาที | 0.8818 |
| smoke-gbdt | gbdt (30 ต้น, ทดสอบ pipeline ก่อน commit โค้ด) | v1-base | 4,000 | 12 วินาที | 0.7944 |
| nn-pilot-v6-mix-train-s1 | nn-tfmixer (pilot 600 step) | v6-mix | 307,200 | 4 นาที | 0.8940 |
| **nn-v6-mix-train-s1** (twin ของ c01) | nn-tfmixer | v6-mix | 2,560,000 | 36 นาที | **0.9274** |
| **nn-v4-prior-train-s1** (twin ของ c02) | nn-tfmixer | v4-prior | 2,560,000 | 33 นาที | **0.8966** |
| baseline constant / physics (S1) | — | — | — | — | 0.6562 / 0.6379 |

นอกจากนี้มีสอง run ที่ไม่ได้โมเดล: GBDT v6-mix รอบแรกถูกหยุดหลัง 2 นาทีเพราะ feature ช้าเกินไป (แก้ด้วย quantile แบบเวกเตอร์ที่ commit e8b9ca0 แล้วเทรนใหม่) และ pilot NN ครั้งแรกล้มตอนเริ่มเพราะ sandbox ปฏิเสธ process pool (แก้ที่ commit ac39ad6); log อยู่ที่ `scratch/s2r1/logs/*-stopped-*.log` และ `nn_pilot-failed-processpool.log`

กฎเลือกคู่ (D-020): RMS ของผลต่างของการทำนายเทียบ GBDT v6-mix: v4-prior 0.0963, v3-channel 0.0902, v1-base 0.0856, v5-data 0.0839, v2-trajectory 0.0550 ทุกตัวผ่าน C6 จึงได้ v4-prior; ตระกูล: NN v6-mix 0.9274 > GBDT v6-mix 0.8999 จึงได้ NN

งบคำนวณที่ใช้: GBDT 10 นาที (+ 2 นาทีที่หยุดกลางคัน), pilot 4 นาที, twin 69 นาที, ตัวสุดท้าย 65 นาที (31 และ 34 นาที), ประเมินผลรวมราว 3 นาที รวมราว 2.5 ชั่วโมง (เพดาน 4 ชั่วโมง; ครั้งที่นานที่สุด 36 นาที ไม่เกิน 60 นาที)

### Candidate ที่เสนอ (เทรนบน split `all` หลัง validation, seed 1)

| cid | decision | variant | twin (split train) | 1 − RMSE เฉลี่ย 12 ชุดของ twin | v6-mix period / station ของ twin | weights (SHA-256) | submission (SHA-256) |
|---|---|---|---|---|---|---|---|
| `c01-nn-v6mix` | D-021 (commit e0eb918) | v6-mix | `scratch/s2r1/runs/nn-v6-mix-train-s1` | 0.9274 | 0.9361 / 0.9093 | `artifacts/c01-nn-v6mix/model.pt` (724eaa8b…) | 048ae1da…65d2 |
| `c02-nn-v4prior` | D-022 (commit 63f1e6e) | v4-prior | `scratch/s2r1/runs/nn-v4-prior-train-s1` | 0.8966 | 0.8921 / 0.8524 | `artifacts/c02-nn-v4prior/model.pt` (0fa35720…) | 6a174245…f92b |

twin ของ c02 ต่ำกว่า twin ของ c01 ใน 10 จาก 12 ชุด และสูงกว่าเฉพาะสองชุดของ v4-prior (+0.002 period, +0.008 station); c02 จึงเป็นตัวเพื่อข้อมูลตามกฎเลือกคู่ ไม่ใช่ตัวที่ดีที่สุดตาม validation (คำใน D-022 ที่ว่าต่ำกว่า 'บนชุดของ v2, v3 และ v6' ไม่ครบ)

Smoke check ของตัวสุดท้าย (ประเมินบนชุดที่ตรึงซึ่งตัว `all` เห็นพื้นหลังและ hull แล้ว จึงไม่ใช่คะแนน validation และห้ามวางเทียบกับคะแนน validation): c01 0.9549 และ c02 0.9298 ซึ่งไม่ต่ำกว่า twin ของตัวเอง แสดงเพียงว่าการเทรนบน `all` ทำงานปกติ

เวลาเทรนตัวสุดท้าย 1,873 และ 2,047 วินาทีบน CPU (peak memory 4.1 และ 4.0 GB); inference 2.9 และ 1.8 วินาที (peak 0.54 GB); ขนาดโมเดล 172,403 ไบต์ (37,218 weights) ตัวเลขเหล่านี้อยู่ใน card ด้วยเพื่อใช้ตอบ code review (F-22)

ลำดับ commit ที่ C4 ตรวจ: D-020 (bf93366) → D-021 (e0eb918) → เทรน c01 ที่ e0eb918 → card c01 (759fcf4); D-022 (63f1e6e) → เทรน c02 ที่ 63f1e6e → card c02 (8e3e63d)

### เกณฑ์ C1 ถึง C8: คำสั่งที่รันและผลลัพธ์จริง (บน branch `chain/S2.1` ก่อน merge, `scratch/s2r1/verify.txt`; ผลบน main หลัง merge อยู่ท้ายบล็อก)

```
C1  $ ./run python -m vnoise.submit validate candidates/c01-nn-v6mix/submission.csv
    PASS candidates/c01-nn-v6mix/submission.csv rows=1500 sha256=048ae1da90633fef0aa61d31acdc68ff635bdc95a98d2fdcb5d86b56002865d2
    $ ./run python -m vnoise.submit validate candidates/c02-nn-v4prior/submission.csv
    PASS candidates/c02-nn-v4prior/submission.csv rows=1500 sha256=6a1742454ed96cfa04d6cb09002b5188ec45ea5484ef4ad8ec3274c67723f92b
C2  $ ./run python -m vnoise.checks repro
    PASS c01-nn-v6mix: 1500 rows, largest difference 0 (tolerance 1e-06)
    PASS c02-nn-v4prior: 1500 rows, largest difference 0 (tolerance 1e-06)
    [PASS] repro
    $ ./run python -m vnoise.checks.repro c01-nn-v6mix   → PASS … largest difference 0
    $ ./run python -m vnoise.checks.repro c02-nn-v4prior → PASS … largest difference 0
C3  $ ./run pytest tests/test_firewall.py -q           → 11 passed
C4  $ ./run python -m vnoise.checks candidates
    PASS c00-constant: stage S0 constant candidate (no model; exempt, D-020)
    PASS c01-nn-v6mix: variants ['v6-mix'], decision D-021, family nn-tfmixer
    PASS c02-nn-v4prior: variants ['v4-prior'], decision D-022, family nn-tfmixer
C5  (check เดียวกัน) ledger reads in code (src/), configuration (configs/) and cards: none
    calibration_split ของทั้งสอง card ขึ้นต้นด้วย data/processed/val
    cards checked: 3 / [PASS] candidates
C6  reports/s2_r1.md: "C6 for c01-nn-v6mix: PASS (12/12 sets)", "C6 for c02-nn-v4prior: PASS (12/12 sets)"
C7  $ ./run python -m vnoise.checks deps                → exit 0
    uv lock --check: exit 0; installed distributions: 32, all in uv.lock at the locked version
    denied packages (AutoML, paid-service or API clients): none
C8  gate report เสนอ 2 ตัว (เพดาน 2) และระบุสถานะ H1 (โพสต์แล้ว 2026-12-08)
ทั้งหมด $ ./run pytest -q → 358 passed;  $ ./run python -m vnoise.checks all → [PASS] candidates, deps, firewall, repro, s0, s1
ไฟล์ที่ต้องคงไว้ $ git diff --stat 692c96b -- SPEC.md chain/FACTS.md src/vnoise/{reference,io,infer,submit,sim,splits,eval,baselines}* configs/variants data/processed/val candidates/c00-constant src/vnoise/checks/{__init__,__main__,deps,firewall,s0,s1}.py → (ว่าง)
```

หลัง merge เข้า `main` (commit e882c5e): `./run pytest -q` → `358 passed`; `./run python -m vnoise.checks all` → `[PASS]` candidates, deps, firewall, repro (c01 และ c02 largest difference 0), s0, s1 (`scratch/s2r1/verify_main.txt`)

### การตรวจอิสระ

ผู้ตรวจหนึ่งตัว (subagent Opus 5.5 อ่านอย่างเดียว ตามที่ prompt อนุญาตไม่เกิน 2 ตัว) ตรวจทั้งสอง candidate คนละรอบ ด้วยการตรวจ 7 ข้อ (validator, การสร้างซ้ำ, firewall และ deps, ลำดับ commit, card เทียบ run.json และ twin, การค้นตัวอ่านของไฟล์ test และ ledger, การอ่าน `predict.py`) ผ่านทุกข้อ และคำนวณซ้ำจาก weights ได้ตรงทุกค่า: คะแนนของ twin ทั้งสอง, การทำนายของ GBDT ทั้ง 6 ตัว, baseline และกฎเลือกคู่ (ซึ่งบันทึกไว้ก่อน NN twin ตัวแรกเริ่ม) ข้อเสนอจากการตรวจ c01 สองข้อแก้แล้วที่ commit 3efb707 (สแกน ledger ทั้ง `src/` และ `configs/`; card ระบุ split จาก run.json) รายงานเต็มที่ `scratch/s2r1/independent_check.md`

## Facts the next stage can rely on — ข้อเท็จจริงที่ stage ถัดไปใช้ได้

```sh
./run python -m vnoise.train fit --config configs/models/nn-tfmixer.yaml --variant v6-mix --split train --seed 1 --out scratch/<round>/runs/<run>
./run python -m vnoise.train evaluate scratch/<round>/runs/<run>        # 12 ชุดที่ตรึง → scores.csv, by_station.csv, val_predictions.npz
./run python -m vnoise.train fit ... --split all --cid <cid>             # เวอร์ชันสุดท้าย: ปฏิเสธถ้า DECISIONS ที่ HEAD ไม่ระบุ `<cid>` หรือมีการแก้ค้าง
./run python -m vnoise.train card <cid> --twin scratch/<round>/runs/<twin>   # เขียน submission ผ่าน vnoise.predict แล้วเขียน card.yaml
./run python -m vnoise.train report --round <n> --runs ... --baselines scratch/s2r1/baselines.csv --out reports/s2_r<n>.md
./run python -m vnoise.predict <cid>                                     # inference อย่างเดียว (CPU, 1 thread, batch 256)
./run python -m vnoise.checks candidates repro                           # gate ของรอบ (C1, C2, C4, C5)
./run python -m vnoise.checks.repro <cid>                                # สร้างซ้ำทีละ candidate
```
- โฟลเดอร์ run (`scratch/s2r1/runs/<run>/`) มี `run.json` (config ทั้งก้อน, SHA-256 ของ config และ variant, commit, เวลา, อุปกรณ์, peak memory), weights, `train.log`, `MANIFEST.sha256` และหลัง evaluate มี `scores.csv`, `by_station.csv`, `val_predictions.npz`
- baseline ของ S1 ที่คำนวณซ้ำอยู่ที่ `scratch/s2r1/baselines.csv` (ตรงกับ `reports/s1_baselines.md` ทุกค่า)
- NN ขนาด S บน CPU 8 thread เทรนได้ราว 1,200 หน้าต่างต่อวินาที: 5,000 step ใช้ราว 36 นาที ส่วน GBDT 300,000 หน้าต่างใช้ราว 1.6 นาที
- `vnoise.features.window_features` คำนวณ 50,000 หน้าต่างใน 2.5 วินาที (quantile แบบเวกเตอร์ ให้ค่าเดียวกับ `np.nanquantile`)
- ใน sandbox ของเครื่องนี้ `ProcessPoolExecutor` ใช้ไม่ได้ (`os.sysconf` ถูกปฏิเสธ) และ MPS ใช้ไม่ได้; ตัวสร้างข้อมูลจึงเป็น thread

## Caveats and limitations — ข้อควรระวังและข้อจำกัด
- คะแนน validation ทุกตัวมาจาก simulator ของ S1 ที่ค่า prior เป็นการตีความ (handoff 01) คะแนน public อาจต่างได้มาก และคะแนนของ weights ที่อัปโหลด (เทรนบน `all`) เป็นของ twin บน `train` ไม่ใช่ของ weights ตัวนั้นเอง; การประเมินตัว `all` บนชุดที่ตรึงเป็น smoke check เท่านั้น เพราะตัว `all` เห็นพื้นหลังและ hull ของชุดเหล่านั้นแล้ว
- ทุกโมเดลได้คะแนนบนชุด `station` ต่ำกว่าชุด `period` ราว 0.02–0.05 (พื้นหลังจากสถานีที่ไม่เคยเห็น) ซึ่งน่าจะใกล้สภาพของชุดที่ซ่อนอยู่มากกว่า (F-09); ช่วง CI ของชุด station กว้างเพราะมีสถานีที่กันไว้เพียง 3 แห่งและไม่กี่วัน (D-019)
- GBDT ทุกตัวใช้ครบ 1,000 ต้นโดย early stopping ไม่หยุด จึงอาจยังเทรนได้อีก; NN ก็ยังดีขึ้นจนถึง step 5,000 (monitor ของ twin v6-mix: period 0.9394, station 0.9129) การเพิ่ม step, seed หรือ ensemble ต้องประกาศเป็นนิยามใหม่ใน DECISIONS ก่อนเทรน
- การเทรนใส่ seed ทุกจุด แต่ไม่รับประกันว่าได้ weights เดิมทุกบิตข้ามเครื่องหรือข้ามจำนวน thread; inference รับประกัน (CPU, 1 thread, batch 256) และ `checks repro` ตรวจ
- Runner ของ S0 ส่งอาร์กิวเมนต์ให้ check ไม่ได้: คำสั่ง `./run python -m vnoise.checks repro <cid>` ใน prompt ใช้ไม่ได้ จึงใช้ `./run python -m vnoise.checks repro` (ทุก candidate ของ S2) และ `./run python -m vnoise.checks.repro <cid>` ตามที่ผู้ใช้เลือก (D-020 ข้อ 10)
- ห้ามมีบรรทัดว่างคั่นระหว่างบรรทัดสุดท้ายของ D-019 กับหัว D-020: parser ของ check `s1` นับบรรทัดว่างเป็นส่วนของรายการก่อนหน้า แล้วรายงานว่า D-019 ถูกแก้หลังตรึง (เกิดขึ้นครั้งหนึ่งในรอบนี้ แก้ที่ commit aa3febb); รายการใหม่ต่อท้าย D-022 คั่นด้วยบรรทัดว่างได้ตามปกติ
- `checks candidates` และ `checks repro` อ่านไฟล์ test ผ่าน `vnoise.predict` (inference) ทุกครั้งที่รัน รวมถึงใน `./run pytest -q` (test `test_check_passes_on_this_repository`) และต้องมี `artifacts/<cid>/` อยู่ในเครื่อง
- จำนวน thread ของ torch ที่ใช้เทรนคือ 8 และตัวสร้างข้อมูลเป็น thread ไม่ใช่ process (D-021); งานหนักรันทีละงาน
- คำอธิบายใน D-022 ที่ว่า twin ของ c02 ต่ำกว่า c01 'บนชุดของ v2, v3 และ v6' ไม่ครบ: ที่ถูกคือต่ำกว่าใน 10 จาก 12 ชุด ไม่ได้แก้ D-022 เพราะ card อ้างถึงแล้วและเรื่องนี้ไม่เปลี่ยนการเลือก (กฎเลือกคู่ไม่ได้ใช้คะแนนของ twin)
- คะแนน smoke ของตัว `all` สูงกว่าคะแนน validation เสมอเพราะเห็นข้อมูลของชุดที่ตรึงแล้ว ห้ามใช้เปรียบเทียบหรือเลือก candidate

## Not done / out of scope — ยังไม่ได้ทำหรือนอกขอบเขต

- ไม่ได้ทำ ensemble, blend ระหว่างตระกูล, seed เพิ่ม หรือค้นหา hyperparameter (ไม่ได้ประกาศใน D-020; รอบถัดไปทำได้หลังประกาศใน DECISIONS)
- ไม่ได้เทรน NN บน v1, v2, v3 หรือ v5 จึงมีตารางข้าม variant ครบเฉพาะ GBDT
- ไม่ได้ตรวจว่าการเทรนซ้ำได้ weights เดิมทุกบิต (ตรวจเฉพาะ inference); ไม่ได้ตรวจบนเครื่องอื่น
- ไม่ได้วิเคราะห์ข้อมูลจริงสำหรับ write-up (งานของ W1)
- ไม่ได้เปิด อ่าน หรือคำนวณสถิติใดจากค่าใน Test.csv: ค่าในไฟล์ถูกอ่านเฉพาะผ่าน `vnoise.predict` เพื่อทำ submission และสร้างซ้ำ

## Suggested first step for the next stage — ก้าวแรกที่แนะนำ

1. S2.2: start check ข้อ 1 คือรัน `./run python -m vnoise.checks candidates` (ซึ่งสร้าง submission ของ c01 และ c02 ซ้ำด้วย) และ `./run pytest -q` แล้วเพิ่มบรรทัดคำตัดสินของ S2.1 ใต้ "Gate verdicts and approvals"
2. อ่านบรรทัด H2 ของ c01 และ c02 แล้วใช้ตาม D-002 เท่านั้น: ถ้า c01 ≥ c02 ให้ขยายผลนิยามของ c01 (เช่น seed เพิ่มหรือ ensemble ของ seed ใน nn-tfmixer บน v6-mix) ถ้า c02 > c01 ชัดเจน ให้เน้น v4-prior; ทุกนิยามใหม่ต้องเขียนใน DECISIONS และ commit ก่อนเทรนตัวสุดท้าย
3. ใช้ตัวเลขอ้างอิงของ C6 รอบที่ 2: twin ของ c01 บน v6-mix/period 0.9361 (ครึ่งความกว้าง CI 0.0143) และ v6-mix/station 0.9093 (ครึ่งความกว้าง 0.0139)
4. W1 เปิดได้ตามแผนหลัง S2.2; นิยาม candidate ที่ดีที่สุดบนชุด variant รวมของรอบนี้คือ D-021 (`c01-nn-v6mix`)
