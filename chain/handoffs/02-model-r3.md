---
stage: S2.3-model-r3
self_checks: PASS     # ผลของ check ที่ session นี้รันเอง (ผลลัพธ์จริงอยู่ใต้ Delivered); คำตัดสินของ gate อยู่ใน ledger และ chain/gates/ ไม่ใช่ที่นี่
checkpoint: s2.3-done-1   # tag ที่ session นี้ใส่บน commit ที่มี handoff นี้
artifacts:
  - {path: "src/vnoise/train.py", what: "เทรนบน id ของชุด B และบนหลาย variant ในสัดส่วนเท่ากัน; run.json บันทึก variants และ train_mean_share; fit --cid --lovo-table บันทึกการหด; card มีช่อง calibration", verified_by: "./run pytest tests/test_train_mixture.py -q → ผ่าน (รวมอยู่ใน 504 passed)"}
  - {path: "src/vnoise/predict.py", what: "shrink(): share ที่ส่งออก = μ + λ·(share − μ) เมื่อ run.json มี calibration; score ไม่หด; โมเดลเดิมทำงานเหมือนเดิม", verified_by: "./run pytest tests/test_predict_calibration.py -q → ผ่าน; checks repro: c01–c04 ต่าง 0"}
  - {path: "src/vnoise/train_lovo.py", what: "ตาราง leave-one-variant-out (แผน, runner, การวัด 16 ชุดบนกริด λ, resample ที่ให้ CI เท่า vnoise.eval, λ*, เกณฑ์ (ก) (ข), กฎตระกูลและคู่, รายงานรอบ)", verified_by: "./run pytest tests/test_train_lovo.py -q → ผ่าน"}
  - {path: "src/vnoise/checks/candidates.py", what: "รู้จัก variant ชุด B; ตั้งแต่ c05 ตรวจ calibration กับตารางที่ commit แล้วและ run.json และตรวจว่ารายการ DECISIONS ไม่อ้างไฟล์ที่ใช้ให้คะแนนหรือคะแนนบนกระดานอันดับ", verified_by: "./run pytest tests/test_checks_candidates_b.py -q → ผ่าน; ./run python -m vnoise.checks candidates → PASS c00–c06"}
  - {path: "scratch/s2r3/lovo-gbdt-hgb.csv, scratch/s2r3/lovo-nn-tfmixer-rel.csv (คู่กับ -mean.csv และ .json; commit ด้วย git add -f ที่ e25f921)", what: "ตาราง leave-one-variant-out ของสองตระกูล", verified_by: "./run python -m vnoise.train_lovo table … → λ* = 1.0 ทั้งคู่, C6 (ข) PASS"}
  - {path: "candidates/c05-gbdt-v7relchan/", what: "submission.csv และ card.yaml ของ candidate ลำดับ 1", verified_by: "submit validate → PASS; checks.repro → largest difference 0"}
  - {path: "candidates/c06-gbdt-v8mixrel/", what: "submission.csv และ card.yaml ของ candidate ลำดับ 2", verified_by: "submit validate → PASS; checks.repro → largest difference 0"}
  - {path: "artifacts/c05-gbdt-v7relchan/, artifacts/c06-gbdt-v8mixrel/", what: "weights, run.json (มี calibration), train.log, MANIFEST.sha256 (อยู่นอก git)", verified_by: "checks candidates: SHA-256 ของ weights ตรง card; calibration ตรงกับตาราง"}
  - {path: "reports/s2_r3.md", what: "ตาราง leave-one-variant-out ทั้งสองตระกูล, กฎตระกูลและคู่, validation 16 ชุดพร้อม CI ของทุกโมเดลที่ลอง, ตารางราย variant, C6 (ก) (ข), smoke ของเวอร์ชันสุดท้าย", verified_by: "./run python -m vnoise.train_lovo report --inputs scratch/s2r3/report_inputs.json --out reports/s2_r3.md"}
  - {path: "chain/gates/02-model-r3-report.md", what: "gate report ของ H2", verified_by: "นับ candidate 2 ตัว, สถานะ H1"}
