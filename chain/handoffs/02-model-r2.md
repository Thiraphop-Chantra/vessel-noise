---
stage: S2.2-model-r2
self_checks: PASS     # ผลของ check ที่ session นี้รันเอง (ผลลัพธ์จริงอยู่ใต้ Delivered); คำตัดสินของ gate อยู่ใน ledger และ chain/gates/ ไม่ใช่ที่นี่
checkpoint: s2.2-done-1   # tag ที่ session นี้ใส่บน commit ที่มี handoff นี้
artifacts:
  - {path: "src/vnoise/features.py", what: "feature ของต้นไม้แบบสัมพัทธ์ 144 ตัว (relative_window_features) และ input ของเครือข่ายแบบสัมพัทธ์กับ band 4 ช่อง (nn_inputs_band_relative) พร้อมชื่อเรียกที่ config และ weights ใช้", verified_by: "./run pytest tests/test_features_relative.py -q → 8 passed"}
  - {path: "src/vnoise/train.py, src/vnoise/predict.py", what: "config ระบุชนิด input (inputs) หรือชุด feature (features); run.json และไฟล์ weights เก็บไว้; inference อ่านกลับแบบเดียวกัน; โมเดลที่ไม่ระบุใช้แบบมาตรฐาน", verified_by: "./run pytest tests/test_predict_designs.py -q → 7 passed; checks repro: c01 และ c02 ต่าง 0"}
  - {path: "src/vnoise/train_stress.py", what: "ชุด stress 8 เงื่อนไขบนชุด v6-mix ที่ตรึง (target คำนวณใหม่จากส่วนประกอบ), baseline และกฎเลือก candidate ของ D-023", verified_by: "./run pytest tests/test_train_stress.py -q → 16 passed"}
  - {path: "src/vnoise/train_report.py", what: "ส่วน stress, กฎเลือก และ C6 ส่วนที่สองในรายงานรอบ", verified_by: "./run pytest tests/test_train_report_r2.py -q → 2 passed"}
  - {path: "configs/models/nn-tfmixer-rel.yaml, configs/models/gbdt-hgb-rel.yaml", what: "สูตรใหม่สองตัวของ D-023 (ต่างจากรอบแรกเฉพาะ input หรือ feature)", verified_by: "checks candidates: ไม่มีการอ่าน ledger"}
  - {path: "candidates/c03-nnrel-v6mix/", what: "submission.csv และ card.yaml ของ candidate ลำดับ 1", verified_by: "submit validate → PASS; checks.repro c03-nnrel-v6mix → largest difference 0"}
  - {path: "candidates/c04-gbdt-v6mix/", what: "submission.csv และ card.yaml ของ candidate ลำดับ 2", verified_by: "submit validate → PASS; checks.repro c04-gbdt-v6mix → largest difference 0"}
  - {path: "artifacts/c03-nnrel-v6mix/, artifacts/c04-gbdt-v6mix/", what: "weights, run.json, train.log, MANIFEST.sha256 (อยู่นอก git)", verified_by: "checks candidates: SHA-256 ของ weights ตรง card"}
  - {path: "reports/s2_r2.md", what: "ตาราง validation ข้าม variant พร้อม CI ของทุกโมเดลที่ลองและโมเดลอ้างอิง, ตาราง stress, กฎเลือก, C6 ทั้งสองส่วน", verified_by: "อ่านเทียบกับ scores.csv และ stress.csv ของแต่ละ run"}
  - {path: "chain/gates/02-model-r2-report.md", what: "gate report ของ H2", verified_by: "นับ candidate 2 ตัว, สถานะ H1"}
decisions: [D-023, D-024, D-025]
assumptions:
  - "คะแนน validation และ stress ทุกตัวมาจาก simulator ของ S1 คะแนน public อาจต่างได้มากเหมือนรอบแรก"
  - "ขนาดของเงื่อนไข stress เป็นการตีความ FACTS และ reports/sa_profile.md ไม่ได้บอกว่าชุดที่ซ่อนอยู่เป็นแบบนั้นจริง"
  - "C6 ส่วนที่สองอ่านเทียบ twin ของ c01 (ตัวที่ดีที่สุดบน validation ของรอบก่อน) และทั้งสองตัวใช้ข้อยกเว้นตาม D-002"
