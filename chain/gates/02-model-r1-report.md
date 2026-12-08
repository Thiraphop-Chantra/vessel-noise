# Gate report: S2.1 — Modelling round 1 (H2)      2026-12-08
**Self-check result:** PASS     **Decision needed:** ไม่มี — ผู้ใช้สั่งในแชตระหว่างรอบว่า "ถ้าเสร็จนายเปิด claude in chrome จัดการได้เลยนะ" session จึงอัปโหลดเองด้วย Claude in Chrome หลังจบรอบ (ต่างจากกติกาเดิมที่ผู้ใช้อัปโหลดเอง แบบเดียวกับตอน H1) ผลการอัปโหลดบันทึกเป็นบรรทัด H2 ใน ledger
(การตัดสินใจของผู้ใช้คือคำตัดสินของ gate ผู้ใช้เป็นคนบันทึกใน ledger)

## ข้อเสนอการอัปโหลด (H2): 2 ตัว เท่ากับเพดานของรอบ

| ลำดับ | cid | ไฟล์ที่อัปโหลด | comment บน Zindi | เหตุผล |
|---|---|---|---|---|
| 1 | `c01-nn-v6mix` | `candidates/c01-nn-v6mix/submission.csv` (SHA-256 048ae1da…65d2) | `c01-nn-v6mix` | ดีที่สุดตาม validation: twin ได้ 1 − RMSE เฉลี่ย 12 ชุด 0.9274 (GBDT ตัวดีที่สุด 0.8999) และเทรนบน variant รวม ซึ่งเป็นสมมติฐานกว้างที่สุดเรื่องการตั้งค่าที่ซ่อนอยู่ |
| 2 | `c02-nn-v4prior` | `candidates/c02-nn-v4prior/submission.csv` (SHA-256 6a174245…f92b) | `c02-nn-v4prior` | คู่ที่ให้ข้อมูลมากที่สุดเมื่อวางคู่กับ c01 ตามกฎใน D-020: สูตรและ seed เดียวกัน ต่างกันเฉพาะ variant; twin ได้ 1 − RMSE เฉลี่ย 0.8966 ต่ำกว่า twin ของ c01 ใน 10 จาก 12 ชุด และสูงกว่าเฉพาะสองชุดของ v4-prior (+0.002 period, +0.008 station) จึงเป็นตัวเพื่อข้อมูล ไม่ใช่ตัวที่ดีที่สุดตาม validation |

อัปโหลด c01 ก่อน เพราะถ้าอัปโหลดได้ครั้งเดียว ควรเป็นตัวที่หลักฐานบอกว่าดีที่สุด

สิ่งที่การอัปโหลดแต่ละครั้งจะบอกเรา
- c01: คะแนน public เทียบกับ validation ของเรา (twin ได้ 0.9361 บนชุด period และ 0.9093 บนชุด station ของ v6-mix) บอกว่า simulator โดยรวมใกล้ชุดที่ซ่อนอยู่แค่ไหน ถ้าคะแนน public ต่ำกว่า 0.85 มาก แปลว่าสมมติฐานบางข้อของ simulator ไม่ตรง
- c02 เทียบ c01: v4-prior สมมติว่าราวครึ่งหนึ่งของหน้าต่างไม่มีการเติม และ share มาจาก SNR ที่กระจายสม่ำเสมอ จึงกระจุกใกล้ 0 และ 1 ส่วน v6-mix สุ่มครอบทุกแบบ ถ้า c02 ได้คะแนนสูงกว่า c01 แปลว่า share ในชุดที่ซ่อนอยู่กระจายใกล้ v4-prior และรอบถัดไปควรเน้น v4-prior ถ้าต่ำกว่าก็ใช้ v6-mix ต่อ ผลต่างเล็กกว่าราว 0.005 อาจเป็นเพียงความแปรปรวนของส่วน public ราว 450 หน้าต่าง
- คะแนน public ใช้ได้ตาม D-002 สองอย่างเท่านั้น คือเลือกว่าจะขยายผล candidate ที่ประกาศแล้วตัวใด (seed เพิ่มหรือ ensemble ในนิยามเดิม) และเลือกตัวที่อัปโหลด ไม่ใช้ปรับ simulator, scale หรือ calibration

