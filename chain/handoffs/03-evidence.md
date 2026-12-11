---
stage: W1-evidence
self_checks: PASS     # ผลของ check ที่ session นี้รันเอง (ผลลัพธ์จริงอยู่ใต้ Delivered); คำตัดสินของ gate อยู่ใน ledger และ chain/gates/ ไม่ใช่ที่นี่
checkpoint: w1-done-2   # tag ที่ session นี้ใส่บน commit ที่มี handoff นี้ (w1-done-1 คือ snapshot ก่อนเพิ่มคะแนนของ c00 และ c07)
artifacts:
  - {path: "writeup/RESULTS.md", what: "ตัวเลขทุกตัวที่ write-up จะอ้าง 14 หัวข้อ (0 ถึง 13) สร้างจากไฟล์ผลลัพธ์ด้วยสคริปต์ ไม่พิมพ์ด้วยมือ", verified_by: "./run python writeup/code/check_results.py → PASS; ./run python writeup/code/check_numbers.py → checked 3223 numbers, dates and times, PASS"}
  - {path: "writeup/results/ (51 ไฟล์)", what: "ตาราง CSV และ JSON ของหลักฐานทุกข้อ รวม snapshot ของค่าที่สกัดจาก ledger และ git log กับ cache_manifest.csv", verified_by: "./run python writeup/code/run_all.py → all 71 files match writeup/MANIFEST.csv, exit 0"}
  - {path: "writeup/figures/ (9 รูป × PDF และ PNG)", what: "รูปของหลักฐาน ข้อความภาษาอังกฤษ มีชื่อแกน หน่วย และแถบมาตราส่วนของแผนที่", verified_by: "run_all.py (SHA-256 ตรง MANIFEST ทั้งสองรอบ); เปิดดูทุกรูป; visualization review P0 ไม่พบข้อบกพร่อง"}
  - {path: "writeup/MANIFEST.csv", what: "path และ SHA-256 ของ 71 ไฟล์ (results 51, figures 18, RESULTS.md และ MODEL.txt)", verified_by: "run_all.py รันซ้ำสองรอบได้ไฟล์ตรงกันทุกไฟล์"}
  - {path: "writeup/MODEL.txt", what: "candidate ของ write-up (c07) กฎที่ใช้เลือก และสูตรของมัน", verified_by: "ค่า 0.8883 ตรงตาราง Per variant ของ reports/s2_r4.md"}
  - {path: "writeup/code/ (304 KB)", what: "build_cache.py, run_all.py, evidence_{sources,tables,figures,results_md,paths}.py, check_results.py, check_numbers.py, README.md, requirements.txt", verified_by: "./run pytest tests/test_writeup_code.py -q → 32 passed; du -sh writeup/code → 304K"}
  - {path: "src/vnoise/analysis/", what: "holdout (การออกแบบ), fit (เทรนโมเดล held-out), controlled, uncertainty, perturb (ablation และการตรวจเสริมของ S2.4), realdata, interpret", verified_by: "./run pytest tests/test_analysis_*.py tests/test_writeup_holdout.py -q → ผ่าน (อยู่ใน 655 passed)"}
  - {path: "tests/test_writeup_holdout.py และ tests/test_analysis_*.py, tests/test_writeup_code.py", what: "test ใหม่ของ stage นี้ 8 ไฟล์", verified_by: "./run pytest tests/test_writeup_holdout.py -q → 21 passed"}
  - {path: "scratch/w1/independent_check.md, independent_check_brief.md, independent_check_followup.md, independent_check_2.md, independent_check_2_followup.md (commit ด้วย git add -f)", what: "รายงานของผู้ตรวจอิสระสองรอบ (Opus 5.5 อ่านอย่างเดียว): รอบแรกทั้งเอกสาร รอบสองเฉพาะหัวข้อที่เปลี่ยนหลังเพิ่มคะแนนของ c00 และ c07 พร้อมสิ่งที่แก้ตามข้อค้นพบ", verified_by: "ข้อค้นพบ 6 จุดของรอบแรกและ 5 จุดของรอบสองตรวจกับไฟล์ต้นทางก่อนแก้; test ถดถอย 6 ข้อใน tests/test_writeup_code.py"}
  - {path: "artifacts/writeup/ (นอก git, 135 ไฟล์ 212.5 MB)", what: "cache: โมเดล held-out, ชุดควบคุม 16 ชุด, หน้าต่างจริง 42,097 หน้าต่าง, ผลทำนาย, สำเนา twin 9 ตัว", verified_by: "run_all.py ตรวจ SHA-256 ทุกไฟล์กับ writeup/results/cache_manifest.csv ก่อนสร้างตาราง → every file matches"}
decisions: [D-036, D-037, D-038]
assumptions:
  - "ผลแบบควบคุมวัดการกู้คืนการเติมที่ simulator ของเราสร้าง ไม่ใช่พลังงานของเรือจริง และไม่ใช่ค่าประมาณของคะแนนบนชุดที่ใช้ให้คะแนน"
  - "หน้าต่างที่ไม่มีการเติมในชุดควบคุมถูกให้ target เป็น 0 ทั้งที่เป็นการบันทึกจริงซึ่งอาจมีเสียงเรือ"
  - "พิกัดสถานีเป็นค่าทำงานจาก stations.csv (สถานี 13 มีสองพิกัด) และเส้นชายฝั่งในแผนที่เป็นเส้นร่างจากจุดที่พิมพ์เอง 54 จุด ใช้บอกทิศทางเท่านั้น"
  - "นาฬิกาของ export ยังไม่ได้ยืนยัน time zone: ชั่วโมงและวันในสัปดาห์ไม่ใช่เวลาท้องถิ่นที่ยืนยันแล้ว"
  - "ตารางคะแนน public เป็น snapshot ของ ledger ณ 2026-12-11 12:10 UTC: มี 8 ตัว (c00-constant และ c01 ถึง c07); c08 ยังไม่มีบรรทัด H2"
  - "ค่า 0.753867825 ของ F-42 คือแถว benchmark ของ leaderboard ไม่ใช่คะแนนของค่าคงที่ share 0.1 (ค่าคงที่นั้นได้ 0.788895253) ว่าแถว benchmark คือไฟล์แบบใดไม่มีระบุใน FACTS"
  - "โมเดล held-out เป็นสูตรของ c07 ที่เทรนใหม่ด้วยข้อมูลน้อยกว่า (216 clip จาก 80 hull) หนึ่ง seed ไม่ใช่ weights ที่อัปโหลด"