open_issues:
  - {issue: "ถ้า c03 และ c04 ยังได้ public ราว 0.65 และ AUC ราว 0.5 เท่า c01 แปลว่าการแก้ฝั่งโมเดลไม่พอ และ variant ที่ตรึงไว้น่าจะไม่ครอบวิธีสร้างชุดที่ซ่อนอยู่: ทางต่อไปคือ plan change ใน Claude chat (variant ใหม่ต้องมีเหตุผลจาก FACTS หรือฟิสิกส์ ไม่ใช่จากคะแนน public, D-002 และ F-24)", severity: high, owner_stage: "ผู้ใช้"}
  - {issue: "input แบบสัมพัทธ์อ่อนที่สุดเมื่อเหลือนาทีน้อย (0.806) และเมื่อพื้นหลังกระโดดกลางหน้าต่าง (0.824) เพราะค่าต่ำสุดและมัธยฐานของ band ไม่แทนพื้นหลังในกรณีนั้น", severity: low, owner_stage: S2}
plan_changes: []
external_content: none
---
# Handoff S2.2-model-r2 → S2.3 (และ W1)

**ผลสำคัญ:** การทดสอบความทนบน validation ของเราไม่อธิบายคะแนน public ที่ต่ำของรอบแรก
- วิธีทดสอบ: ชุด stress 8 แบบบนชุด v6-mix ที่ตรึงไว้
- ผล: twin ของ c01 ยังได้อย่างน้อย 0.79 และ AUC ไม่ต่ำกว่า 0.94 ทุกเงื่อนไข แต่ public ได้ 0.650 กับ AUC 0.506
- ความต่างของชุดที่ซ่อนอยู่จึงน่าจะอยู่ที่วิธีสร้างการเติมหรือพื้นหลัง ซึ่ง variant ที่ตรึงไว้อาจไม่ครอบ

**ทำอะไรในรอบนี้:** variant ตรึงแล้ว จึงลองแก้ฝั่งโมเดลสองแกนตามตาราง 2 × 2 (ตระกูลโมเดล × ชนิด input) แล้วเลือกด้วยกฎ D-023
- `c03-nnrel-v6mix`: เครือข่ายเดิมบนข้อมูลเดิม แต่ input สัมพัทธ์กับ band ของตัวเอง
- `c04-gbdt-v6mix`: ต้นไม้ GBDT บน v6-mix
- คะแนน public ของสองตัวนี้จะบอกว่าการแก้ฝั่งโมเดลพอหรือไม่ ถ้าไม่พอ ต้องทำ plan change ใน Claude chat

คำนำหน้าคำสั่ง: รันจาก root ของ repo ด้วย `./run <คำสั่ง>` (= `uv run --locked`)

## Delivered — สิ่งที่ส่งมอบ

### Start check (รอบที่ 2)

| ข้อ | คำสั่งหรือสิ่งที่อ่าน | ผล |
|---|---|---|
| 1 | `./run python -m vnoise.checks candidates` (script gate ของรอบแรก) | PASS c00-constant, c01-nn-v6mix, c02-nn-v4prior (submission ของ c01 และ c02 สร้างซ้ำได้) (`scratch/s2r2/start_candidates.txt`) → บันทึก "S2.1 script gate: PASS 2026-12-08" ใน ledger (commit c1d7c15) |
| 2 | `./run pytest -q` | `358 passed` (`scratch/s2r2/start_pytest.txt`) |
| 3 | บรรทัด H2 ใน ledger | c01-nn-v6mix → 0.650029874 (DDAUfY3R); c02-nn-v4prior → 0.653424844 (iPXmp36x); c00-constant ยังไม่อัปโหลด |
| 4 | โควตา ณ 2026-12-08 17:11 UTC | เหลือ 10 = 2 × 4 (9–12 ธ.ค.) + 2 (13 ธ.ค. ถึง 11:30 UTC); วันที่ 8 ธ.ค. UTC ใช้ครบแล้ว |

