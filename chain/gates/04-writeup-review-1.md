# Review ของ stage W2 (04-writeup) ครั้งที่ 1

- Stage: W2 · งานที่ตรวจ: `main` ที่ tag `w2-done-1` (commit `9a2e6ad`; `git status --short` ว่างทั้งก่อนและหลังรันทุกคำสั่ง)
- ผู้ตรวจ: reviewer อิสระ (Opus 5.5, session ใหม่) · วันที่ 2026-12-11
- Artifacts ที่ตรวจ (ตาม handoff `chain/handoffs/04-writeup.md`): `writeup/final/paper.pdf` (242,407 ไบต์, SHA-256 `d6b8b0c9f655caf84d714bbc1fef6fc3f1b223f57c4044bf844fc27ba8702f47`), `writeup/final/code.zip` (4,742,428 ไบต์, SHA-256 `5b89c595138b8106aa78461676acf91664ac6cda5db887aa33f7ea7efd3d6573`), `writeup/final/FORM.md`, `writeup/tex/`, `writeup/checks/`, `writeup/final/{make_code_zip.py,make_form.py,PACKAGE_README.md}`
- สิ่งที่อ่าน: `SPEC.md`; `chain/FACTS.md` เฉพาะ F-32 ถึง F-38 และ F-40; `chain/prompts/W2.md` ส่วน "งานเสร็จเมื่อผ่านทุกข้อ" และงานข้อ 3 (เพราะ C5 อ้าง); `chain/DECISIONS.md` เฉพาะ D-101 (เพราะ C8 อ้าง); `writeup/RESULTS.md` (C3, C8); `compliance/DECLARATION.md` (C7); โค้ดของสคริปต์ตรวจเพื่อดูว่าตรวจอะไรจริง
- สิ่งที่ไม่ได้อ่าน: ส่วน Current state ของ ledger, gate report ของผู้สร้าง, ผลที่ handoff อ้าง, `scratch/w2/fresh_reader.md`, `scratch/w2/final_checks/`; ไม่ได้เปิด `data/raw/zindi/Test.csv`
- ผลลัพธ์เต็มของทุกคำสั่งอยู่ใน `scratch/w2/review-1/` (นอก git), ภาพทุกหน้าที่ `scratch/w2/pages/review/`, ภาพขยาย 4 เท่าของรูปและตารางที่ `scratch/w2/review-1/crops/`

## Verdict: pass

ทุกเกณฑ์ C1 ถึง C8 ผ่านเกณฑ์ขั้นต่ำ ไม่มีปัญหาที่กัน stage

## ผลต่อเกณฑ์

### C1 (AC9, F-32) รูปแบบของ PDF — ผ่าน (programmatic)

สิ่งที่เห็น: A4 ทุกหน้า คอลัมน์เดียว เนื้อหาหน้า 1 ถึง 6, References หน้า 7, Supplementary material หน้า 8 ถึง 9, รวม 9 หน้า ฟอนต์เนื้อหา NimbusRomNo9L-Regu (Times) 10 pt ภาพของหน้า 1 ถึง 9 ยืนยันว่าเป็นคอลัมน์เดียวและหัวข้อเป็นตัวหนาสีดำ ผมอ่านสคริปต์แล้ว: นับหน้าเนื้อหาถึงหัวข้อ References และไม่ยอมให้รูปหรือตารางของเนื้อหาอยู่หลังหัวข้อนั้น ถึงจะนับ Supplementary material รวมด้วยก็ได้ 8 หน้า ไม่เกิน 10

หลักฐาน (`scratch/w2/review-1/c1_check_pdf.txt`):