open_issues:
  - {issue: "c00-constant (share 0.1 ทุกหน้าต่าง) ได้ public 0.788895253 สูงกว่าโมเดลทั้ง 7 ตัวที่อัปแล้วและสูงกว่าแถว benchmark 0.753867825 ซึ่ง D-104 ใช้เป็นเกณฑ์ของช่อง final ที่สอง; write-up ต้องรายงานข้อนี้ตรง ๆ (อยู่ใน RESULTS.md หัวข้อ 9 แล้ว)", severity: high, owner_stage: "ผู้ใช้กับ planner (D-104); W2 (รายงานในบทความ)"}
  - {issue: "c08 ยังไม่มีบรรทัด H2 (gate report ของ S2.4 เสนอให้อัปด้วยโควตาของวันที่ 12 ธ.ค. UTC) ถ้าต้องการให้อยู่ใน write-up ต้องรัน ./run python writeup/code/run_all.py --refresh-sources --write-manifest อีกครั้งแล้ว commit ซึ่งอยู่นอกขอบเขตเขียนของ W2", severity: low, owner_stage: "ผู้ใช้"}
  - {issue: "W1 จบหลังเวลา 18:00 น. ของ 2026-12-11 ที่ ledger กำหนด (จบราว 19:00 น.) เวลาของ W2 และ reviewer จึงเหลือน้อยลง", severity: medium, owner_stage: "ผู้ใช้"}
  - {issue: "ผู้ตรวจอิสระตรวจสิ่งที่เห็นในรูปไม่ได้ (สี รูปร่าง marker แผงขยาย เส้นชายฝั่ง) และไม่ได้ตรวจแหล่งนอก writeup/results/ (ledger, reports/s2_r2.md) ส่วนนี้ตรวจโดย session นี้เองด้วยการเปิดดูรูปทุกรูปและอ่านรายงานของรอบที่ 2", severity: low, owner_stage: "reviewer ของ W2"}
  - {issue: "คำตอบของผู้จัดต่อ U2 (กระทู้ 37302) ยังไม่มีใน ledger ตาราง timeline จึงเขียนว่ายังไม่มีคำตอบ ณ snapshot", severity: low, owner_stage: "ผู้ใช้"}
  - {issue: "รูปเส้น profile ของ interpretability (แผง a, b) ไม่มีช่วงความเชื่อมั่น มีเฉพาะค่าสหสัมพันธ์ในตาราง", severity: low, owner_stage: W2}
  - {issue: "uncertainty.py ถูกเขียนก่อน test ของมัน (ผิดลำดับ test-first หนึ่งโมดูล) test มีครบและผ่าน", severity: low, owner_stage: W1}
plan_changes: []
external_content: none
---
# Handoff W1-evidence → W2

**ผลสำคัญ**
- ชุดหลักฐานของ write-up เสร็จและสร้างซ้ำได้: `./run python writeup/code/run_all.py` สร้างตาราง 51 ไฟล์ รูป 9 รูป และ `writeup/RESULTS.md` จาก cache แล้วเทียบ SHA-256 กับ `writeup/MANIFEST.csv` ครบ 71 ไฟล์
- โมเดล held-out (สูตรของ c07 เทรนใหม่โดยไม่มีสถานี 2 กับ 6, ไม่มีสัปดาห์ที่กันไว้ของสถานี 1, 4, 5, 7 และไม่มี hull ที่กันไว้ 37 ลำ) กู้คืนการเติมที่รู้ค่าบนพื้นหลังและ hull ที่ไม่เคยเห็นได้: 1 − RMSE 0.9062 [0.8959, 0.9153] บน `v6-mix` และ 0.87 ถึง 0.92 บน variant ทั้ง 8 ตัว เทียบ baseline 0.55 ถึง 0.70
- บนข้อมูลจริงที่ไม่ได้เติม 42,097 หน้าต่าง ค่าทำนายต่ำ (ค่าเฉลี่ย share 0.037; 9.2% ของหน้าต่างได้ ≥ 0.1) ไม่มี label จึงให้คะแนนไม่ได้ รายงานเป็นกิจกรรมเสียงเชิงสัมพัทธ์
- ข้อจำกัดหลักที่หลักฐานแสดงเอง
  - โมเดลอาศัยความต่างภายในหน้าต่าง: การเติมที่คงที่ตลอด 15 นาทีและมีรูปสเปกตรัมของพื้นหลังทำให้ได้ 0.5191 (AUC 0.515) ต่ำกว่าค่าคงที่ที่ดีที่สุด 0.6281
  - โมเดลที่อัปแล้วทั้ง 7 ตัว (c01 ถึง c07) ได้คะแนน public 0.650 ถึง 0.687 ต่ำกว่าแถว benchmark 0.7539 ขณะที่ validation ของเราได้ 0.82 ถึง 0.89: คะแนน validation ของเราไม่ใช่ค่าประมาณของคะแนนบนชุดที่ใช้ให้คะแนน และสาเหตุยังไม่รู้
  - ค่าคงที่ `c00-constant` (share 0.1 ทุกหน้าต่าง) ได้ public 0.7889 สูงกว่าทุกโมเดลและสูงกว่าแถว benchmark ทั้งที่บน validation ของเรามันได้เพียง 0.5510: ลำดับของค่าคงที่กับโมเดลกลับกัน รายงานตามที่สังเกต ไม่ประมาณหรือปรับสิ่งใดจากคะแนนนี้ (D-038)