### วินิจฉัยด้วยชุด stress (ก่อนเทรนตัวใหม่; D-023 ข้อ 7)

ชุด v6-mix/period และ v6-mix/station ที่ตรึงไว้ ถูกแปลงด้วย 8 เงื่อนไขคงที่แล้วคำนวณ target ใหม่จากส่วนประกอบที่เก็บไว้ (`vnoise.train_stress`, seed 20261209, อ่านอย่างเดียว) ค่าในตารางคือค่าเฉลี่ย 1 − RMSE ของสองชุด

| โมเดล | ไม่แปลง | ระดับ +10 | ระดับ −10 | เอียงพื้นหลัง +6 | เอียงพื้นหลัง −6 | 4 band บนหาย | เหลือ 6 นาที | พื้นหลังกระโดด | stress score | AUC ต่ำสุด |
|---|---|---|---|---|---|---|---|---|---|---|
| c03 twin (nn-tfmixer-rel) | 0.898 | 0.898 | 0.898 | 0.875 | 0.908 | 0.869 | 0.806 | 0.824 | 0.8720 | 0.881 |
| c04 twin (gbdt-hgb) | 0.893 | 0.882 | 0.888 | 0.829 | 0.912 | 0.875 | 0.867 | 0.813 | 0.8700 | 0.828 |
| gbdt-hgb-rel (ไม่ได้เลือก) | 0.848 | 0.848 | 0.848 | 0.826 | 0.854 | 0.816 | 0.790 | 0.717 | 0.8185 | 0.692 |
| c01 twin (อ้างอิง) | 0.923 | 0.919 | 0.914 | 0.842 | 0.943 | 0.891 | 0.896 | 0.877 | 0.9006 | 0.938 |
| c02 twin (อ้างอิง) | 0.872 | 0.880 | 0.858 | 0.813 | 0.906 | 0.847 | 0.867 | 0.864 | 0.8634 | 0.912 |
| baseline constant | 0.630 | 0.630 | 0.630 | 0.578 | 0.668 | 0.634 | 0.626 | 0.633 | 0.6286 | 0.500 |
| baseline physics | 0.618 | 0.618 | 0.618 | 0.625 | 0.603 | 0.615 | 0.628 | 0.578 | 0.6129 | 0.573 |

ไม่มีเงื่อนไขใดทำให้โมเดลใดได้ราว 0.65 กับ AUC ราว 0.5 แบบคะแนน public ของรอบแรก (ผลเต็ม: `scratch/s2r2/stress_existing.txt`, `scratch/s2r2/stress_baselines.txt`, `reports/s2_r2.md`)

### โมเดลที่เทรนในรอบนี้ (split `train`, seed 1, v6-mix; ตารางเต็มพร้อม CI ใน `reports/s2_r2.md`)

| run | สูตร | เวลา | 1 − RMSE เฉลี่ย 12 ชุด | stress score |
|---|---|---|---|---|
| `scratch/s2r2/runs/gbdt-rel-v6-mix-train-s1` | gbdt-hgb-rel (144 feature) | 83 วินาที | 0.8650 | 0.8185 |
| `scratch/s2r2/runs/nn-rel-pilot-v6-mix-train-s1` | nn-tfmixer-rel pilot 600 step (loss 0.053 → 0.016 จำนวนจำกัด จึงคง lr) | 209 วินาที | 0.8771 | — |
| `scratch/s2r2/runs/nn-rel-v6-mix-train-s1` (twin ของ c03) | nn-tfmixer-rel 5,000 step | 1,891 วินาที | 0.9118 | 0.8720 |
| อ้างอิงจากรอบแรก `scratch/s2r1/runs/gbdt-v6-mix-train-s1` (twin ของ c04) | gbdt-hgb | 98 วินาที | 0.8999 | 0.8700 |
| อ้างอิงจากรอบแรก `scratch/s2r1/runs/nn-v6-mix-train-s1` (twin ของ c01) | nn-tfmixer | 2,135 วินาที | 0.9274 | 0.9006 |

