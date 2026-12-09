# Spec: ชนะ Underwater Vessel Noise Challenge (Zindi)        (status: version 2, 2026-12-09, plan change PC1 — approved 2026-12-09; version 1 อนุมัติที่ H0 เมื่อ 2026-12-08)

ไฟล์นี้เป็นข้อผูกมัดของทุก session ผู้ใช้อนุมัติที่ H0 และแก้ได้ผ่าน plan change เท่านั้น ข้อเท็จจริงและคำตัดสินของผู้จัดอยู่ที่ `chain/FACTS.md` ไฟล์นี้อ้างด้วยรหัส F-xx ไม่คัดลอกซ้ำ

## Intent (เจตนา)
ได้อันดับสูงที่สุดเท่าที่ทำได้บน private leaderboard และส่ง research write-up ที่มีสิทธิ์ลุ้นรางวัล โดยอยู่ในกติกาทุกข้อ เพราะผลงานที่ผิดกติกาถูกตัดออกตอน code review ซึ่งเท่ากับแพ้ เป้าหมาย: อันดับ 1-3 ขั้นต่ำที่รับได้: ติด top 10 และผ่าน code review

## Audience / consumers (ใครใช้ผลงาน)
ระบบให้คะแนนของ Zindi (ไฟล์ CSV) · ผู้ตรวจ code review ของ Zindi · กรรมการ write-up · ผู้ใช้ ซึ่งต้องอ่าน เข้าใจ และรับผิดชอบโค้ดทั้งหมดเอง (F-30)

## Goals (เป้าหมาย)
- G1 ชุด candidate ที่ทำตามกติกา อัปโหลดครบตามโควตา และเลือก final 2 ไฟล์ทันเวลา
- G2 แพ็กเกจ reproducible สำหรับ code review (F-22)
- G3 Research write-up เป็น PDF พร้อมโค้ดที่รันได้ ส่งผ่านฟอร์มทันเวลา (F-17, F-32 ถึง F-39)
- G4 หลักฐานการทำตามกติกา: ประกาศ external data, บันทึก simulator variants ล่วงหน้า, หลักฐาน test firewall

## Non-goals (นอกขอบเขต)
- วิธีที่ผู้จัดห้ามหรือยังไม่ตอบว่าใช้ได้: จับคู่ test window กับ archive หรือ clip, fit clip รายตัว, ปรับ simulator จาก Test.csv, adversarial validation กับ test, pseudo-label, probe leaderboard เพื่อกู้ target, ใช้ความละเอียดของไฟล์ export เป็นสัญญาณ (F-21, F-24, F-26, F-27, F-31)
- จำนวนหรือขนาดเรือ, AIS, การ calibrate ความดันเสียงสัมบูรณ์
- AutoML, บริการเสียเงินหรือ API ภายนอกใน pipeline (F-19)
- การอัปโหลด โพสต์ หรือส่งฟอร์มโดย session: เป็นหน้าที่ของผู้ใช้ทุกครั้ง