```
$ ./run python writeup/checks/check_pdf.py writeup/final/paper.pdf
ok   A4 pages: every page is 595.3 x 841.9 points (210 x 297 mm)
ok   page limits: body 6 pages (limit 4 to 6), references from page 7, 9 pages in all (limit 10)
ok   one column: 0 of 208 text rows hold two blocks side by side
ok   body font serif, 10 to 11 pt: NimbusRomNo9L-Regu at 10.00 pt (9.96 PDF points), 82% of the characters before the references; serif: yes
ok   margins of about 3 cm (at least 25 mm): smallest margins: left 32.5 mm, right 32.5 mm, top 29.3 mm, bottom 29.6 mm
ok   near-single line spacing: median distance of the baselines is 1.20 times the font size
ok   bold black headings: 8 headings are bold and black
ok   captions: 4 figures and 4 tables, each with a caption
ok   no template text, no unresolved reference: none
ok   fonts embedded: every font is embedded
ok   built from the current sources: 12 source files and the PDF match writeup/tex/build.json
file: 0.24 MB
PASS
exit 0
```

### C2 (AC9) เกณฑ์ F-33 ถึง F-38 มีหัวข้อหรือรูปรองรับ — ผ่าน (6 จาก 6 เกณฑ์ = 100%)

| เกณฑ์ | ส่วนของเกณฑ์ | ตำแหน่งในบทความ |
|---|---|---|
| F-33 Evaluation design | กันสถานีหรือช่วงเวลาออกจากการเทรนและการปรับ | หน้า 2 "Held-out design" (Durban และ Riy Banks กันทั้งสถานี; 20% ของบล็อก 7 วันที่ 4 สถานีพร้อม guard day ห่างอย่างน้อย 24 ชม.; กัน hull ทีละ label) และ Table A1 หน้า 8; วันของสองสถานีที่เคยเป็นพื้นหลังของชุด validation ถูกเปิดเผย (5,753 และ 534 windows) |
| | window identifiers | หน้า 2 "The identifiers of all evaluated windows (station, recorder, start time) are in the code package" ตรวจแล้ว: `code.zip` มี `writeup/results/heldout_windows_real.csv` (42,097 แถว) และ `heldout_windows_controlled.csv` (32,000 แถว) ที่มีคอลัมน์ `site_id, recorder, start_export_clock` |
| | sample sizes | Table A1; "16 sets of 2,000 windows"; "42,097 non-overlapping windows"; caption ของ Table 1 "4,000 windows per variant" |
| | tuning | หน้า 2 "Hyperparameters were fixed by hand before training", λ จากตาราง leave-one-variant-out ได้ 1.0, "nothing was tuned for it", baseline ใช้ข้อมูลเทรนเท่านั้น |
| F-34 Acoustic evidence | วางสัญญาณ band คู่กับคำทำนาย | Figure 1 หน้า 4 และย่อหน้า "Cases" หน้า 3 |
| | weak activity, interference, missing data, failures | case 2, 3, 4 และ 5 ถึง 6 |
| | สรุปทั้งตัวอย่างข้างกรณีที่เลือก | "Real, unaugmented windows" หน้า 3 (ค่าเฉลี่ย ค่ามัธยฐาน สัดส่วน ของทั้ง 42,097 windows), percentile ของกรณีจริง 91.1 ถึง 100.0, Figure 2b |
| F-35 Controls | baseline ทางเสียงอย่างง่าย | Table 1 หน้า 3 (excess energy, received level, constant) |
| | control ทางสเปกตรัมหรือเวลา, ablation | "Controls and ablations" หน้า 3 ถึง 4 และ Figure A1 หน้า 9 |
| | AIS | ไม่ใช้ (หน้า 1 "no AIS", หน้า 6 "AIS is not used") |
| F-36 Map | proxy เชิงสัมพัทธ์ที่นิยามชัด, หน่วย | "Map" หน้า 3 และ Figure 2 หน้า 5: mean predicted share (ไม่มีหน่วย) และ median total level (dB as exported) เรียกว่า relative acoustic activity |
| | coverage, time alignment | ตาราง Windows/Days/Years ใน Figure 2; "3 to 207 days", "between 2015-05-06 and 2025-12-06, so the map is not simultaneous"; นาฬิกาของ export ที่ยังไม่ยืนยัน time zone |
| | uncertainty | ช่วง 95% จากการสุ่มวันซ้ำ (Figure 2b, 2c) |
| | ความสอดคล้องกับสัญญาณที่สังเกตได้ | panel c (ระดับเสียงรวม) ข้าง panel b; Figure 1 |
| | interpolation | ไม่มี ("one value per station, no interpolation") |
| | แยกเสียงรวมกับส่วนที่อนุมานว่าเป็นเรือ | panel b กับ c; "Total sound is kept apart in panel c" |
| | ความไม่แน่นอนของตำแหน่ง | "working coordinates" และวาดทั้งสองตำแหน่งของ Saldanha Bay |
| F-37 Interpretability | feature ใดขับคำทำนาย | "What drives the predictions" หน้า 4 และ Figure A2 หน้า 9; ไม่ประมาณจำนวนหรือขนาดเรือ |
| F-38 Reproducibility | โค้ด เวอร์ชัน dependency วิธีรัน | "Reproducibility" หน้า 6 และ README ใน `code.zip` (ตรวจใน C6) |
| | uncertainty ที่คิดการสังเกตซ้ำ | "Baselines and uncertainty" หน้า 2 (cluster bootstrap ของวันและ hull; block bootstrap ของวันภายในสถานี) |
| | อธิบายความล้มเหลวและหลักฐานที่ต้องมีเพิ่ม | case 5 ถึง 6, "What was tested" หน้า 5 ถึง 6, "What would establish vessel identity or vessel-only energy" หน้า 6 |
| | รายการ external data พร้อมแหล่ง เวอร์ชัน licence | "Data and scores" หน้า 1 และ reference [5], [6] (ดู C7) |