- หลัง stage จบครั้งแรก (tag `w1-done-1`) ผู้ใช้แจ้งว่าบันทึกบรรทัด H2 ของ `c00-constant` และ c07 แล้ว จึงอ่าน ledger ซ้ำและสร้างตารางใหม่ (tag `w1-done-2`): ตารางคะแนน public มี 8 ตัว เหลือ c08 ที่ยังไม่มีบรรทัด H2

คำนำหน้าคำสั่ง: รันจาก root ของ repo ด้วย `./run <คำสั่ง>` (= `uv run --locked`)

## Delivered — สิ่งที่ส่งมอบ

### ก่อน start check และ start check

| ข้อ | คำสั่งหรือสิ่งที่ทำ | ผล |
|---|---|---|
| ก่อนเริ่ม | commit ไฟล์ของ planner 6 ไฟล์บน `main` ตามเดิมทุกตัวอักษร (`RUN.md`, `PROMPT-LOG.md`, `chain/prompts/W1.md`, `chain/prompts/W2.md`, `chain/DECISIONS.md`, `chain/LEDGER.md`) | commit a2a20a9 |
| 1 | `./run python -m vnoise.checks candidates`; `./run pytest -q` | c00-constant, c01 ถึง c08 PASS, `[PASS] candidates` (`scratch/w1/start_candidates.txt`); `538 passed` (`scratch/w1/start_pytest.txt`); เพิ่มบรรทัด "S2.4 script gate: PASS 2026-12-11" ใน ledger (40703b6) |
| 2 | เลือก candidate ของ write-up: ค่าเฉลี่ย 1 − RMSE ของ twin บนชุด period และ station ของ `v8-mix-relchan` สูงสุดในตาราง "Per variant" ของ `reports/s2_r4.md` | c07 (ensemble ของ nn-tfmixer-rel กับ gbdt-hgb บน `v6-mix`, D-034) ได้ 0.8883 (period 0.8900, station 0.8867) ลำดับถัดไป 0.8852 และ 0.8783; บันทึกที่ `writeup/MODEL.txt` |

เรื่อง `plan_changes` ของ `chain/handoffs/02-model-r4.md`: ทำตามที่ผู้ใช้แจ้ง คือถือ D-105 (ไม่แก้ variant และการเลือก λ) และไม่รอเรื่องนี้

### เกณฑ์ C1 ถึง C7 (คำสั่งและผลลัพธ์จริง)

รันบน `main` ที่สถานะสุดท้าย (merge 61fd0c8 ซึ่งมีคะแนนของ c00 และ c07 และการแก้ตามผู้ตรวจอิสระรอบสองแล้ว) ผลลัพธ์เต็มเก็บที่ `scratch/w1/final2_c1.txt` ถึง `final2_c7_pytest.txt`; การรันชุดเดียวกันบน merge ครั้งแรก (150e4ec, tag `w1-done-1`) ผ่านครบเช่นกันและเก็บที่ `scratch/w1/final_c*.txt`

| เกณฑ์ | คำสั่ง | ผลลัพธ์จริง |
|---|---|---|
| C1 | `./run python writeup/code/run_all.py` | `cache: every file matches writeup/results/cache_manifest.csv` · `sources: using the snapshot files in writeup/results` · `tables: done after 17 s` · `figures: done after 20 s` · `MANIFEST: all 71 files match writeup/MANIFEST.csv` · exit 0; รันซ้ำอีกสองรอบบน branch ได้ผลเดียวกัน และรันในสำเนาเปล่าที่ไม่มี `.git` ได้ผลเดียวกัน (`scratch/w1/final_bare_copy.txt`) |
| C2 | `./run python writeup/code/check_results.py` | `found` ครบ 11 หัวข้อ (held-out design 29 แถว, controlled evidence 100, real unaugmented data 37, case studies 6, controls 42, site-level map 34, uncertainty 4, interpretability 61, public score 18, timeline of plan change 21, limitations) · `writeup/code: 0.28 MB (limit 10 MB)` · `PASS` · exit 0 |
| C3 | `./run python writeup/code/check_numbers.py` | ทุกหัวข้อ `ok` · `checked 3223 numbers, dates and times against writeup/results/` · `PASS` · exit 0 |
| C4 | `./run pytest tests/test_firewall.py -q` และ `grep -rIl 'Test\.csv' writeup/results writeup/figures writeup/code writeup/RESULTS.md \| wc -l` | `11 passed in 2.02s`; จำนวนไฟล์ที่อ้างชื่อไฟล์ที่ใช้ให้คะแนน: 0 (check_results.py ตรวจข้อนี้ซ้ำด้วย) |
| C5 | `./run pytest tests/test_writeup_holdout.py -q` | `21 passed in 3.24s` (รวมการสร้างหน้าต่างเทรนชุดแรกซ้ำแล้วตรวจว่าไม่มีสถานี ช่วงเวลา หรือ hull ที่กันไว้ และช่องว่างจากชุดเทรนอย่างน้อย 24 ชั่วโมง) |
| C6 | `du -sh writeup/code` | `304K	writeup/code` |
| C7 | `./run python -m vnoise.checks all`; `./run pytest -q` | `[PASS] candidates` · `[PASS] deps` · `[PASS] firewall` · `[PASS] repro` · `[PASS] s0` · `[PASS] s1` · `[PASS] s1b` · exit 0; `655 passed, 1 warning in 43.78s` |