กฎของ D-023 (`./run python -m vnoise.train_stress select ...`, ผล `scratch/s2r2/selection.txt`): ทั้งสามสูตรที่เลือกได้ผ่าน C6 ส่วนแรกครบ 12 ชุด; ตัวแรก = nn-tfmixer-rel (stress 0.8720); ตัวที่สองจากอีกตระกูล = gbdt-hgb (0.8700); gbdt-hgb-rel (0.8185) ไม่ได้เลือก

งบคำนวณ: ราว 1.2 ชั่วโมง (เพดาน 4 ชั่วโมง; ครั้งที่นานที่สุด 32 นาที)

### Candidate ที่เสนอ (เทรนบน split `all` หลัง validation, seed 1)

| ลำดับ | cid | decision | twin | 1 − RMSE เฉลี่ย 12 ชุดของ twin | v6-mix period / station ของ twin | weights (SHA-256) | submission (SHA-256) | smoke ของตัว `all` |
|---|---|---|---|---|---|---|---|---|
| 1 | `c03-nnrel-v6mix` | D-024 (commit d283bc0) | `scratch/s2r2/runs/nn-rel-v6-mix-train-s1` | 0.9118 | 0.9058 / 0.8912 | `artifacts/c03-nnrel-v6mix/model.pt` (f32c1fe6…e817) | bb4b3360…2889 | 0.9296 |
| 2 | `c04-gbdt-v6mix` | D-025 (commit c1cd00d) | `scratch/s2r1/runs/gbdt-v6-mix-train-s1` | 0.8999 | 0.9009 / 0.8860 | `artifacts/c04-gbdt-v6mix/model.joblib` (cdf7fba5…e712) | 10c40aa1…6d35 | 0.9190 |

- smoke = คะแนนของตัว `all` บนชุดที่ตรึง ซึ่งตัว `all` เห็นพื้นหลังและ hull แล้ว จึงไม่ใช่คะแนน validation ใช้ดูเพียงว่าการเทรนทำงานปกติ (ไม่ต่ำกว่า twin)
- ค่าใช้จ่ายสำหรับ code review (F-22) อยู่ใน card ของแต่ละตัว
  - c03: เทรน 1,839 วินาที, peak memory 4.1 GB, 37,154 weights
  - c04: เทรน 87 วินาที, peak memory 5.2 GB

ลำดับ commit ที่ C4 ตรวจ:
- D-023 (0062a90) → twin ของ c03 (เทรนที่ 0062a90)
- D-024 (d283bc0) → D-025 (c1cd00d) → เทรนตัว `all` ทั้งสองที่ c1cd00d
- card c04 (08b4d1a) → card c03 (0561ef6)

### เกณฑ์ C1 ถึง C8: คำสั่งที่รันและผลลัพธ์จริง