สิ่งที่เห็นแต่ไม่กระทบผล: บทความบอกความไม่แน่นอนของตำแหน่งผ่านคำว่า "working coordinates" และสองตำแหน่งของ Saldanha Bay เท่านั้น ไม่ได้บอกว่าพิกัดมาจาก `stations.csv` ของ archive และการระบุจุดติดตั้งยังไม่ยืนยัน (มีใน `writeup/RESULTS.md` หัวข้อ 6 และ 11); จำนวนใน Table A1 นับหน้าต่างที่เริ่มทุกนาทีและซ้อนกัน (เช่น 618,307 windows ใน 465 วัน มากกว่า 96 ต่อวัน) ขณะที่ caption เขียนเพียง "15-minute windows" ส่วนขนาดตัวอย่างที่ประเมินจริงบอกไว้ชัดในที่อื่น ทั้งสองข้อไม่ทำให้เกณฑ์ใดขาดหัวข้อหรือรูปรองรับ

### C3 ตัวเลขทุกตัวตรงกับ `writeup/RESULTS.md` — ผ่าน (programmatic)

หลักฐาน (`scratch/w2/review-1/c3_check_pdf_numbers.txt`):

```
$ ./run python writeup/checks/check_pdf_numbers.py writeup/final/paper.pdf
typeset numbers, dates and times found in writeup/RESULTS.md: 458
not compared, figure and table labels: 19
not compared, citation numbers: 14
not compared, page numbers: 9
not compared, reference list: 74
not compared, monospace identifiers: 0
not compared, names of the external source: 2
figure files: 4 included, text inside them not read; SHA-256 equal to writeup/MANIFEST.csv
PASS
exit 0
```