โควตา: ณ 2026-12-08 15:16 UTC เหลือ 12 ครั้ง (2 ของวันที่ 8 ธ.ค. UTC ซึ่งหมดเวลา 07:00 น. ของวันที่ 9 ตามเวลาไทย + 2 × 4 วันของ 9–12 ธ.ค. + 2 ของวันที่ 13 ธ.ค. ถึง 11:30 UTC) หลังอัปโหลดสองไฟล์นี้ในวันนี้จะเหลือ 10
สถานะ H1: โพสต์ประกาศ external data แล้ว 2026-12-08 ตามบรรทัด H1 ใน ledger (https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge/discussions/37234) ก่อนการอัปโหลดครั้งแรกที่ใช้ VTUAD ตาม AC4

## ตาราง validation (1 − RMSE ของ twin ที่เทรนบน split train, CI 95% จาก two-way cluster bootstrap)

| ชุด | c01 twin (v6-mix) [CI 95%] | c02 twin (v4-prior) [CI 95%] | GBDT v6-mix | baseline constant | baseline physics |
|---|---|---|---|---|---|
| v1-base/period | 0.9529 [0.9403, 0.9627] | 0.9409 [0.9202, 0.9566] | 0.9108 | 0.6688 | 0.6136 |
| v1-base/station | 0.9199 [0.8997, 0.9415] | 0.9079 [0.8838, 0.9332] | 0.8971 | 0.6676 | 0.7098 |
| v2-trajectory/period | 0.9339 [0.9209, 0.9440] | 0.8957 [0.8743, 0.9142] | 0.9012 | 0.6733 | 0.5658 |
| v2-trajectory/station | 0.9053 [0.8833, 0.9285] | 0.8452 [0.8234, 0.8671] | 0.8899 | 0.6710 | 0.6464 |
| v3-channel/period | 0.9375 [0.9195, 0.9542] | 0.8814 [0.8537, 0.9099] | 0.9013 | 0.6742 | 0.6108 |
| v3-channel/station | 0.9071 [0.8833, 0.9319] | 0.8439 [0.8090, 0.8767] | 0.8954 | 0.6621 | 0.7187 |
| v4-prior/period | 0.9577 [0.9395, 0.9729] | 0.9594 [0.9331, 0.9781] | 0.9217 | 0.6274 | 0.5206 |
| v4-prior/station | 0.9098 [0.8770, 0.9549] | 0.9174 [0.8838, 0.9626] | 0.8977 | 0.6247 | 0.6475 |
| v5-data/period | 0.9403 [0.9249, 0.9528] | 0.9137 [0.8842, 0.9397] | 0.9070 | 0.6715 | 0.6808 |
| v5-data/station | 0.9193 [0.9076, 0.9322] | 0.9091 [0.8943, 0.9240] | 0.8899 | 0.6732 | 0.7043 |
| v6-mix/period | 0.9361 [0.9203, 0.9488] | 0.8921 [0.8716, 0.9135] | 0.9009 | 0.6326 | 0.5906 |
| v6-mix/station | 0.9093 [0.8954, 0.9231] | 0.8524 [0.8281, 0.8762] | 0.8860 | 0.6277 | 0.6454 |
| **เฉลี่ย 12 ชุด** | **0.9274** | **0.8966** | **0.8999** | 0.6562 | 0.6379 |

โมเดลที่ลองทั้งหมด 10 ตัว (GBDT 6 ตัว, GBDT ทดสอบ pipeline 1 ตัว, NN pilot และ twin 2 ตัว) พร้อม CI, AUC, ตารางข้าม variant และผลรายสถานีอยู่ใน `reports/s2_r1.md`