สิ่งที่ยังไม่ได้ตรวจ: การสร้าง cache ใหม่ทั้งหมดจากศูนย์ (`build_cache.py train` แล้ว `all`) รันครั้งเดียวใน session นี้ ไม่ได้รันซ้ำเพื่อเทียบ SHA-256 ของ weights; การเทรนซ้ำบนเครื่องอื่นอาจได้ weights ที่ต่างในหลักทศนิยมท้าย ๆ ซึ่ง `run_all.py` จะรายงานว่า cache ไม่ตรง `cache_manifest.csv`

### การออกแบบ held-out และการเทรน (งานข้อ 1; D-036 ประกาศและ commit ที่ c6b234a ก่อนเทรน)

- สถานีที่กันไว้ทั้งสถานี: 2 (Durban) และ 6 (Riy Banks) ซึ่งใช้ recorder ตัวเดียวกันที่ไม่มีสถานีอื่นใช้ ฝั่งที่กันไว้จึงไม่มี recorder ร่วมกับชุดเทรน
- ช่วงเวลาที่กันไว้: 20% ของบล็อก 7 วันที่สถานี 1, 4, 5, 7 (22, 2, 8 และ 4 บล็อก) วันแรกและวันสุดท้ายของบล็อกเป็นวันกั้น หน้าต่างที่กันไว้จึงห่างจากชุดเทรนอย่างน้อย 24 ชั่วโมง
- Hull ที่กันไว้: 37 ลำ (144 clip) เหลือเทรน 80 ลำ (216 clip); hull validation เดิม 61 ลำไม่ใช้เทรนเช่นกัน
- ชุดเทรนของโมเดล held-out: 841,930 anchor ของสถานี 1, 3, 4, 5, 7; SHA-256 ของการออกแบบ 7759434024236cbc0801740040f0c59704ef6496d358bd9d01f6b465acc609df
- การเทรน (CPU ตามสูตรเดิม ทีละงาน): gbdt-hgb 88.7 วินาที, nn-tfmixer-rel 2,386.8 วินาที รวม 2,475.5 วินาที (ราว 41 นาที จากงบ 2 ชั่วโมง) สมาชิกทั้งสองเทรนที่ commit cb24b2b ด้วย working tree สะอาด; λ = 1.0 จาก card; μ = 0.3506 (ค่าเฉลี่ย share ของหน้าต่างเทรนของโมเดลนี้เอง)
- ไม่มีการ tune ใน stage นี้: สูตร hyperparameter และ λ เป็นของ candidate; ค่าของ baseline fit บนชุดเทรนของ W1 เท่านั้น
- ชุดที่ใช้เลือกโมเดลมาแล้ว (split `station` และ `period` ของ D-010 กับ hull validation เดิม) รายงานแยกในทุกตารางและรูป ไม่นับเป็นส่วนที่กันไว้

### รูป ตาราง ข้อความหลักที่แต่ละชิ้นรองรับ และสิ่งที่ไม่รองรับ

ตัวเลขทั้งหมดอยู่ใน `writeup/RESULTS.md` หัวข้อที่ระบุ และหัวข้อ 13 ของไฟล์นั้นมีคำบรรยายของทุกรูปเป็นข้อความ (ใช้เป็นฐานของ caption ได้)