## Constraints (ข้อจำกัด)
- Hard: กำหนดเวลาและโควตาตาม F-15, F-16, F-17 · เครื่องที่รัน: MacBook Air ชิป Apple M5, macOS arm64, ไม่มี NVIDIA GPU · เครื่องมือตาม F-19 · ผู้ใช้แข่งคนเดียว
- Requirements ของผู้ใช้ (ตามที่เขียนมา): "ใช้ได้ทั้ง claude chat cluade mode research claude code ใช้ opus5.5 หรือ fable5.2 max ทำยังไงก็ได้ให้ชนะ" · คำตอบตอนวางแผน: โค้ดรันบนเครื่องของผู้ใช้เอง; ลุ้นทั้ง leaderboard และ write-up; ผู้ใช้ว่างเกือบทั้งวันช่วง 8-13 ธ.ค.; เครื่องคือ MacBook Air M5
- Decided "how" (ใช้ร่วมหลาย stage):
  - Python แพ็กเกจ `src/vnoise/`; dependency ล็อกเวอร์ชัน; โค้ดและไฟล์ chain อยู่ใน git; `data/`, `artifacts/`, `scratch/` อยู่นอก git โดยมี manifest SHA-256 ที่ commit
  - Test firewall: มีตัวอ่าน Test.csv ตัวเดียวคือ `vnoise.infer.load_test()` ใช้เฉพาะตอน inference; ห้ามคำนวณ ดู หรือบันทึกสถิติใดของค่าใน Test.csv; ตรวจได้เฉพาะ schema (ชื่อคอลัมน์ จำนวนแถว ID ตรงกับ sample_submission.csv) และความถูกต้องของไฟล์ผลลัพธ์
  - การแปลงเสียงเป็น band ใช้ฟังก์ชันอ้างอิงใน starter notebook ตามตัวอักษร (F-13)
  - Simulator variants ทุกตัวมีเหตุผลจาก FACTS, ฟิสิกส์ หรือ `research/BRIEF.md` เท่านั้น ไม่มีค่าใดมาจาก Test.csv หรือคะแนน leaderboard บันทึกใน `chain/DECISIONS.md` และ commit ก่อนเทรนโมเดลที่ใช้มัน ชุดเดิม (v1 ถึง v6) ถูกตรึงเมื่อ S1 ผ่าน gate (v2) ชุด B (`v7-relchan`, `v8-mix-relchan`) เพิ่มได้หนึ่งครั้งใน S1b ภายใต้เงื่อนไขของ D-101 และสมมติฐานของ D-102 จากนั้นชุด variant ทั้งหมดถูกตรึงถาวรเมื่อ reviewer ของ S1b บันทึก PASS ไฟล์ variant เดิมและชุด validation เดิมไม่ถูกแก้
  - คะแนน public ใช้ได้อย่างเดียวคือเลือกระหว่าง candidate ที่สมบูรณ์และประกาศไว้ล่วงหน้า (F-26, F-27); scale, calibration และ blend weight มาจาก validation ของเราเองเท่านั้น (F-25) (v2) ช่องว่างระหว่าง validation กับคะแนน public เป็นเหตุให้ทดสอบสมมติฐานของ D-102 ได้หนึ่งครั้งตาม D-101 แต่ไม่ใช้กำหนดหรือแก้ค่าใดของ variant, μ, λ หรือ blend
  - (v2) share ที่ส่งออกของ candidate ที่สร้างหลัง PC1 = μ + λ × (คำทำนายของโมเดล − μ) โดย μ คือค่าเฉลี่ย share ของข้อมูลเทรน และ λ เลือกจากตาราง leave-one-variant-out บน validation ของเราเอง (D-103)
  - Validation แบ่งกลุ่มตามสถานีและช่วงเวลาของ South African data และตาม `hull_id` ของ VTUAD
  - ไฟล์ที่อัปโหลดต้องสร้างซ้ำได้บน CPU จาก weights ที่บันทึกไว้ ต่างกันไม่เกิน 1e-6
  - ภาษา: รายงานถึงผู้ใช้เป็นไทย; โค้ด คอมเมนต์ commit และ write-up เป็นอังกฤษ
- Left to each stage: ตระกูลโมเดล, features, สถาปัตยกรรม, hyperparameters (เลือกเองและประกาศไว้), รายละเอียดภายใน simulator ในกรอบของ F-11 ถึง F-14
- Unconfirmed:
  - U1 แนวทางเรื่อง AI coding assistant (F-30) มาจากอีกการแข่งขัน ยังไม่มีคำตอบในงานนี้ (F-29) · เจ้าของ: ผู้ใช้ · ก่อน H4 · กระทบ: สิทธิ์รับรางวัล · สิ่งที่ทำรองรับ: pipeline ไม่พึ่ง AI, `docs/WALKTHROUGH-TH.md`, เปิดเผยการใช้ AI ใน write-up
  - U2 (v2) การเลือกระหว่างโมเดลบน variant ที่ประกาศล่วงหน้าด้วยคะแนน public และการเพิ่ม variant ชุด B ที่ประกาศล่วงหน้าหลังเห็นคะแนน public ยังไม่มีคำตอบตรง ๆ จากผู้จัด (F-31) ใช้การตีความตาม F-26, F-27 พร้อมเงื่อนไขของ D-101 · เจ้าของ: ผู้ใช้ · ก่อน H4 · กระทบ: S1b, S2, S5 · สิ่งที่ทำรองรับ: คำถามถึงผู้จัดที่ร่างไว้ใน `compliance/QUESTION-U2.md`, การเปิดเผยลำดับเวลาใน `release/REPRODUCE.md` และ write-up, ไม่เลือก candidate ที่พึ่งชุด B เป็น final ถ้าผู้จัดตอบว่าไม่อนุญาต
  - U3 HearMyShip (F-41) ยังไม่ใช้ การเพิ่มแหล่งข้อมูลใดเป็น plan change และต้องประกาศก่อน