```
C1  $ ./run python -m vnoise.submit validate candidates/c03-nnrel-v6mix/submission.csv
    PASS candidates/c03-nnrel-v6mix/submission.csv rows=1500 sha256=bb4b3360490d941fc8bc571ad54f8571183c5cbbebde439e6ee8203a5c672889
    $ ./run python -m vnoise.submit validate candidates/c04-gbdt-v6mix/submission.csv
    PASS candidates/c04-gbdt-v6mix/submission.csv rows=1500 sha256=10c40aa1d630a71e547d9d31a776f205bd4dab55667698ceb47b0be1cd696d35
C2  $ ./run python -m vnoise.checks repro
    PASS c01-nn-v6mix: 1500 rows, largest difference 0 (tolerance 1e-06)
    PASS c02-nn-v4prior: 1500 rows, largest difference 0 (tolerance 1e-06)
    PASS c03-nnrel-v6mix: 1500 rows, largest difference 0 (tolerance 1e-06)
    PASS c04-gbdt-v6mix: 1500 rows, largest difference 0 (tolerance 1e-06)
    [PASS] repro
    $ ./run python -m vnoise.checks.repro c03-nnrel-v6mix   → PASS … largest difference 0
    $ ./run python -m vnoise.checks.repro c04-gbdt-v6mix    → PASS … largest difference 0
C3  $ ./run pytest tests/test_firewall.py -q                 → 11 passed
C4  $ ./run python -m vnoise.checks candidates
    PASS c00-constant: stage S0 constant candidate (no model; exempt, D-020)
    PASS c01-nn-v6mix: variants ['v6-mix'], decision D-021, family nn-tfmixer
    PASS c02-nn-v4prior: variants ['v4-prior'], decision D-022, family nn-tfmixer
    PASS c03-nnrel-v6mix: variants ['v6-mix'], decision D-024, family nn-tfmixer-rel
    PASS c04-gbdt-v6mix: variants ['v6-mix'], decision D-025, family gbdt-hgb
C5  (check เดียวกัน) ledger reads in code (src/), configuration (configs/) and cards: none
    calibration_split ของทั้งสอง card ขึ้นต้นด้วย data/processed/val; cards checked: 5 / [PASS] candidates
C6  reports/s2_r2.md: "C6 for c03-nnrel-v6mix: PASS (12/12 sets)", "C6 for c04-gbdt-v6mix: PASS (12/12 sets)"
    ส่วนที่สอง: "c03-nnrel-v6mix: FAIL (0/2 sets)", "c04-gbdt-v6mix: FAIL (0/2 sets)" → ข้อยกเว้นตาม D-002 ใน gate report
C7  $ ./run python -m vnoise.checks deps                      → exit 0
    uv lock --check: exit 0; installed distributions: 32, all in uv.lock at the locked version
    denied packages (AutoML, paid-service or API clients): none
C8  gate report เสนอ 2 ตัว (เพดาน 2) และระบุสถานะ H1 (โพสต์แล้ว 2026-12-08)
ทั้งหมดบน branch chain/S2.2 (scratch/s2r2/verify.txt): ./run pytest -q → 390 passed ที่ 8b081ea, 391 passed ที่ d863d13
    ./run python -m vnoise.checks all → [PASS] candidates, deps, firewall, repro, s0, s1; ruff check และ format ผ่าน
ไฟล์ที่ต้องคงไว้ $ git diff --stat main -- SPEC.md chain/FACTS.md src/vnoise/{reference,io,infer,submit,sim,splits,eval,baselines}*
    configs/variants data/processed/val candidates/c00-constant candidates/c01-nn-v6mix candidates/c02-nn-v4prior
    configs/models/nn-tfmixer.yaml configs/models/gbdt-hgb.yaml src/vnoise/checks/{__init__,__main__,deps,firewall,s0,s1}.py → (ว่าง)
```

หลัง merge เข้า `main` (commit 6f9d301): `./run pytest -q` → `391 passed`; `./run python -m vnoise.checks all` → `[PASS]` candidates, deps, firewall, repro (c01 ถึง c04 largest difference 0), s0, s1 (`scratch/s2r2/verify_main.txt`)

### การตรวจอิสระ

ผู้ตรวจหนึ่งตัว (subagent Opus 5.5 อ่านอย่างเดียว ตามที่ prompt อนุญาตไม่เกิน 2 ตัว) ตรวจทั้งสอง candidate 8 ข้อ **ผ่านทุกข้อ** (รายงานเต็มที่ `scratch/s2r2/independent_check.md`)
- สิ่งที่ตรวจ: validator, การสร้างซ้ำ, firewall และ deps, ลำดับ commit, card เทียบ run.json และ twin, กฎเลือกของ D-023, การอ่านโค้ด และการสแกน ledger
- คำนวณซ้ำจาก weights แล้วได้ตรงทุกไบต์: คะแนน 12 ชุดของ twin ทั้งสองตัว และตาราง stress
- ข้อสังเกต 5 ข้อ ไม่มีข้อใดกันงาน
  1. กฎเลือกไม่ตรวจว่า run เทรนบน split `train` → แก้แล้วที่ commit d863d13 พร้อม test ที่ล้มก่อนแก้ ผลการเลือกเท่าเดิม
  2. ลำดับอัปโหลดขึ้นกับส่วนต่างของ stress score เพียง 0.0021 → เขียนใน gate report
  3. C6 ส่วนที่สองไม่ผ่าน → เหตุผลตาม D-002 อยู่ใน gate report
  4. `twin_run` ใน card เก็บเฉพาะชื่อ run → ไม่แก้ เพราะ D-024 และ D-025 ระบุโฟลเดอร์แล้ว
  5. ไฟล์ที่เปลี่ยนระหว่างการตรวจ → เป็นไฟล์ร่าง ไฟล์ log การตรวจ และ cache ของ pytest ของ session นี้เอง