## Evidence — หลักฐาน (ผลลัพธ์จริง ไม่ใช่คำกล่าวอ้าง; ผลเต็มที่ `scratch/s2r1/verify.txt`)
- C1: `./run python -m vnoise.submit validate candidates/<cid>/submission.csv` → `PASS candidates/c01-nn-v6mix/submission.csv rows=1500 sha256=048ae1da…` และ `PASS candidates/c02-nn-v4prior/submission.csv rows=1500 sha256=6a174245…` ✅
- C2: `./run python -m vnoise.checks repro` → `PASS c01-nn-v6mix: 1500 rows, largest difference 0 (tolerance 1e-06)`, `PASS c02-nn-v4prior: … largest difference 0` และ `./run python -m vnoise.checks.repro <cid>` ต่อตัวได้ผลเดียวกัน (คำสั่งต่อ cid ต่างจาก prompt ดูข้อ Deviations) ✅
- C3: `./run pytest tests/test_firewall.py -q` → `11 passed` ✅
- C4: `./run python -m vnoise.checks candidates` → `PASS c01-nn-v6mix: variants ['v6-mix'], decision D-021` และ `PASS c02-nn-v4prior: variants ['v4-prior'], decision D-022` (D-021 commit e0eb918 ก่อน card 759fcf4; D-022 commit 63f1e6e ก่อน card 8e3e63d; ทั้งสองอยู่ใน `train_commit` ของ card) ✅
- C5: check เดียวกัน → `calibration_split` ชี้ไปที่ `data/processed/val` และ `ledger reads in code (src/), configuration (configs/) and cards: none` ✅
- C6: `reports/s2_r1.md` → `C6 for c01-nn-v6mix: PASS (12/12 sets)` และ `C6 for c02-nn-v4prior: PASS (12/12 sets)` (ส่วนต่างต่ำสุดเหนือ baseline ที่ดีกว่า 0.188 และ 0.125; รอบที่ 1 จึงไม่มีการเทียบกับ candidate ก่อนหน้า) ✅
- C7: `./run python -m vnoise.checks deps` → exit 0; `denied packages (AutoML, paid-service or API clients): none` (เพิ่ม scikit-learn 1.9.1 จาก PyPI) ✅
- C8: เสนอ 2 ตัว ไม่เกินเพดาน 2 ของวันที่ 8 ธ.ค.; สถานะ H1 อยู่ด้านบน ✅
- ทั้งระบบ: `./run pytest -q` → `358 passed`; `./run python -m vnoise.checks all` → candidates, deps, firewall, repro, s0, s1 PASS; ไฟล์ที่ต้องคงไว้ตามเดิมไม่เปลี่ยน (`git diff --stat 692c96b -- SPEC.md chain/FACTS.md src/vnoise/{reference,io,infer,submit,sim,splits,eval,baselines}* configs/variants data/processed/val candidates/c00-constant` ว่าง)
- ผู้ตรวจอิสระ (subagent Opus 5.5 อ่านอย่างเดียว หนึ่งตัวตามที่ prompt อนุญาตไม่เกิน 2): c01 และ c02 ผ่านทั้ง 7 ข้อ (validator, การสร้างซ้ำ, firewall และ deps, ลำดับ commit, card เทียบ run.json และ twin, การค้นตัวอ่านและ ledger, การอ่าน `predict.py`); คำนวณคะแนนของ twin, การทำนายของ GBDT 6 ตัว, baseline และกฎเลือกคู่ซ้ำจาก weights ได้ตรงทุกค่า; ข้อเสนอ 2 ข้อจากการตรวจ c01 แก้แล้วที่ commit 3efb707; ข้อสังเกตที่ไม่กันงาน: คำอธิบายใน D-022 ว่า twin ของ c02 ต่ำกว่า c01 'บนชุดของ v2, v3 และ v6' ไม่ครบ ที่ถูกคือต่ำกว่าใน 10 จาก 12 ชุด (ไม่ได้แก้ D-022 เพราะ card อ้างถึงแล้ว) รายงานที่ `scratch/s2r1/independent_check.md` ✅