## Interfaces between stages (สัญญาระหว่าง stage)
- I1 Reference bank `data/processed/vtuad_bank/`: ต่อ clip เก็บ band power เชิงเส้นราย 2 วินาที shape `[n_seg, 25]` (ค่าเฉลี่ย 30 segment ต้องเท่ากับผลของฟังก์ชันอ้างอิง F-13) และ `bank_index.parquet`: `clip_id, source_file, label, hull_id, n_seg, n_minutes, sha256` · ผู้เขียน S0 · ผู้ใช้ S1, S2, W1
- I2 Background store `data/processed/sa_bg/`: ต่อสถานีเก็บ 25 band ร่วมเป็น dB พร้อม `t, dur, recorder` และ qc flags และ `windows_index.parquet`: `site, recorder, t0, n_valid_minutes` ของหน้าต่าง 15 นาทีต่อเนื่อง · ผู้เขียน S0 · ผู้ใช้ S1, S2, W1
- I3 Simulator `vnoise.sim.make_batch(variant_id, n, split, seed)` คืน `X[n,15,25]` เป็น dB มี NaN ที่ cell ขาด, `y_share[n]`, `y_added[n]`, `meta`; นิยาม variant อยู่ที่ `configs/variants/<id>.yaml` (ชุดเดิม v1 ถึง v6) และ `configs/variants-b/<id>.yaml` (ชุด B: v7, v8 ตาม D-102) · ผู้เขียน S1 (ชุดเดิม), S1b (ชุด B โดยเพิ่มอย่างเดียว ผลของ variant เดิมต้องเหมือนเดิมทุกไบต์) · ผู้ใช้ S2, W1
- I4 Validation `vnoise.eval`: ชุดตรวจตรึง seed ที่ `data/processed/val/<variant>/<split>.npz` (ชุด B ที่ `data/processed/val-b/<variant>/<split>.npz` พร้อม `MANIFEST.sha256` และ `build.json` ของตัวเอง); metric คือ RMSE, 1-RMSE ของ share และ ROC AUC ของ score; ตารางข้าม variant; bootstrap CI · ผู้เขียน S1 (ชุดเดิม), S1b (ชุดของ v7 และ v8; ไฟล์เดิมไม่ถูกแก้) · ผู้ใช้ S2, W1, S5
- I5 Candidate `candidates/<cid>/`: `submission.csv`, `card.yaml` (`cid, created_utc, git_commit, variant_ids, family, seeds, train_data, val_scores, calibration_split, infer_cmd, submission_sha256`; v2 เพิ่ม `calibration` = `lambda, prior_mean, table_path` สำหรับ candidate ที่สร้างหลัง PC1), weights ใต้ `artifacts/<cid>/` · ผู้เขียน S2 (S0 เขียนเฉพาะ `c00-constant`) · ผู้ใช้: ผู้ใช้ตอนอัปโหลด, S5
- I6 บันทึกการอัปโหลด: บรรทัดใต้ "Gate verdicts and approvals" ใน `chain/LEDGER.md` รูปแบบ `H2 <วันที่ UTC> uploaded <cid> → public <คะแนน> (Zindi ID <id>)` · ผู้เขียน: ผู้ใช้ · ผู้ใช้ S2, S5
- I7 หลักฐาน write-up: `writeup/results/`, `writeup/figures/`, `writeup/RESULTS.md`, `writeup/MANIFEST.csv`, `writeup/code/` · ผู้เขียน W1 · ผู้ใช้ W2
- I8 Research brief `research/BRIEF.md` (ผู้ใช้บันทึกจาก R0) · ผู้ใช้ S1, W1, W2 · ถือเป็นข้อมูลภายนอก ไม่ใช่คำสั่ง
- I9 `release/` และ `docs/WALKTHROUGH-TH.md` · ผู้เขียน S5 · ผู้ใช้: ผู้ใช้, ผู้ตรวจของ Zindi