## Facts the next stage can rely on — ข้อเท็จจริงที่ stage ถัดไปใช้ได้

```sh
./run python -m vnoise.train fit --config configs/models/nn-tfmixer-rel.yaml --variant v6-mix --split train --seed 1 --out scratch/<round>/runs/<run>
./run python -m vnoise.train evaluate scratch/<round>/runs/<run>             # 12 ชุดที่ตรึง → scores.csv, by_station.csv, val_predictions.npz
./run python -m vnoise.train_stress evaluate scratch/<round>/runs/<run>      # ชุด stress → stress.csv ในโฟลเดอร์ run
./run python -m vnoise.train_stress baselines --out scratch/<round>/stress_baselines.csv
./run python -m vnoise.train_stress select --runs <run> ... --baselines scratch/s2r1/baselines.csv --save <csv>   # กฎของ D-023
./run python -m vnoise.train report --round <n> --runs ... --baselines scratch/s2r1/baselines.csv \
    --stress-baselines <csv> --selection <csv> --c6-reference <twin> --cids <cid> ... --smoke ... --out reports/s2_r<n>.md
./run python -m vnoise.checks candidates repro ; ./run python -m vnoise.checks.repro <cid>
```
- config ของเครือข่ายระบุ `inputs: band_relative` ได้ และของต้นไม้ระบุ `features: vnoise.features.relative_window_features` ได้ ค่าที่ไม่ระบุคือแบบมาตรฐานของรอบแรก
  - `run.json` และไฟล์ weights เก็บค่านี้ไว้ และ `vnoise.predict` อ่านกลับเอง
  - ถ้าค่าใน weights กับ run.json ขัดกัน หรือคอลัมน์ feature ไม่ตรง จะไม่ยอมทำนาย
- ชุด stress อ่าน `background_db` และ `added` ของชุดที่ตรึงไว้ และไม่เขียนกลับ
  - เงื่อนไข "ไม่แปลง" ให้ค่าเท่ากับ `scores.csv` ของชุด v6-mix ตรงตัว
- `nn-tfmixer-rel` เทรนได้ราว 1,350 หน้าต่างต่อวินาทีบน CPU 8 thread (เร็วกว่า nn-tfmixer ที่ 1,200) จึงใช้เวลา 5,000 step ราว 31 นาที
- `stress.csv` ของรอบแรกถูกเพิ่มไว้ในโฟลเดอร์ run เดิม: `scratch/s2r1/runs/{nn-v6-mix,nn-v4-prior,gbdt-v6-mix}-train-s1/stress.csv`

## Caveats and limitations — ข้อควรระวังและข้อจำกัด
- คะแนน validation และ stress ทุกตัวมาจาก simulator ของ S1 รอบแรกแสดงแล้วว่าคะแนน public ต่างได้มาก
  - stress score สูงกว่าเท่ากับทนต่อความต่างที่เรานึกออกและอ้าง FACTS ได้ ไม่ได้รับประกันว่าใกล้ชุดที่ซ่อนอยู่
- ผลต่างของ stress score ระหว่างตัวแรกกับตัวที่สองเล็ก (0.8720 เทียบ 0.8700) และไม่มีช่วงความเชื่อมั่น
  - กฎใช้ค่าจุดตามที่ประกาศไว้ ลำดับการอัปโหลดจึงไม่ได้บอกว่าตัวแรกดีกว่าชัดเจน