decisions: [D-030, D-031, D-032]
assumptions:
  - "คะแนน validation ทุกตัวมาจาก simulator ของ S1 และ S1b; คะแนน public ของ c01–c04 แสดงแล้วว่าต่างจาก validation ได้มาก"
  - "ตาราง NN ใช้งบย่อ 1,000 จาก 5,000 step จึงเอียงการเลือกตระกูลไปทางต้นไม้ (ประกาศไว้ใน D-030)"
  - "ข้อเสนอ variant ที่ควรเน้น (v7-relchan) มาจากการเรียงอันดับของ candidate เพียง 4 ตัวบน public ซึ่งเป็นหลักฐานอ่อน"
open_issues:
  - {issue: "λ* = 1.0 ทั้งสองตระกูล: บน variant ที่ตรึงไว้ การหดเข้าหา μ ไม่เคยช่วย การหดของ D-103 จึงไม่ป้องกันรูปแบบความล้มเหลวที่คะแนน public แสดง (AUC ราว 0.5); พื้นขั้นต่ำของ D-104 (c00-constant) จึงสำคัญ", severity: high, owner_stage: "S2 รอบถัดไป, S5, ผู้ใช้ที่ H4"}
  - {issue: "c00-constant ยังไม่อัปโหลด: D-104 ต้องการโควตาหนึ่งครั้งในวันที่ไม่มี candidate ใหม่ หรือหนึ่งครั้งของวันที่ 13 ธ.ค.", severity: medium, owner_stage: "ผู้ใช้, S2 รอบวันที่ 12 ธ.ค."}
  - {issue: "U2 (กระทู้ 37302) ยังไม่มีคำตอบในบรรทัดของ ledger: ถ้าผู้จัดตอบว่าไม่อนุญาต c05 และ c06 (พึ่งชุด B) เป็น final ไม่ได้ (D-101 ข้อ 8)", severity: medium, owner_stage: "ผู้ใช้"}
  - {issue: "checks candidates สแกนคำอ้างอิงต้องห้ามในรายการ DECISIONS ของ candidate ด้วย forbidden_citations ซึ่งจับเฉพาะวลีภาษาอังกฤษ วลีไทยเช่น 'คะแนน public' หรือ 'กระดานอันดับ' จะหลุด (ผู้ตรวจอิสระ; D-031 และ D-032 ตรวจด้วยตาแล้วไม่พบ) ควรเพิ่มรูปแบบภาษาไทยใน src/vnoise/checks/candidates.py", severity: low, owner_stage: S2}
  - {issue: "μ ของต้นไม้ (train_mean_share) เฉลี่ยทั้ง 300,000 หน้าต่างของ run รวม 10% ที่ใช้ early stopping ไม่มีผลที่ λ = 1.0 แต่ถ้ารอบถัดไปได้ λ < 1 ควรระบุนิยามนี้ใน decision", severity: low, owner_stage: S2}
plan_changes: []
external_content: none
---
# Handoff S2.3-model-r3 → S2.4 (และ W1, S5)

**ผลสำคัญ**
- ตาราง leave-one-variant-out ของทั้งสองตระกูลให้ λ* = 1.0 คือไม่หด
  - โมเดลที่เทรนโดยไม่เห็น variant หนึ่งยังชนะค่าคงที่ของตัวเองบน variant นั้นห่างมาก: gbdt-hgb 0.8778 เทียบ 0.6583 และ nn-tfmixer-rel 0.8631 เทียบ 0.6584
  - เป้าขั้นแรกของ D-103 จึงผ่านบน validation ของเรา
  - แต่ตารางวัดได้เฉพาะความไม่ตรงที่ variant ที่ตรึงไว้บรรยายได้
- ตามกฎของ D-030 ตระกูลคือ gbdt-hgb และคู่คือ v7-relchan กับ v8-mix-relchan
  - `c05-gbdt-v7relchan`: H-R ทุกหน้าต่าง
  - `c06-gbdt-v8mixrel`: H-R หนึ่งในสี่ของหน้าต่าง พร้อมทุกตัวเลือกของ v6-mix
  - c04-gbdt-v6mix ที่อัปแล้วคือจุดที่ไม่มี H-R จึงได้สามจุดของสัดส่วน H-R ในตระกูลและสูตรเดียวกัน
- กรณีเฉพาะของ prompt เกิดขึ้นแล้วตั้งแต่ต้นรอบ: อันดับ validation กลับกันกับอันดับ public ใน c01, c03, c04
  - variant ที่ประกาศไว้แล้วซึ่งเรียงตรงกับ public มากที่สุดคือ v7-relchan
  - ไม่มี variant ใดจำลอง AUC ราว 0.5 ของ public ได้