| ชิ้น (หัวข้อใน RESULTS.md) | ข้อความหลักที่รองรับ | สิ่งที่ไม่รองรับ |
|---|---|---|
| `fig_holdout_design` กับตาราง `holdout_design.csv`, `controlled_sets.csv` (หัวข้อ 1) | วันใดของสถานีใดใช้เทรน กันไว้ หรือเคยใช้เลือกโมเดล; สถานี 2 และ 6 ไม่มีวันเทรนเลย; ตัวระบุหน้าต่างทุกหน้าต่างอยู่ใน `heldout_windows_controlled.csv` และ `heldout_windows_real.csv` | สถานีที่กันไว้เป็นตัวแทนของชายฝั่งทั้งหมด (เลือกด้วยเหตุผลของการออกแบบ ไม่ได้สุ่ม และมีเพียง 2 + 4 สถานี) |
| `fig_controlled` กับ `controlled_metrics.csv`, `controlled_by_bin.csv`, `calibration_line.csv` (หัวข้อ 2) | บนพื้นหลังและ hull ที่กันไว้ โมเดลได้ 1 − RMSE 0.9062 [0.8959, 0.9153] และ AUC 0.934 บน `v6-mix`; 0.8906 บน `v8-mix-relchan`; 0.8735 ถึง 0.9159 บน variant ทั้ง 8 ตัว; RMSE 0.089 ถึง 0.097 ทุกช่วงของ share จริง; เส้น calibration ชัน 1.05 | ความแม่นยำบนพลังงานเรือจริง หรือบนชุดที่ใช้ให้คะแนน (วัดเฉพาะการเติมของ simulator) |
| ตาราง `controlled_largest_errors.csv`, `controlled_no_addition.csv` (หัวข้อ 2) | ความผิดพลาดที่ใหญ่ที่สุดของชุดสถานีที่กันไว้ 7 จาก 10 อันดับเป็นหน้าต่างที่ไม่มีการเติมแต่โมเดลทำนายสูง; บนหน้าต่างที่ไม่มีการเติม โมเดลทำนาย ≥ 0.3 ใน 1.7% ของหน้าต่าง | อัตรา false alarm บนเสียงที่ไม่มีเรือ (พื้นหลังเป็นการบันทึกจริงที่อาจมีเรือ จึงวัดไม่ได้) |
| `fig_real_station`, `fig_real_time` กับ `real_by_station.csv`, `real_by_hour.csv`, `real_by_weekday.csv`, `real_sample_summary.csv` (หัวข้อ 3) | บนข้อมูลจริง 42,097 หน้าต่างของ 10 สถานี ค่าเฉลี่ย share ที่ทำนายรายสถานีอยู่ที่ 0.006 ถึง 0.063; ฝั่งที่กันไว้กับฝั่งที่เคยใช้เลือกโมเดลของสถานีเดียวกันให้ค่าใกล้กันที่สถานีที่มีข้อมูลมาก (Richards Bay 0.025 กับ 0.023; St Croix 0.025 กับ 0.024) และช่วงความเชื่อมั่นซ้อนกันที่ Bird Island กับ St Francis; ช่วงความเชื่อมั่นของชั่วโมงที่ค่าสูงสุดอยู่เหนือของชั่วโมงที่ค่าต่ำสุดทั้งช่วงที่ 5 จาก 8 สถานี ส่วนวันในสัปดาห์เป็นเช่นนั้นที่ 1 จาก 5 สถานีที่ช่วงเชื่อถือได้ (`real_time_extremes.csv`) | ว่าค่าทำนายคือพลังงานเรือจริง; วัฏจักรรายวันของกิจกรรมเรือ (สองชั่วโมงที่เทียบถูกเลือกหลังเห็นค่า และ time zone ของนาฬิกา export ยังไม่ยืนยัน); รูปแบบรายวันที่สถานีเทรน (วันกั้นทำให้ขาดสองวันในสัปดาห์) |
| `fig_case_studies` กับ `case_studies.csv`, `case_windows.csv` (หัวข้อ 4) | สัญญาณราย band ของหน้าต่างวางคู่กับค่าทำนาย 6 กรณี: เหตุการณ์ชัด, กิจกรรมอ่อน, การรบกวนที่เป็นไปได้, ข้อมูลขาด, สมาชิกสองตัวขัดกัน และการเติมที่โมเดลพลาด (share จริง 0.852 ทำนาย 0.091) | ว่ากรณี "การรบกวน" ไม่ใช่เรือ (เลือกด้วยกฎทางสเปกตรัม ยังไม่ยืนยัน); ตัวตนของแหล่งเสียงในกรณีใด |
| `fig_controls` กับ `baseline_comparison.csv`, `ablations_mean.csv`, `contrast_probe_heldout_mean.csv`, `contrast_probe_mean.csv` (หัวข้อ 5) | โมเดลดีกว่า baseline ทั้งสาม (excess energy 0.6221, received level 0.6525, ค่าคงที่ 0.6280; ส่วนต่างเทียบ excess energy 0.2841 [0.2659, 0.3047]); โมเดลอาศัยความต่างตามเวลา: เฉลี่ยตามเวลาเหลือ 0.6713, สลับนาที 0.8293, การเติมคงที่ 0.6492, การเติมคงที่รูปพื้นหลัง 0.5191 (AUC 0.515); การตรวจเสริมของ S2.4 สร้างซ้ำได้จากโค้ดที่มี test | ว่าการเติมของชุดที่ใช้ให้คะแนนเป็นแบบที่ไม่มีความต่างภายในหน้าต่าง (เป็นสมมติฐานที่ยังไม่ได้ทดสอบ) |
| `fig_site_map` กับ `site_map.csv`, `site_coverage.csv` (หัวข้อ 6) | แผนที่ระดับสถานีของกิจกรรมเสียงเชิงสัมพัทธ์: ค่าเฉลี่ย share ที่ทำนาย 0.006 (Cape Recife) ถึง 0.063 (Fish Hoek) พร้อม CI, ระดับเสียงรวมแยกต่างหาก, จำนวนหน้าต่าง วัน และช่วงปี, สองพิกัดของสถานี 13, ไม่มี interpolation | ความดันสัมบูรณ์ ความน่าจะเป็น จำนวนหรือขนาดเรือ; การเทียบระดับเสียงรวมข้าม recorder; ภาพ ณ เวลาเดียวกัน (สถานีบันทึกคนละปี) |
| ตารางของหัวข้อ 7 (`controlled_metrics.csv`, `real_by_station.csv`) | ทุกช่วงความเชื่อมั่น resample ทั้งกลุ่มของการสังเกตซ้ำ (วันของพื้นหลัง × hull สำหรับชุดควบคุม; วันภายในสถานีสำหรับข้อมูลจริง) 1,000 รอบ | ความไม่แน่นอนจากการเลือกสถานี จาก seed ของการเทรน และจากช่องว่างกับชุดที่ใช้ให้คะแนน |
| `fig_interpretability` กับ `interpret_band_minute.csv`, `interpret_occlusion.csv`, `interpret_gbdt_groups.csv` (หัวข้อ 8) | การแบ่ง share ราย cell ของสมาชิกเครือข่ายตามพลังงานที่เติมจริง (สหสัมพันธ์มัธยฐานรายหน้าต่าง 0.978); การบัง band 31.6 ถึง 79.4 Hz ทำให้ RMSE เพิ่มมากที่สุด (0.061); สมาชิกต้นไม้พึ่งกลุ่ม spectral shape มากที่สุด (0.145) | ว่า feature เหล่านี้คือสาเหตุทางกายภาพของเสียงเรือจริง (วัดบนการเติมของ simulator) |
| `fig_public_vs_validation` กับ `public_vs_validation.csv`, `public_summary.json`, `rank_agreement.csv`, `gap_explanations.csv` (หัวข้อ 9) | โมเดลที่อัปแล้ว 7 ตัว (c01 ถึง c07) ได้ public 0.6500 ถึง 0.6866 (AUC 0.495 ถึง 0.543) ต่ำกว่าแถว benchmark 0.753867825 ทุกตัว ขณะที่ validation ได้ 0.8169 ถึง 0.8883; โมเดลของ write-up (c07) ได้ public 0.679822677 (AUC 0.5105) เทียบ validation 0.8883; ค่าคงที่ c00-constant (share 0.1) ได้ public 0.788895253 สูงกว่าทุกโมเดล แต่บน validation ของเราได้ 0.5510; อันดับของโมเดลตรงกัน 13 จาก 21 คู่บน `v8-mix-relchan`; จากคำอธิบาย 6 ข้อ: ตัดออก 3 ข้อ, ตัดออกในฐานะสาเหตุหลัก 1 ข้อ (channel ของชุด B), อธิบายได้ไม่พอด้วยตัวเอง 1 ข้อ (พื้นหลังที่แกว่งรายนาที: twin ตระกูลต้นไม้ตกถึง AUC 0.490 ถึง 0.682 แต่ตระกูลเครือข่ายยังได้ 0.901 ถึง 0.939), ยังเป็นสมมติฐาน 1 ข้อ | สาเหตุของช่องว่าง; ค่าเฉลี่ยหรือการกระจายของ share ของชุดที่ใช้ให้คะแนน (ไม่ประมาณจากคะแนนของค่าคงที่ ตาม D-038); ว่าแถว benchmark คือไฟล์แบบใด; คะแนน public ของ c08 (ยังไม่มีบรรทัด H2) |
| ตาราง `pc1_timeline.csv`, `variants_frozen_check.json`, `d102_outcome.csv` (หัวข้อ 10) | ลำดับเวลา UTC พร้อม commit: คะแนน public ชุดแรก (2026-12-08 15:39) → อนุมัติ PC1 (2026-12-09) → ประกาศ variant ชุด B (33c5c78) → ตรึงชุด validation ของชุด B (61bb33c, 2026-12-09T17:09:02Z) → reviewer ของ S1b PASS (985cc31) → เทรนครั้งแรกบนชุด B (2026-12-10T10:27:09Z) → อัปครั้งแรกของชุด B (2026-12-10 11:05) → อัป c00 และ c07 (2026-12-11 08:56; บรรทัด H2 บันทึก 12:04:04Z) → ประกาศการออกแบบ held-out ของ W1 (c6b234a, 2026-12-11T10:12:21Z); ไม่มี commit แตะไฟล์ variant หลังการตรึง (0 commit); candidate ที่เทรนบนชุด B ไม่ได้คะแนน public สูงกว่าตัวที่ดีที่สุดก่อนหน้า | เวลาของการอนุมัติ PC1 เป็นชั่วโมง (ledger บันทึกเฉพาะวันที่); ว่า session ของ W1 เห็นคะแนนของ c07 ก่อนออกแบบหรือไม่ พิสูจน์จากไฟล์ได้เพียงว่า snapshot แรกของ W1 มี 6 การอัปโหลดและบรรทัด H2 ถูกบันทึกหลัง stage จบ |