- ทั้งสองตัวไม่ผ่าน C6 ส่วนที่สอง (ต่ำกว่า twin ของ c01 บน v6-mix เกินครึ่งความกว้างของ CI) และใช้ข้อยกเว้นตาม D-002 ที่เขียนใน gate report
- input แบบสัมพัทธ์ไม่เปลี่ยนเมื่อเลื่อนระดับทั้งหน้าต่างหรือคูณค่าคงที่ราย band แต่จะอ่อนลงเมื่อเหลือนาทีน้อยหรือพื้นหลังเปลี่ยนระดับกลางหน้าต่าง
- เหมือนรอบแรก: การเทรนใส่ seed ทุกจุด แต่ไม่รับประกันว่าได้ weights เดิมทุกบิตข้ามเครื่องหรือข้ามจำนวน thread ส่วน inference รับประกันและ `checks repro` ตรวจ
- ห้ามมีบรรทัดว่างระหว่าง D-019 กับ D-020 ใน DECISIONS (check `s1` นับเป็นการแก้ D-019); รายการใหม่ต่อท้าย D-025 คั่นด้วยบรรทัดว่างได้
- คำเตือน joblib "Could not find the number of physical cores" และ `OMP: Warning #179` เกิดจาก sandbox ไม่มีผลต่อผลลัพธ์

## Not done / out of scope — ยังไม่ได้ทำหรือนอกขอบเขต
- ไม่ได้สร้างหรือแก้ variant และไม่มี augmentation ที่เปลี่ยนการกระจายของข้อมูลเทรน (เป็น plan change ตาม D-002)
- ไม่ได้ทำ seed เพิ่ม, ensemble หรือ blend ของสูตรใด
- ไม่ได้ทำชุด stress บน variant อื่นนอกจาก v6-mix
- ไม่ได้เปิด อ่าน หรือคำนวณสถิติใดจากค่าในไฟล์ test รวมถึงการกระจายของผลทำนายบนไฟล์นั้น
  - ค่าในไฟล์ถูกอ่านเฉพาะผ่าน `vnoise.predict` เพื่อทำ submission และสร้างซ้ำ
  - ดูเฉพาะ header และสองแถวแรกของ submission เพื่อตรวจรูปแบบ
- ไม่ได้อัปโหลด (ผู้ใช้ทำที่ H2)

## Suggested first step for the next stage — ก้าวแรกที่แนะนำ
1. **S2.3 start check:** รัน `./run python -m vnoise.checks candidates` (สร้าง submission ของ c01 ถึง c04 ซ้ำ) และ `./run pytest -q` แล้วเพิ่มบรรทัด "S2.2 script gate" ใน ledger
2. **อ่านบรรทัด H2 ของ c03 และ c04 แล้วตัดสินตาม gate report ของรอบนี้**
   - ตัวใดสูงกว่า c01 (0.650) เกินราว 0.01 ให้ขยายผลนิยามของตัวนั้น (D-024 หรือ D-025)
   - ถ้าทั้งสองยังราว 0.65 อย่าใช้โควตากับการแก้ฝั่งโมเดลแบบเดิมต่อ ให้ผู้ใช้ตัดสินเรื่อง plan change ใน Claude chat ก่อน
3. **เกณฑ์อ้างอิงของ C6 ส่วนที่สองในรอบที่ 3:** twin ของ c01 บน v6-mix/period 0.9361 (ครึ่ง CI 0.0143) และ v6-mix/station 0.9093 (ครึ่ง CI 0.0139) ยังเป็นตัวที่ดีที่สุดบน validation
   - ถ้าคะแนน public ชี้ว่า c03 หรือ c04 ดีกว่า ให้อ้างเหตุผลตาม D-002 เหมือนรอบนี้
4. **W1:** เปิดได้ตามแผน (หลัง S2.2)
   - ผลของชุด stress ใช้เป็น control และ ablation ของ write-up ได้ (F-34, F-35)
   - ตาราง 2 × 2 ของรอบนี้ตอบคำถามว่า feature ใดขับการทำนาย (F-37)