คำนำหน้าคำสั่ง: รันจาก root ของ repo ด้วย `./run <คำสั่ง>` (= `uv run --locked`)

## Delivered — สิ่งที่ส่งมอบ

### Start check (รอบที่ 3)

| ข้อ | คำสั่งหรือสิ่งที่อ่าน | ผล |
|---|---|---|
| ก่อนเริ่ม | commit `chain/LEDGER.md` และ `chain/gates/01b-sim-b-review-1.md` ของ reviewer บน `main` โดยไม่แก้เนื้อหา | 985cc31 |
| 1 | บรรทัด "S1b review: PASS" ใน ledger | มี: "S1b review: PASS 2026-12-10 (reviewer; chain/gates/01b-sim-b-review-1.md)" |
| 2 | `./run python -m vnoise.checks candidates`; `./run pytest -q` | c00-constant, c01–c04 PASS (`scratch/s2r3/start_candidates.txt`); `467 passed` (`scratch/s2r3/start_pytest.txt`); บรรทัด "S2.2 script gate: PASS 2026-12-09" มีอยู่แล้ว จึงไม่เพิ่ม (prompt: "ถ้ายังไม่มี") |
| 3 | บรรทัด H2 | c01-nn-v6mix 0.650029874, c02-nn-v4prior 0.653424844, c03-nnrel-v6mix 0.664866347, c04-gbdt-v6mix 0.686611885; c00-constant ยังไม่อัป |
| 4 | โควตา ณ 2026-12-10 09:17 UTC | เหลือ 8 = 2 (10 ธ.ค. UTC, ยังไม่ใช้) + 2 (11) + 2 (12) + 2 (13 ถึง 11:30 UTC) เขียนไว้ใน `scratch/s2r3/plan.md` (commit ที่ e25f921) |

### คำถามที่ผู้ใช้ตอบในช่วงวางแผน

คู่ของรอบ: ผู้ใช้เลือก "v7 คู่ v6-mix และถ้าซ้ำกับตัวเดิมให้ใช้ v8" (บันทึกเป็น D-030 ข้อ 6) ส่วนเรื่องอื่นตัดสินเองตามกติกาและประกาศใน D-030

### ตาราง leave-one-variant-out (D-030, `reports/s2_r3.md`)

h คือ v7-relchan และ v1–v5 รวม 12 ชุดที่ถูกกันออก โมเดลของแถว h เทรนบน variant อื่นทั้งหมดในสัดส่วนเท่ากัน โดยไม่ใช้ h และ variant รวมที่สุ่มตัวเลือกของ h

| ตระกูล | งบของโมเดลในตาราง | λ* | ค่าเฉลี่ย 12 ชุดที่ λ* [CI 95%] | ที่ λ = 0 (ค่าคงที่ μ) | C6 (ข) |
|---|---|---|---|---|---|
| gbdt-hgb | เต็ม 300,000 หน้าต่าง | 1.0 | 0.8778 [0.8734, 0.8825] | 0.6583 | PASS (ห่าง 0.2195 > ครึ่ง CI 0.0045) |
| nn-tfmixer-rel | ย่อ 1,000 จาก 5,000 step | 1.0 | 0.8631 [0.8577, 0.8682] | 0.6584 | PASS (0.2047 > 0.0053) |

- ค่าเฉลี่ยเพิ่มขึ้นทุกขั้นของ λ ทั้งสองตระกูล จึงได้ λ* = 1.0
- แถวที่อ่อนที่สุด: gbdt-hgb ที่ไม่เห็น v2-trajectory (0.8622 และ 0.8124); nn-tfmixer-rel ที่ไม่เห็น v2-trajectory (0.7702 และ 0.7492 ที่ λ = 1.0) ซึ่ง λ = 0.9 ดีกว่าเล็กน้อยในแถวนั้น
- แถว v7-relchan (H-R) ของ gbdt-hgb: 0.8498 และ 0.8521

### Twin ของ candidate และ C6