### การตรวจเพิ่มเติม

- `./run ruff check .` → All checks passed; `./run ruff format --check .` → ไฟล์ทั้งหมดจัดรูปแบบแล้ว
- path ที่ต้องคงไว้: `git diff --stat <commit ก่อน stage> -- SPEC.md chain/FACTS.md configs candidates src/vnoise` (ยกเว้น `src/vnoise/analysis`) → ว่าง
- ผู้ตรวจอิสระรอบแรก (subagent Opus 5.5 อ่านอย่างเดียว; prompt ของ stage อนุญาตไม่เกิน 2 ตัว และใช้ครบ 2 ตัว) เทียบตัวเลขและข้อความของ `writeup/RESULTS.md` ทั้งเอกสารกับไฟล์ต้นทาง: ไม่พบเซลล์ตารางใดไม่ตรงกับไฟล์ต้นทาง (เทียบราว 2,650 เซลล์ด้วยคีย์ของแถว และข้อความกับตัวเลขในประโยคราว 130 จุด รวมเวลา UTC กับ commit ของ timeline 11 รายการ) และพบข้อความ 6 จุดที่ไม่ตรงหรือแรงกว่าที่ตารางรองรับ ซึ่งตรวจกับไฟล์ผลลัพธ์แล้วแก้ทั้งหมด: (1) แถว "พื้นหลังที่แกว่งรายนาที" ของตารางคำอธิบายช่องว่างเขียนว่าไม่มี twin ใดตกถึง AUC 0.5 ทั้งที่ twin ของ c05 ได้ 0.490 แก้สถานะเป็น "อธิบายได้ไม่พอด้วยตัวเอง" พร้อมตัวเลขแยกตระกูล (2) คำว่า "ใกล้ 0.5" แก้เป็น "ใกล้หรือต่ำกว่า 0.5" (3) ตาราง controls ใช้ช่วงความเชื่อมั่นคนละวิธีกับหัวข้อ 2 แก้ให้ใช้ resample ชุดเดียวกัน ค่าจึงตรงกันทุกหลัก (4) เพิ่มหมายเหตุว่าการสลับนาทีในสองตารางสุ่มคนละครั้ง (5) ประโยคว่าความต่างรายชั่วโมงเล็กกว่าช่วงความเชื่อมั่นไม่จริงที่ 5 จาก 8 สถานี แก้เป็นตารางใหม่ `real_time_extremes.csv` พร้อมข้อความที่ตรง (6) คำอธิบายวันกั้นถูกอยู่แล้ว เพิ่มความชัดเรื่องหน้าต่างที่คร่อมเข้าไปในวันกั้น; รายงานอยู่ที่ `scratch/w1/independent_check.md` และสิ่งที่แก้อยู่ที่ `scratch/w1/independent_check_followup.md`
- ผู้ตรวจอิสระรอบสอง (subagent Opus 5.5 อ่านอย่างเดียว) ตรวจเฉพาะส่วนที่เปลี่ยนหลังเพิ่มคะแนนของ c00 และ c07 (หัวข้อ 9, 10, หนึ่งประโยคของหัวข้อ 11 และคำบรรยายรูปคะแนน public ในหัวข้อ 13) กับไฟล์ผลลัพธ์ บรรทัด H2 และ log ของ ledger และ git: 64 ข้อ ไม่พบตัวเลข วันเวลา commit หรือจำนวนใดไม่ตรง และพบถ้อยคำ 5 จุดซึ่งแก้แล้วทั้งหมด: (1) แถว `first_public_score` ของ timeline ลงเวลา 15:39 ให้การอัปโหลดทั้งสองของวันที่ 8 ธ.ค. ทั้งที่ตอนนั้นมีเพียง c01 บนหน้า Submissions แก้ให้แต่ละการอัปโหลดมีเวลาของตัวเองจาก log หรือระบุว่าไม่มีเวลา (2) ประโยคในหัวข้อ 11 ให้คะแนน public กับ twin ซึ่งไม่เคยอัป แก้เป็น candidate ที่ twin ของมันได้คะแนนสูง (3) ลำดับเหตุการณ์ล่าสุดเรียงไม่ตามเวลา แก้ให้เรียงตามเวลา (4) ประโยคว่าการอ่าน ledger ซ้ำเปลี่ยน "เฉพาะตารางของหัวข้อ 9 และ 10" แก้ให้ระบุทุกส่วนที่เปลี่ยน (5) คำบรรยายรูปเพิ่มว่าช่วง validation ของโมเดล 1 จาก 7 ตัวลงไปต่ำกว่าเส้นของค่าคงที่; รายงานอยู่ที่ `scratch/w1/independent_check_2.md` และสิ่งที่แก้อยู่ที่ `scratch/w1/independent_check_2_followup.md`
- Visualization review ของรูปทั้ง 9: สีของ mark ทุกสีมี contrast กับพื้นขาวอย่างน้อย 3:1 (น้ำเงิน 4.13, ส้ม 4.01, เทา 4.54 และ 3.03); ทุก series ต่างกันด้วยรูปร่างหรือตำแหน่งของ marker ด้วย ไม่ใช่สีอย่างเดียว; คู่สีแยกได้ในภาวะตาบอดสีทุกแบบที่ตรวจ; ทุกรูปมีคำบรรยายเป็นข้อความในหัวข้อ 13