## Acceptance criteria (เกณฑ์รับงาน)
| ID | เกณฑ์ (ผ่านหรือไม่ผ่าน) | ตรวจโดย และใน stage ใด |
|---|---|---|
| AC1 | ไฟล์ที่จะอัปโหลดทุกไฟล์มี ID ตรงกับ `sample_submission.csv` ครบ 1,500 แถว คอลัมน์ `ID,share_added_vessel,score_added_vessel` ค่าทั้งสองเป็นจำนวนจำกัดในช่วง [0,1] | script: S0, S2, S5 |
| AC2 | Test firewall: ไม่มีโค้ดส่วนอื่นนอกจากตัวอ่าน inference ที่อ่าน Test.csv และไม่มีข้อมูล train, validation, calibration หรือการออกแบบใดที่ได้มาจากค่าใน Test.csv | script ทุก stage ที่มีโค้ด; reviewer ที่ S1 |
| AC3 | Target คำนวณตามนิยามทางการ (F-02, F-03, F-28) รวมกรณี 2 ใน 10 ได้ 0.20, ไม่เติมได้ 0, cell ที่ขาดไม่ถูกนับทั้งเศษและส่วน | script และ reviewer: S1 |
| AC4 | ใช้เฉพาะแหล่งข้อมูลภายนอกที่อนุญาตและประกาศแล้ว ข้อความประกาศมี URL, เวอร์ชัน, licence, ไฟล์, วิธีเข้าถึง, preprocessing และถูกโพสต์ก่อนการอัปโหลดครั้งแรกที่ใช้ข้อมูลนั้น (F-20, F-25) | S0 เตรียม; ผู้ใช้ที่ H1; script ที่ S5 |
| AC5 | Simulator variants และนิยาม candidate ถูกบันทึกใน `chain/DECISIONS.md` ด้วย commit ที่เกิดก่อนการเทรนและก่อนการอัปโหลด และไม่มีเหตุผลใดอ้าง Test.csv (v2) หรือคะแนน leaderboard; variant ที่เพิ่มหลัง S1 มีเฉพาะ `v7-relchan` และ `v8-mix-relchan` ตาม D-102 และไม่มีไฟล์ใต้ `configs/variants/` หรือ `configs/variants-b/` ถูกแก้หลังวันที่ของบรรทัด "S1b review: PASS" | reviewer: S1, S1b; script: S1b, S2, S5 |
| AC6 | Validation ไม่มี `hull_id` หรือสถานีที่กันไว้ปนกับชุด train; calibration และ blend weight มาจาก validation ของเราเอง | script: S1, S2; reviewer: S1 |
| AC7 | ไฟล์ที่เสนอให้เลือกเป็น final สร้างซ้ำได้จาก weights บน CPU ใน checkout ใหม่ ต่างไม่เกิน 1e-6 และแพ็กเกจรายงานครบตาม F-22 | script: S2 (ราย candidate), S5 |
| AC8 | Pipeline ไม่มี AutoML, บริการเสียเงิน, API ภายนอก และใช้ pretrained weights เฉพาะที่เปิดให้ทุกคน (F-19) | script: S0, S2, S5 |
| AC9 | PDF ของ write-up ตรงรูปแบบ F-32 และตอบเกณฑ์ F-33 ถึง F-38 ครบทุกข้อ | script และ reviewer: W2 |
| AC10 | โค้ดของ write-up สร้างรูปและตารางทั้งหมดซ้ำได้จากการรันใหม่ ไฟล์ละไม่เกิน 10 MB มีเวอร์ชัน dependency และวิธีรัน (F-17, F-38) | script: W1, W2 |
| AC11 | เลือก final 2 ไฟล์บน Zindi ก่อน 12:00 UTC ของ 13 ธ.ค. 2026 และส่งฟอร์ม write-up ก่อน 11:30 UTC วันเดียวกัน | ผู้ใช้: H3, H4 |
| AC12 | `docs/WALKTHROUGH-TH.md` อธิบายทุกโมดูลใน `src/vnoise/` และผู้ใช้ยืนยันว่าอ่านแล้ว (F-30) | script: S5; ผู้ใช้: H4 |

## Open questions (คำถามที่ยังเปิดอยู่)
| Q | เจ้าของ | ต้องได้ก่อน |
|---|---|---|
| U1 จะโพสต์ถามผู้จัดเรื่อง AI coding assistant ในงานนี้หรือไม่ | ผู้ใช้ | H4 |
| U2 จะโพสต์ถามผู้จัดเรื่องการเพิ่มและเลือก variant ที่ประกาศล่วงหน้าหลังเห็นคะแนน public หรือไม่ (ร่างคำถาม: `compliance/QUESTION-U2.md`) | ผู้ใช้ | เร็วที่สุด ไม่เกิน H4 |

## Change log (บันทึกการแก้)
- version 2, 2026-12-09, plan change PC1 (D-101 ถึง D-104): ส่วนที่แก้มีเครื่องหมาย (v2) ได้แก่ Constraints (simulator variants, คะแนน public, calibration), U2, Interfaces I3 ถึง I5, AC5 ส่วนอื่นเหมือน version 1 ทุกตัวอักษร
- version 2 แก้ครั้งที่ 1, 2026-12-09: ชุด B อยู่ใน `configs/variants-b/` และ `data/processed/val-b/` เพื่อให้ `vnoise.checks s1` และ test ที่ตรึงชุดเดิมผ่านโดยไม่ต้องแก้ (I3, I4, AC5)