| candidate | twin (split train, seed 1) | variant ที่ประกาศ | C6 (ก): twin เฉลี่ย period และ station | constant | physics | เฉลี่ย 12 ชุดของชุด A | เฉลี่ย 4 ชุดของชุด B |
|---|---|---|---|---|---|---|---|
| `c05-gbdt-v7relchan` | `scratch/s2r3/runs/gbdt-v7-relchan-train-s1` (168 วินาที) | v7-relchan | 0.8898 (0.8955, 0.8842) | 0.6717 | 0.6679 | 0.8664 | 0.8548 |
| `c06-gbdt-v8mixrel` | `scratch/s2r3/runs/gbdt-v8-mix-relchan-train-s1` (106 วินาที) | v8-mix-relchan | 0.8783 (0.8865, 0.8702) | 0.6287 | 0.6302 | 0.8926 | 0.8767 |

- λ = 1.0 ค่าที่หดแล้วจึงเท่ากับค่าที่ไม่หด
- C6 (ข) ใช้ตารางของ gbdt-hgb ข้างบน
- C6 (ค) ยังไม่ใช้ในรอบนี้ (เริ่มรอบที่สองหลัง PC1)

### Candidate ที่เสนอ (เทรนบน split `all`, seed 1, ที่ commit a1b0b30)

| ลำดับ | cid | decision | weights (SHA-256) | submission (SHA-256) | μ ใน card | เทรน | inference |
|---|---|---|---|---|---|---|---|
| 1 | `c05-gbdt-v7relchan` | D-031 | `artifacts/c05-gbdt-v7relchan/model.joblib` (59579343…ad9f, 7,708,814 ไบต์) | 3eed8ae0…d8fb | 0.375453 | 167.5 วินาที, peak 3.6 GB | 0.9 วินาที, 261 MB |
| 2 | `c06-gbdt-v8mixrel` | D-032 | `artifacts/c06-gbdt-v8mixrel/model.joblib` (118acf75…a357, 7,726,622 ไบต์) | 5235dbcc…eac2 | 0.349867 | 106.2 วินาที, peak 4.4 GB | 0.8 วินาที, 262 MB |

Smoke ของตัว `all` บน 16 ชุด (ไม่ใช่ validation เพราะเห็นพื้นหลังและ hull ของชุดตรวจแล้ว):
- c05: ชุด A 0.8898, ชุด B 0.8769
- c06: ชุด A 0.9133, ชุด B 0.8929
- ทั้งสองไม่ต่ำกว่า twin จึงถือว่าการเทรนปกติ

ลำดับ commit ที่ C4 ตรวจ (เวลาไทย 10 ธ.ค.):
- D-030 (84660bf, 16:31) → โมเดลในตารางทั้ง 12 ตัวเทรนที่ 84660bf
- ตาราง (e25f921, 17:21) → twin เทรนที่ e25f921
- D-031 และ D-032 (a1b0b30, 17:27) → ตัวสุดท้ายเทรนที่ a1b0b30
- card (2f239bb, 17:32)

งบคำนวณของรอบ (วินาทีการเทรนจาก run.json):

| งาน | วินาที |
|---|---|
| ตาราง gbdt-hgb 6 ตัว | 583 |
| ตาราง nn-tfmixer-rel 6 ตัว | 2,105 |
| twin 2 ตัว | 274 |
| ตัวสุดท้าย 2 ตัว | 274 |
| smoke ขนาดเล็ก | ราว 20 |
| **รวม** | **ราว 3,256 (0.9 ชั่วโมง; เพดาน 4 ชั่วโมง)** |

ครั้งที่นานที่สุดคือ 354 วินาที

### เกณฑ์ C1 ถึง C8: คำสั่งที่รันและผลลัพธ์จริง (`scratch/s2r3/verify.txt`, บน branch `chain/S2.3` ก่อน merge)