## Facts the next stage can rely on — ข้อเท็จจริงที่ stage ถัดไปใช้ได้

- Script gate ของ W1 ที่ W2 รันซ้ำ: `./run python writeup/code/run_all.py` (ราว 40 วินาที, exit 0 เมื่อทุกไฟล์ตรง `writeup/MANIFEST.csv`), `./run python writeup/code/check_results.py`, `./run python writeup/code/check_numbers.py`
- `run_all.py` ต้องใช้: cache `artifacts/writeup/` (อยู่นอก git; ถ้าหาย สร้างใหม่ด้วย `build_cache.py train` ราว 41 นาที แล้ว `build_cache.py all`), ไฟล์ snapshot ใน `writeup/results/` (`public_scores.csv`, `pc1_timeline.csv`, `variants_frozen_check.json`, `sources.json`, `cache_manifest.csv`), `writeup/MODEL.txt` และ `candidates/*/card.yaml`; ไม่อ่าน ledger และไม่เรียก git เว้นแต่สั่ง `--refresh-sources`
- ทดสอบแล้วในสำเนาเปล่าใต้ `scratch/` ที่มีเพียง `src/vnoise/`, `writeup/`, `pyproject.toml`, `uv.lock`, `run`, `candidates/*/card.yaml` และ link ไปยัง `artifacts/` (ไม่มี `.git`, `chain/`, `configs/`, `data/`): `./run python writeup/code/run_all.py` → `MANIFEST: all 71 files match writeup/MANIFEST.csv`, exit 0 (รันบนสถานะสุดท้าย; สำเนาถูกลบแล้ว) แพ็กเกจโค้ดของ W2 จึงต้องมีอย่างน้อยรายการนี้
- ตัวเลขทุกตัวใน `writeup/RESULTS.md` พบในไฟล์ที่บรรทัด `Sources:` ของหัวข้อนั้นระบุ หรือใน `writeup/results/constants.json` ด้วยความละเอียดที่เขียน (ตรวจด้วย `check_numbers.py`)
- รูปกว้าง 5.9 นิ้ว (ความกว้างข้อความของ A4 ที่ขอบ 3 ซม.) ฟอนต์ 5.5 ถึง 8 pt; มีทั้ง PDF (ฟอนต์ฝังแบบ TrueType) และ PNG 300 dpi
- `writeup/results/` มีขนาด 10 MB เพราะไฟล์ตัวระบุหน้าต่างสองไฟล์ (6.7 และ 3.4 MB): แพ็กเกจโค้ดของ W2 ที่จำกัด 10 MB ไม่ควรใส่สองไฟล์นี้
- ชื่อที่ใช้ใน `writeup/RESULTS.md`: "held-out model" = โมเดลที่เทรนใหม่ของ stage นี้; "twin" = สูตรของ candidate ที่เทรนบน split `train` ของ D-010; "selection" = ชุดที่เคยใช้เลือก candidate; "excess energy" = physics baseline ของ S1; "received level" = baseline จากระดับเสียงรวมที่รับได้
- การแก้กฎหนึ่งข้อหลังเห็นรูปชุดแรก (D-037 ข้อ 1; บันทึกใน `writeup/RESULTS.md` หัวข้อ 4 ด้วย): กรณีศึกษาความผิดพลาดบนชุดควบคุมเปลี่ยนจาก "ค่าผิดพลาดสัมบูรณ์มากที่สุดบนชุด station" เป็น "การเติมที่โมเดลประเมินต่ำที่สุดในสองชุดของ `v6-mix`" เพราะหน้าต่างที่กฎเดิมเลือกไม่มีการเติมและพื้นหลังเป็นการบันทึกเดียวกับกรณีที่ 1; หน้าต่างนั้นยังอยู่ในตารางความผิดพลาดที่ใหญ่ที่สุดของหัวข้อ 2; กฎของกรณีจากข้อมูลจริงห้ากรณีคงเดิม
- ค่า 0.753867825 ใน `writeup/RESULTS.md` เรียกว่า "benchmark row of the public leaderboard" ไม่ใช่ค่าคงที่ของ starter notebook (D-038): ค่าคงที่ share 0.1 ของเราได้ 0.788895253 บทความจึงต้องไม่เขียนว่า benchmark คือค่าคงที่ 0.1
- การเพิ่มคะแนนของ c00 และ c07 เปลี่ยนเฉพาะตารางของหัวข้อ 9 และ 10 (ไฟล์ `public_*`, `rank_agreement.csv`, `d102_outcome.csv`, `pc1_timeline.csv`, `sources.json`, `variants_frozen_check.json`) กับประโยคหนึ่งประโยคในหัวข้อ 11 และคำบรรยายรูปหนึ่งรูปในหัวข้อ 13; ตารางของหัวข้อ 0 ถึง 8 ไม่เปลี่ยน
- ข้อแก้ของตาราง timeline: commit ของคำตัดสิน PASS ของ reviewer ของ S1b คือ 985cc31 (2026-12-10T09:17:00Z) ไม่ใช่ commit ของไฟล์ PC1 (147bfa9) ซึ่งตาราง Plan ของ ledger มีข้อความเดียวกันอยู่ก่อนแล้ว มี test ตรึงไว้