`--list` ให้ 458 บรรทัด "checked" และไม่มีบรรทัด "not read" (`scratch/w2/review-1/c3_check_pdf_numbers_list.txt`) สคริปต์ผ่านเมื่อพบค่าเดียวกันและจำนวนทศนิยมเท่ากันที่ใดก็ได้ใน RESULTS.md ผมจึงเทียบตามบริบทเพิ่ม: Table 1 ทั้ง 8 แถว 6 คอลัมน์ ตรงกับ RESULTS หัวข้อ 2 และ 5; Table 2 ตรงกับหัวข้อ 9; Table A1 ตรงกับหัวข้อ 1; Table A2 ตรงกับหัวข้อ 10; abstract; ข้อมูลจริง (42,097, 571, 0.037, 0.012, 9.2%, 1.6%, 0.102, Cape Recife 0.006, Fish Hoek 0.063, 0.025 และ 0.023, 0.025 และ 0.024) ตรงกับหัวข้อ 3; case 1 ถึง 6 รวมตัวเลขในภาพ Figure 1 (ปัดสองตำแหน่ง) ตรงกับหัวข้อ 4; controls (0.8293, 0.6713, 0.6281, 0.5115, 0.7805, 0.7929, 0.7875, 0.7130 กับ 0.641, 0.490 ถึง 0.682, 0.901 ถึง 0.939, 0.6492, 0.5191 กับ 0.515, 0.893 ถึง 0.977, 0.344 ถึง 0.529, 0.4954 ถึง 0.5584, 0.6302) ตรงกับหัวข้อ 5; interpretability (2,829, 0.978, 0.854, 0.0608 [0.0513, 0.0718], 0.0055, 0.1451, 0.0627) ตรงกับหัวข้อ 8; โมเดล (2,560,000, 300,000, λ 1.0, 2475.5 s) ตรงกับหัวข้อ 0 ไม่พบตัวเลขที่ผิดบริบท `writeup/tex/literals_allowed.txt` ยอมให้พิมพ์ตรงเพียง "4.0" และ "3.0" ซึ่งเป็นชื่อ และ `make_macros.py --check` พิมพ์ OK ในการรันของ C6

### C4 caption ชื่อแกน หน่วย และมาตราส่วนของแผนที่ — ผ่าน (8 จาก 8 ชิ้น)

| ชิ้น | สิ่งที่เห็น |
|---|---|
| Table 1 (หน้า 3) | มี caption, ชื่อคอลัมน์ครบ, "(all unitless)" |
| Figure 1 (หน้า 4) | มี caption; แกน "Minute" และ "Band (Hz)"; colour bar "Level minus the band's median over the window (dB)" และ "Part of the share the network member assigns to a cell" (caption ระบุว่าไม่มีหน่วย); panel attribution ใช้แกนตั้งร่วมกับ panel level |
| Figure 2 (หน้า 5) | มี caption; (a) แกน "Longitude (°E)" ทุก panel, "Latitude (°S)" ที่ panel ซ้ายและมีค่าพิกัดทุก panel, scale bar 50 km, 20 km, 50 km และ 5 km ใน inset, colour bar "Mean predicted share"; (b) "Mean predicted share"; (c) "Median (dB, export convention)" |
| Table 2 (หน้า 5) | มี caption, ชื่อคอลัมน์ครบ, "(both unitless)" |
| Table A1 (หน้า 8) | มี caption, คอลัมน์ "windows (days)" และ "weeks" |
| Table A2 (หน้า 8) | มี caption, ชื่อคอลัมน์ครบ, "Times are UTC" |
| Figure A1 (หน้า 9) | มี caption; แกน "1 − RMSE of the share" และ "ROC AUC of the score"; "(both unitless)" |
| Figure A2 (หน้า 9) | มี caption; แกน "Band centre (Hz)", "Minute of the window", "Mean part of the window share", "Rise of the RMSE when blanked" และ "when shuffled"; "All quantities are unitless shares" |

หลักฐาน: `scratch/w2/pages/review/page-03.png` ถึง `page-09.png` และภาพขยาย `scratch/w2/review-1/crops/p4_fig1_*.png`, `p5_fig2_*.png`, `p5_table2.png`, `p8_table*.png`, `p9_fig*.png`