```
C1  $ ./run python -m vnoise.submit validate candidates/c05-gbdt-v7relchan/submission.csv
    PASS candidates/c05-gbdt-v7relchan/submission.csv rows=1500 sha256=3eed8ae092fa149dd50ae404a2d0e2690db5e6b1474df6398b73dd5b2076d8fb
    $ ./run python -m vnoise.submit validate candidates/c06-gbdt-v8mixrel/submission.csv
    PASS candidates/c06-gbdt-v8mixrel/submission.csv rows=1500 sha256=5235dbccbf3f1c73885d923805ef0988c704cf01fdc3bbb241172a92877beac2
C2  $ ./run python -m vnoise.checks.repro c05-gbdt-v7relchan  → PASS c05-gbdt-v7relchan: 1500 rows, largest difference 0 (tolerance 1e-06)
    $ ./run python -m vnoise.checks.repro c06-gbdt-v8mixrel   → PASS c06-gbdt-v8mixrel: 1500 rows, largest difference 0 (tolerance 1e-06)
    $ ./run python -m vnoise.checks repro                     → c01 ถึง c06 ทุกตัว largest difference 0; [PASS] repro
C3  $ ./run pytest tests/test_firewall.py -q                  → 11 passed
C4  $ ./run python -m vnoise.checks candidates
    PASS c05-gbdt-v7relchan: variants ['v7-relchan'], decision D-031, family gbdt-hgb
    PASS c06-gbdt-v8mixrel: variants ['v8-mix-relchan'], decision D-032, family gbdt-hgb
    (c00–c04 PASS เหมือนเดิม; cards checked: 7)
C5  (check เดียวกัน) ledger reads in code (src/), configuration (configs/) and cards: none
    calibration_split ของทั้งสอง card ขึ้นต้นด้วย data/processed/val; ช่อง calibration ตรงกับตาราง
    scratch/s2r3/lovo-gbdt-hgb.csv (λ* คำนวณใหม่ = 1.0, SHA-256 ตรง, commit e25f921 อยู่ใน train_commit) และกับ run.json
C6  reports/s2_r3.md: "C6 (a) for `c05-gbdt-v7relchan`: PASS", "C6 (a) for `c06-gbdt-v8mixrel`: PASS";
    ตาราง gbdt-hgb "Criterion C6 (b): … 0.2195 against half the interval width 0.0045: PASS"; (ค) ไม่ใช้ในรอบแรกหลัง PC1
C7  $ ./run python -m vnoise.checks deps → [PASS] deps (exit 0); denied packages (AutoML, paid-service or API clients): none; ไม่มีแพ็กเกจใหม่
C8  gate report เสนอ 2 ตัว (เพดาน 2 ของรอบที่รันวันที่ 10 ธ.ค. ตามเวลาไทย) และระบุสถานะ H1 (โพสต์แล้ว 2026-12-08)
ทั้งระบบ $ ./run pytest -q → 504 passed (test เดิม 467 และใหม่ 37 ใน 4 ไฟล์ใหม่)
       $ ./run python -m vnoise.checks all → [PASS] candidates, deps, firewall, repro, s0, s1, s1b
       $ ./run ruff check src tests → All checks passed!; ./run ruff format --check src tests → 84 files already formatted
ไฟล์ที่ต้องคงไว้ $ git diff --stat main -- SPEC.md chain/FACTS.md configs/variants configs/variants-b data/processed/val data/processed/val-b
    candidates/c00…c04 src/vnoise/{reference,io,infer,submit,sim,splits,eval,baselines}* src/vnoise/checks/{s1,s1b,__init__,__main__,deps,firewall,s0}.py
    configs/models/*.yaml → (ว่าง); $ git diff --diff-filter=MD --stat main -- tests → (ว่าง)
```

หลัง merge เข้า `main` (commit 176b34b, `scratch/s2r3/verify_main.txt`): `./run pytest -q` → `504 passed`; `./run python -m vnoise.checks all` → `[PASS]` candidates, deps, firewall, repro (c01 ถึง c06 largest difference 0), s0, s1, s1b; `git diff --stat 985cc31 HEAD --` ไฟล์ที่ต้องคงไว้ → ว่าง; `git diff --diff-filter=MD --stat 985cc31 HEAD -- tests` → ว่าง

### การตรวจอิสระ

ผู้ตรวจอิสระหนึ่งตัว (subagent Opus 5.5 อ่านอย่างเดียว ตามที่ prompt อนุญาตไม่เกิน 2 ตัว) ตรวจทั้งสอง candidate 10 ข้อ **ผ่านทุกข้อ** (รายงานเต็มที่ `scratch/s2r3/independent_check.md`)
- validator, repro (ต่าง 0), `checks candidates` และ firewall ผ่าน
- card ตรงกับ weights และ `run.json`: calibration, μ เท่ากับ `train_mean_share`, split all, seed 1, decision, `git_dirty` false
- คำนวณ λ* ใหม่ด้วยสคริปต์ของตัวเอง ได้ 1.0 ทั้งสองตาราง
  - กฎตระกูลและกฎคู่ถูกต้อง และตัวเลขของเกณฑ์ (ข) ตรง
  - CI ของค่าเฉลี่ยคำนวณใหม่จาก resample ได้ตรงกับไฟล์