## Caveats and limitations — ข้อควรระวังและข้อจำกัด

รายการเต็มอยู่ใน `writeup/RESULTS.md` หัวข้อ 11 (15 ข้อ) ข้อที่ write-up ต้องเขียนตรง ๆ
- ไม่มี label ของเรือในข้อมูลที่เปิดเผย: ข้อมูลจริงให้คะแนนไม่ได้ และข้อมูลที่ไม่มี label ไม่ใช่ negative ที่ยืนยันแล้ว
- ไม่ใช้ AIS; ระดับเสียงไม่ได้ calibrate และเทียบข้าม recorder ไม่ได้; share ที่ทำนายไม่ได้ calibrate กับพลังงานเรือจริง
- คะแนน validation ของเราไม่ใช่ค่าประมาณของคะแนนบนชุดที่ใช้ให้คะแนน และสาเหตุของช่องว่างยังไม่รู้ การตรวจเสริมบอกได้เพียงว่าการเติมแบบใดทำให้ validation ของเรามีอาการเดียวกัน
- โมเดลตอบสนองต่อความต่างภายในหน้าต่าง: เรือที่นิ่งตลอด 15 นาที หรือแหล่งเสียงที่ขึ้นลงเหมือนการผ่านของเรือ แยกไม่ได้
- baseline แบบ excess energy ใช้อ้างอิงบนข้อมูลจริงของสถานี 3 และ 6 ไม่ได้ (ค่าเฉลี่ย 0.99 และ 0.98 ที่สองสถานีซึ่งทุกหน้าต่างมีนาทีขาด; กรณีศึกษาที่ 4 เป็นหน้าต่างหนึ่งที่นาทีแรกที่ดังถูกอ่านเป็นพลังงานที่เติม)
- สัดส่วน clip ที่กันไว้คือ 144 จาก 360 clip ของบทบาทเทรนเดิม มากกว่า 25% ที่ตั้งไว้ เพราะสอง label มี hull เดียวที่มี clip จำนวนมาก (กฎเดียวกับ D-010 และประกาศไว้ใน D-036 ข้อ 4)
- สิ่งที่แก้นอกรายการ "เขียนได้" ของ stage: `pyproject.toml` และ `uv.lock` (เพิ่ม matplotlib 3.11.2 ด้วย `uv add` ซึ่ง chain rules อนุญาต; `./run python -m vnoise.checks deps` ผ่าน)

## Not done / out of scope — ยังไม่ได้ทำหรือนอกขอบเขต

- ไม่ได้อ่านไฟล์ที่ใช้ให้คะแนนในรูปแบบใด และตารางของ stage นี้ไม่อ่านไฟล์ submission (มี test ตรึงไว้)
- ไม่ได้เขียนตัวบทความ caption หรือ macro ของตัวเลข (งานของ W2)
- ไม่ได้ทำหลาย fold ของการกันสถานี (งบเทรนพอสำหรับโมเดลเดียวพร้อมเวลาสำรอง ตาม D-036)
- ไม่ได้ทำช่วงความเชื่อมั่นของเส้น profile ราย band และรายนาทีในรูป interpretability
- ไม่ได้ประมาณค่าเฉลี่ยหรือการกระจายของ share ของชุดที่ใช้ให้คะแนนจากคะแนน public ของค่าคงที่ และไม่ได้เสนอค่าคงที่ค่าอื่น (D-038, D-104)
- ไม่ได้ดาวน์โหลดข้อมูลแผนที่ (นอก `compliance/sources.yaml`) เส้นชายฝั่งจึงเป็นเส้นร่าง
- ไม่ได้อัปโหลด โพสต์ หรือ push สิ่งใด

## Suggested first step for the next stage — ก้าวแรกที่แนะนำ

1. รัน script gate สามคำสั่งข้างบน แล้วเพิ่มบรรทัดคำตัดสินของ W1 ใน ledger
2. อ่าน `writeup/RESULTS.md` หัวข้อ 0, 1, 11 และ 13 ก่อน แล้วเลือกรูปสำหรับเนื้อหา 4 ถึง 6 หน้า: ข้อเสนอคือ `fig_controlled`, `fig_controls`, `fig_site_map`, `fig_public_vs_validation` ในเนื้อหา และ `fig_case_studies` (สูง 5 นิ้ว), `fig_interpretability`, `fig_holdout_design`, `fig_real_station`, `fig_real_time` ตามพื้นที่หรือใน appendix
3. ตารางคะแนน public เทียบ validation (หัวข้อ 9: 8 แถว รวมค่าคงที่) และตาราง timeline (หัวข้อ 10: 13 แถว) ต้องอยู่ในบทความทุกแถวตาม C8 ของ W2 และบทความต้องบอกตรง ๆ ว่าค่าคงที่ share 0.1 ได้คะแนน public สูงกว่าทุกโมเดล