## What changed — สิ่งที่เปลี่ยน
- `src/vnoise/features.py` — feature 199 ตัวของ GBDT, input ของ NN, น้ำหนักพลังงานและสัดส่วนที่เติมราย cell
- `src/vnoise/models/{nn,gbdt}.py` — TF-Mixer พร้อม mask และหัวราย cell (share = Σ f̂·w); HistGradientBoosting
- `src/vnoise/train.py`, `src/vnoise/train_report.py` — การเทรนด้วยข้อมูลสดจาก simulator, การประเมิน, กฎเลือกคู่, card, รายงาน
- `src/vnoise/predict.py` — inference บน CPU ที่อ่านไฟล์ test ผ่าน `vnoise.infer.load_test` เท่านั้น
- `src/vnoise/checks/{candidates,repro}.py` — check ของ C2, C4, C5
- `configs/models/{gbdt-hgb,nn-tfmixer}.yaml`, `candidates/c01-nn-v6mix/`, `candidates/c02-nn-v4prior/`, `reports/s2_r1.md`, test ใหม่ 7 ไฟล์, `pyproject.toml` และ `uv.lock` (scikit-learn), รายการ D-020 ถึง D-022

## Findings that affect later stages — ข้อค้นพบที่กระทบ stage ถัดไป
- NN ดีกว่า GBDT ทุกชุด (เฉลี่ย 0.9274 เทียบ 0.8999); ทุกโมเดลได้ชุด station ต่ำกว่าชุด period ราว 0.03 และสถานี 9 อ่อนที่สุด
- NN ยังดีขึ้นจนถึง step สุดท้าย และ GBDT ใช้ครบ 1,000 ต้น การขยาย (step, seed, ensemble ในนิยามเดิม) น่าจะได้ผลเพิ่ม แต่ต้องประกาศใน DECISIONS ก่อน
- ตัวเลขอ้างอิงสำหรับ C6 ของรอบที่ 2 (twin ของ c01 บนชุด variant รวม): v6-mix/period 0.9361 ครึ่งความกว้าง CI 0.0143, v6-mix/station 0.9093 ครึ่งความกว้าง 0.0139

## Deviations from spec — สิ่งที่ต่างจาก spec
- คำสั่ง C2 ต่อ cid: runner ของ S0 ส่งอาร์กิวเมนต์ให้ check ไม่ได้ จึงใช้ `./run python -m vnoise.checks repro` และ `./run python -m vnoise.checks.repro <cid>` แทน `./run python -m vnoise.checks repro <cid>` ตามที่ผู้ใช้เลือกตอนวางแผน (D-020 ข้อ 10)
- การอัปโหลดทำโดย session ตามคำสั่งของผู้ใช้ในแชต (ดูหัวรายงาน)
- ตัวสร้างข้อมูลของ NN เป็น thread แทน process ที่ D-020 เขียนไว้ เพราะ sandbox ปฏิเสธ process pool (บันทึกใน D-021) ลำดับข้อมูลยังคงที่ตาม seed

## Blocked / waiting on — ติดอยู่ที่ใคร (เจ้าของ)
- ไม่มี

## External content used — เนื้อหาภายนอกที่ใช้
- none (รอบนี้ไม่ได้อ่าน BRIEF หรือหน้าเว็บเพื่อออกแบบ; ข้อมูล VTUAD และพื้นหลังแอฟริกาใต้ใช้ผ่าน simulator ของ S1)

## Spot-checks for you — จุดให้คุณสุ่มตรวจ (ไม่เกิน 3 ข้อ ราว 2 นาที)
1. `./run python -m vnoise.checks candidates repro` ต้องพิมพ์ PASS ทั้ง c01 และ c02 (ราว 20 วินาที)
2. เปิด `candidates/c01-nn-v6mix/card.yaml` ดูว่า `decision: D-021`, `variant_ids: [v6-mix]` และ `calibration_split` ชี้ไปที่ `data/processed/val`
3. `git log --oneline -- chain/DECISIONS.md candidates/` เพื่อดูว่า commit ของ D-021 และ D-022 มาก่อน commit ของ card แต่ละใบ