- คำนวณแถว v7-relchan ของตารางใหม่อย่างอิสระได้ตรงทุกค่า และทั้ง 264 จุดของตารางคำนวณซ้ำได้ต่าง 0
- ลำดับ commit ถูก: D-030 มาก่อน run แรกของตาราง, ตารางอยู่ใน `train_commit`, D-031 และ D-032 มาก่อน card
- C6 (ก) ผ่าน และ baseline ของชุด B เท่ากับรายงานของ S1b
- เทรนซ้ำในโฟลเดอร์ชั่วคราว (เกินรายการที่ขอ):
  - สูตรของตัวสุดท้ายได้ weights ตรงทุกไบต์
  - gbdt-hgb บน v6-mix ได้ weights เดียวกับ c04 ทุกไบต์ ซึ่งยืนยันเหตุผลของ D-032

ข้อสังเกต (ไม่กันงาน):
1. λ* = 1.0 การหดจึงไม่เปลี่ยนค่า (ต่างไม่เกิน 1.1e-16)
2. สองตระกูลเทียบกันที่งบต่างกันตามที่ D-030 ประกาศ
3. μ ของต้นไม้เฉลี่ยทั้ง 300,000 หน้าต่างของ run รวม 10% ที่ scikit-learn กันไว้ทำ early stopping ซึ่งไม่มีผลเมื่อ λ = 1.0
4. การสแกนคำอ้างอิงต้องห้ามจับเฉพาะวลีภาษาอังกฤษ วลีภาษาไทยอย่าง "คะแนน public" จะหลุด
   - ผู้ตรวจอ่าน D-031 และ D-032 ด้วยตาแล้วไม่พบ
   - บันทึกเป็น open issue ให้รอบถัดไป
5. ไฟล์ใน `src/` ที่พูดถึง ledger มีตัวเดียวคือตัวสแกนเอง ซึ่งยกเว้นโดยเจตนา
6. HEAD ขยับระหว่างการตรวจ (เพิ่มเฉพาะรายงาน) จึงเทียบข้อ 9 กับ 985cc31 และหลัง merge ยังว่าง

### คะแนน public เทียบ validation ของเรา (candidate ที่อัปโหลดแล้วทุกตัว)

| cid | public 1 − RMSE | public AUC (Score Added Vessel) | twin: เฉลี่ย 12 ชุดของชุด A | twin: v6-mix | twin: v7-relchan | twin: v8-mix-relchan | AUC ต่ำสุดของ twin บน 16 ชุด |
|---|---|---|---|---|---|---|---|
| c01-nn-v6mix | 0.6500 | 0.506 | 0.9274 | 0.9227 | 0.8246 | 0.8745 | 0.912 |
| c02-nn-v4prior | 0.6534 | 0.515 | 0.8966 | 0.8722 | 0.7674 | 0.8169 | 0.921 |
| c03-nnrel-v6mix | 0.6649 | 0.543 | 0.9118 | 0.8985 | 0.8698 | 0.8852 | 0.936 |
| c04-gbdt-v6mix | 0.6866 | 0.501 | 0.8999 | 0.8935 | 0.8440 | 0.8633 | 0.881 |

ที่มาของตัวเลข:
- คะแนน public และ AUC มาจากบรรทัด H2 และ Log ของ ledger
- validation คือค่าเฉลี่ยของชุด period และ station ของ twin จาก `scratch/s2r3/eval/ref-*/scores16.csv`