### C5 วินัยของข้ออ้างตามงานข้อ 3 — ผ่าน (คะแนน 5, 5, 5, 5, 5; เกณฑ์คือทุกข้ออย่างน้อย 4)

| ข้อ | คะแนน | หลักฐาน (ยกจาก PDF) |
|---|---|---|
| ค่าที่ไม่ได้ calibrate เรียกว่า relative acoustic activity | 5 | abstract "reported as relative acoustic activity"; หน้า 3 "Both quantities are relative acoustic activity"; caption ของ Figure 2 "relative acoustic activity (uncalibrated)"; หน้า 6 "The predicted share is relative acoustic activity: levels are uncalibrated" |
| ไม่อ้างความดันสัมบูรณ์ ความน่าจะเป็น จำนวนหรือขนาดเรือ | 5 | หน้า 3 "not sound pressure, not a probability, and not a count or size of vessels"; หน้า 6 "nothing here is an absolute pressure, a probability, or a count or size of vessels"; ค่าหลักฐานเรียกว่า "score" และแผนที่ไม่ถูกเรียกว่า pressure map; ค้นคำ probab, pressure, count, estimate, confirm ทั้งฉบับแล้วไม่พบข้ออ้างเชิงบวก |
| แยกเสียงรวมออกจากส่วนที่อนุมานว่าเป็นเรือ | 5 | หน้า 3 "Colour shows only the inferred vessel-like part ... Total sound is kept apart in panel c"; Figure 2 panel b กับ c; หน้า 1 "not ship-only energy"; หน้า 6 "Nor is the target ship-only energy" |
| ข้อมูลที่ไม่มี label ไม่ใช่ negative ที่ยืนยันแล้ว | 5 | หน้า 6 "an unlabelled window is not a confirmed negative"; หน้า 3 "errors by construction, not confirmed false alarms" และ "Real windows have no target, so nothing here can be scored" |
| คะแนน validation ไม่ใช่ค่าประมาณของผลบนชุดที่ใช้ให้คะแนน | 5 | หน้า 4 "The validation score is therefore not an estimate of the score on the scored data"; หน้า 6 "the validation score is not an estimate of the score on the challenge's test set" |

### C6 (AC10) ขนาดไฟล์และแพ็กเกจที่รันได้ — ผ่าน (programmatic)

หลักฐาน (`scratch/w2/review-1/c6_check_package.txt`):

```
$ ./run python writeup/checks/check_package.py
size  writeup/final/paper.pdf: 0.24 MB (limit 10 MB)
size  writeup/final/code.zip: 4.74 MB (limit 10 MB)
files 190 in the archive, with the two tables of window identifiers
fresh yes: equal to a new build
cache artifacts/writeup linked from the repository into /tmp/claude-501/vnoise-code-xb060cks
ok    $ uv sync --locked   [4 s]
         + vnoise==0.1.0 (from file:///private/tmp/claude-501/vnoise-code-xb060cks)
ok    $ ./run python writeup/code/run_all.py   [22 s]
        MANIFEST: all 71 files match writeup/MANIFEST.csv
ok    $ ./run python writeup/code/check_results.py   [1 s]
        PASS
ok    $ ./run python writeup/code/check_numbers.py   [0 s]
        PASS
ok    $ ./run python writeup/tex/make_macros.py --check   [0 s]
        OK
PASS
exit 0
```

ผมอ่านสคริปต์แล้ว: คำสั่งอ่านจาก README ใน zip (บล็อก `check:begin` ถึง `check:end`) และรันในโฟลเดอร์ชั่วคราวที่แตกจาก zip; README มีหัวข้อ How to run, Dependency versions และ Data; `run_all.py` อ่าน cache และเขียนผลลงโฟลเดอร์ชั่วคราวเท่านั้น เนื้อหาของ zip 190 ไฟล์: `src` 48, `writeup` 113, `configs` 12, `candidates` 9, `compliance` 2 และไฟล์ environment ที่ราก ไม่มีชื่อไฟล์ของข้อมูลดิบ, weights, ledger, `Test.csv` หรือ `.env`

### C7 (F-38, F-40) external data และการอ้างอิง VTUAD — ผ่าน (ตรงกับ `compliance/DECLARATION.md` ทุกรายการ)

| รายการใน DECLARATION.md | ในบทความ |
|---|---|
| ชื่อ dataset "VTUAD: An AIS-Auto-Labeled Vessel-Type Underwater Acoustic Dataset Reconstructed from Ocean Networks Canada Archives" | reference [5] ชื่อเดียวกัน (ต่างเพียงตัวพิมพ์ใหญ่เล็ก) |
| ผู้แต่ง Hao Yuan, Wenbo Wang, Tian Li, Guici Chen, Lingjiang Zeng, Sixian Liu | reference [5] ครบ 6 ชื่อ ลำดับเดียวกัน; หน้า 1 "Yuan, Wang, Li, Chen, Zeng and Liu [5]" |
| DOI 10.5281/zenodo.23037895 | หน้า 1 "Zenodo DOI 10.5281/zenodo.23037895"; reference [5] `https://doi.org/10.5281/zenodo.23037895` |
| URL https://zenodo.org/records/23037895 | หน้า 1 เหมือนกัน |
| Version 1.3.2 | หน้า 1 "v1.3.2"; reference [5] "version 1.3.2" |
| Licence CC BY 4.0 | หน้า 1 และ reference [5] "licence CC BY 4.0" |
| Upstream: Ocean Networks Canada, Oceans 3.0 (https://doi.org/10.17616/R3RW43) | หน้า 1 "derived from Ocean Networks Canada, Oceans 3.0 [6]"; reference [6] "Ocean Networks Canada. Oceans 3.0 data portal ... https://doi.org/10.17616/R3RW43" |
| "One external source is used. No other external data is used." | หน้า 1 "One external source supplies the passages ... No other external data is used." |

ตรงกับ F-40 ด้วย เส้นชายฝั่งในแผนที่เป็นจุดที่พิมพ์ด้วยมือ (`writeup/code/evidence_figures.py` บรรทัด 59 ถึง 61: "typed by hand ... no map data set is used") และพิกัดสถานีมาจาก `stations.csv` ของ archive ของการแข่งขัน (RESULTS หัวข้อ 6) จึงไม่มี external data ที่ไม่ได้ประกาศในรูป

### C8 (D-101 ข้อ 7) คะแนน public คู่ validation และลำดับเวลาของ PC1 — ผ่าน (8 จาก 8 แถว, 13 จาก 13 เหตุการณ์)

- Table 2 หน้า 5 เทียบตารางในหัวข้อ 9 ของ RESULTS ทีละแถว: c01, c02, c03, c04, c05, c06, c00, c07 ค่า validation บน v6-mix, v7-relchan, v8-mix-relchan (1 − RMSE และ AUC), public 1 − RMSE, public AUC, public minus benchmark และ validation minus public ตรงกันครบ 80 ค่า (ตรวจบนภาพขยาย `crops/p5_table2.png`) คะแนน public ทั้ง 8 ตัวตรงกับบรรทัด H2 ทั้ง 8 บรรทัดใต้ "Gate verdicts and approvals" ด้วย c08 ไม่อยู่ในตารางหัวข้อ 9 (ไม่มีบรรทัดอัปโหลด) และบทความหน้า 2 เขียนว่า "declared but not uploaded when the results were frozen"
- Table A2 หน้า 8 เทียบตารางในหัวข้อ 10 ทีละแถว: ครบ 13 เหตุการณ์ (first_public_score, public_scores_before_pc1, pc1_approved, u2_question_posted, set_b_hypothesis_declared, set_b_variants_declared, set_b_variant_files_added, set_b_validation_frozen, s1b_review_pass, first_set_b_model_trained, first_set_b_upload, later_uploads_2026-12-11, evidence_design_declared) เวลา แหล่งของเวลา commit เวลาของ commit และตัวเลขในช่อง detail ตรงกันทุกแถว ย่อหน้า "Order of events" หน้า 6 สอดคล้องกัน
- ตรวจข้ออ้าง "no later commit changes a variant file" ด้วย `git log --oneline 985cc31..HEAD -- configs/variants configs/variants-b` → 0 commit
- สิ่งที่เห็นแต่ไม่กระทบผล: หัวคอลัมน์สุดท้ายของ Table 2 เขียน "Validation minus public" โดยไม่ระบุว่าใช้ validation บน v8-mix-relchan (ค่าที่พิมพ์คำนวณจาก v8-mix-relchan ตาม RESULTS หัวข้อ 9)

## Blocking issues

ไม่มี

## Unverified

1. ขั้นที่ 2 ของ README ในแพ็กเกจ (สร้าง cache จากข้อมูลดิบ ราว 1 ชั่วโมง ต้องมีข้อมูลดิบ) ไม่ได้รันในโฟลเดอร์ที่แตกจาก zip เพราะ `check_package.py` ลิงก์ cache `artifacts/writeup` ของ repo เข้าไปแทน C6 ตามนิยามผ่าน แต่ยังไม่มีการตรวจว่าผู้อ่านที่มีเพียง zip กับข้อมูลดิบสร้าง cache ใหม่ได้ครบ
2. ไม่ได้ compile PDF ใหม่จาก `writeup/tex/` เพราะ `build.py` เขียนทับ artifact และต้องใช้ Tectonic ใช้การตรวจ "built from the current sources" ของ `check_pdf.py` (SHA-256 ของ PDF และ source 12 ไฟล์ตรงกับ `writeup/tex/build.json`) แทน
3. ข้อความในไฟล์ภาพของรูปไม่อยู่ในสคริปต์ C3 ผมตรวจด้วยตาเฉพาะตัวเลขกำกับใน Figure 1 และตาราง Windows/Days/Years ใน Figure 2 เทียบ RESULTS หัวข้อ 4 และ 6 (ตรงกันเมื่อปัดเศษ) ตำแหน่งของจุดใน Figure A1 และ A2 ไม่ได้ตรวจเชิงตัวเลข
4. ประโยคเปิดเผยการใช้ AI หน้า 6 ("I reviewed all of it and take responsibility for it") ตรวจไม่ได้ในงานนี้ ประโยคนี้เป็นจริงเมื่อผู้ใช้อ่านโค้ดและบทความแล้วที่ H3 (`writeup/final/FORM.md` เตือนไว้แล้ว)
5. C7 ตรวจกับ `compliance/DECLARATION.md` ตามเกณฑ์ ไม่ได้เปิดหน้า Zenodo หรือกระทู้ประกาศจริง
6. `writeup/final/FORM.md`: ขนาดและ SHA-256 ของสองไฟล์ตรงกับ `shasum -a 256` แต่ช่องของฟอร์มจริงบน Zindi ไม่ได้ตรวจ (เป็นของผู้ใช้ที่ H3)

## Check อื่นที่รันเป็นหลักฐานประกอบ

- `./run pytest writeup/checks -q` → 64 passed, exit 0 (`scratch/w2/review-1/pytest_checks.txt`)
- `./run pytest -q` → 655 passed, 1 warning, exit 0 (`scratch/w2/review-1/pytest_all.txt`)
- `./run python -m vnoise.checks all` → [PASS] candidates, deps, firewall (violations: 0), repro, s0, s1, s1b; exit 0 (`scratch/w2/review-1/vnoise_checks_all.txt`)
- `./run python writeup/checks/show_pdf.py writeup/final/paper.pdf --png scratch/w2/pages/review` → 9 หน้า, exit 0 (`scratch/w2/review-1/show_pdf.txt`)