**ข้อจำกัดที่ write-up ต้องรายงาน:**
- candidate ทั้งสี่ที่อัปโหลดแล้วได้ 1 − RMSE บน validation ของเรา 0.90 ถึง 0.93 แต่ได้คะแนน public 0.650 ถึง 0.687 ต่ำกว่าค่าคงที่ 0.1 ของ starter notebook (benchmark 0.754)
- AUC ของ score บน public อยู่ที่ 0.50 ถึง 0.54 ขณะที่ twin ได้ไม่ต่ำกว่า 0.88 บนทุกชุดที่ตรึงทั้ง 16 ชุด
- อันดับระหว่าง candidate ก็กลับกันเกือบทั้งหมด
- ช่องว่างนี้แปลว่าชุดที่ใช้ให้คะแนนต่างจาก simulator ทุก variant ที่เราประกาศ (รวมชุด B) ในแบบที่ตาราง leave-one-variant-out และชุด stress ของรอบที่ 2 ไม่จับได้
- ผลบน validation ของเราจึงไม่ใช่ค่าประมาณของคะแนนบนข้อมูลจริง และ write-up ต้องรายงานคะแนนทั้งสองแบบคู่กัน พร้อมบอกว่าตัวใดเลือกด้วยอะไร
- คำอธิบายที่ตรวจแล้วตัดออกมีสามข้อ ส่วนสาเหตุที่แท้จริงยังไม่รู้
  - บั๊กการอ่านหรือเขียนไฟล์ (Log 2026-12-08)
  - ระดับ ความไวตามความถี่ ข้อมูลขาด และการต่อช่วง (ชุด stress, D-023)
  - relative channel ที่อิงพื้นหลังตามนิยามของ D-102 (ตาราง twin ของ S1b และรอบนี้)

## Facts the next stage can rely on — ข้อเท็จจริงที่ stage ถัดไปใช้ได้

```sh
./run python -m vnoise.train fit --config <cfg> --variant v1-base v7-relchan … --split train --seed 1 --out DIR   # สัดส่วนเท่ากัน
./run python -m vnoise.train_lovo plan                                      # h → variant ที่ใช้เทรน
./run python -m vnoise.train_lovo run --config <cfg> --out-root DIR [--steps N]
./run python -m vnoise.train_lovo evaluate RUN … --out-root DIR [--no-grid]  # 16 ชุด, กริด λ, resamples.npz
./run python -m vnoise.train_lovo table --family NAME --runs-root DIR --evals-root DIR --out CSV
./run python -m vnoise.train_lovo c6 --eval DIR --lambda 1.0 --variants V --baselines scratch/s2r1/baselines.csv scratch/s2r3/baselines_b.csv
./run python -m vnoise.train fit --config <cfg> --variant V --split all --seed 1 --cid <cid> --lovo-table <csv ที่ commit แล้ว>
./run python -m vnoise.train card <cid> --twin <twin run> --twin-eval <twin evaluation>
./run python -m vnoise.train_lovo report --inputs scratch/s2r3/report_inputs.json --out reports/s2_r<n>.md
```
- ชุด variant ตรึงถาวรแล้ว (D-101 ข้อ 6)
  - ตารางทั้งสองใน `scratch/s2r3/` ยังใช้ได้กับ gbdt-hgb และ nn-tfmixer-rel ตามงบที่ระบุ ไม่ต้องเทรนใหม่
  - ถ้าใช้ตระกูลหรือสูตรอื่น ต้องสร้างตารางของมันเอง: tree ราว 10 นาที, NN 1,000 step ราว 35 นาที
- **เกณฑ์ C6 (ค) ของรอบถัดไป:** candidate ที่ดีที่สุดหลัง PC1 บน v8-mix-relchan คือ twin ของ c06
  - period 0.8865 (ครึ่ง CI 0.0136) → ต้องไม่ต่ำกว่า 0.8729
  - station 0.8702 (ครึ่ง CI 0.0130) → ต้องไม่ต่ำกว่า 0.8572
  - twin ของ c05 ได้ 0.8352 และ 0.8045
- baseline ของชุด B อยู่ที่ `scratch/s2r3/baselines_b.csv` (เท่ากับ `reports/s1b_baselines.md`) และของชุด A ที่ `scratch/s2r1/baselines.csv`
- การประเมิน 16 ชุดของ twin เดิม c01–c04 อยู่ที่ `scratch/s2r3/eval/ref-*`
  - twin NN รุ่นเก่าไม่มี `train_mean_share` ใน run.json
  - ถ้าต้องหด ให้ใช้ `vnoise.train.nn_training_mean_share` ซึ่งสร้างข้อมูลเทรนซ้ำจาก seed ราว 4 นาทีต่อ twin
- รายการใน DECISIONS ห้ามเขียน cid เดิมไว้ในเครื่องหมาย backquote (`checks candidates` นับรายการที่อ้าง cid แบบนั้นต้องมีตัวเดียว)
  - รายการของ candidate ตั้งแต่ c05 ห้ามมีคำที่ `forbidden_citations` จับ
- คำเตือน `OMP: Warning #179` และคำเตือนจำนวน core ของ joblib เกิดจาก sandbox ไม่มีผลต่อผลลัพธ์

## Caveats and limitations — ข้อควรระวังและข้อจำกัด

- λ* = 1.0 ทำให้ share ที่ส่งออกของ c05 และ c06 เท่ากับคำทำนายของต้นไม้
  - การหดของ D-103 ไม่ได้เปลี่ยนไฟล์ในรอบนี้
  - ตารางบอกว่าบน variant ที่ตรึงไว้ โมเดลไม่มั่นใจเกินจนการหดช่วยได้
  - ตารางไม่ได้บอกว่าบนชุดที่ใช้ให้คะแนนจะเป็นเช่นนั้น
- การเลือกตระกูลเอียงไปทางต้นไม้ เพราะตาราง NN ใช้งบย่อ (ประกาศไว้ใน D-030)
  - NN ที่ 1,000 step อ่อนมากบน v2-trajectory ที่ไม่เคยเห็น
- กฎคู่ทำให้ c06 เป็น v8-mix-relchan แทน v6-mix เพราะ λ* = 1.0 (ตัว v6-mix จะซ้ำกับ c04 ทุกค่า)
- ข้อเสนอ variant ที่ควรเน้นเป็นหลักฐานอ่อน: มีเพียง 4 candidate และ c01 กับ c02 ต่างกันบน public 0.003
- การเทรนใส่ seed ทุกจุด แต่ไม่รับประกันว่าได้ weights เดิมทุกบิตข้ามเครื่องหรือข้ามจำนวน thread
  - inference รับประกันได้ และ `checks repro` ตรวจไว้

## Not done / out of scope — ยังไม่ได้ทำหรือนอกขอบเขต

- ไม่ได้อัปโหลด (ผู้ใช้ทำที่ H2) และไม่ได้เลือก final
- ไม่ได้สร้างหรือแก้ variant, ไม่ได้ทำ seed เพิ่ม, ensemble หรือ blend
- ไม่ได้เทรน candidate ตระกูล NN (ตระกูลแพ้ในตาราง)
- ไม่ได้ใช้งบคำนวณที่เหลือราว 3 ชั่วโมง เพราะกฎของรอบกำหนดคู่ไว้แล้ว
- ไม่ได้เปิด อ่าน หรือคำนวณสถิติใดจากค่าในไฟล์ test
  - ค่าในไฟล์ถูกอ่านเฉพาะผ่าน `vnoise.predict` (ตอนเขียน card และตอน repro)
  - ดูเฉพาะ header และสองแถวแรกของ submission เพื่อตรวจรูปแบบ

## Suggested first step for the next stage — ก้าวแรกที่แนะนำ

1. **S2.4 start check**
   - รัน `./run python -m vnoise.checks candidates` และ `./run pytest -q`
   - เพิ่มบรรทัด "S2.3 script gate" ใน ledger
   - อ่านบรรทัด H2 ของ c05 และ c06
2. **อ่านคะแนนของ c05 และ c06 เทียบ c04 (0.6866) ตาม gate report ของรอบนี้**
   - ถ้า c05 หรือ c06 สูงกว่า c04 ชัดเจน (เกินราว 0.01) หรือ AUC ขยับจาก 0.5 ชัดเจน: ขยายผลนิยามของตัวนั้นตาม D-002 (seed เพิ่มหรือ ensemble ภายในนิยาม D-031 หรือ D-032)
   - ถ้าทั้งสองยังราว 0.65–0.69 กับ AUC ราว 0.5: รายงานว่าไม่มี variant ใดตรง (ชุด variant ตรึงถาวร) และวางโควตาที่เหลือตาม D-104 รวม c00-constant
3. **C6 (ค) ของรอบถัดไปใช้ twin ของ c06 บน v8-mix-relchan** (เกณฑ์ 0.8729 และ 0.8572)
4. **W1:** ตาราง leave-one-variant-out เป็น control ได้ดีสำหรับ write-up (F-35)
   - ชนะค่าคงที่บน variant ที่ไม่เคยเห็น แต่ไม่ทำนายคะแนน public
   - ต้องรายงานคู่กับตาราง public เทียบ validation ข้างบน
