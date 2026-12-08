# LEDGER — ชนะ Underwater Vessel Noise Challenge   อ่านไฟล์นี้ก่อนในทุก session ของ stage (session ของ reviewer ทำตาม prompt ของตัวเอง)

ผู้เขียนทีละคน แต่ละคนแก้เฉพาะส่วนของตัวเองและคงส่วนอื่นไว้ตามเดิมทุกตัวอักษร: "Current state" และ "Log" → stage ที่กำลังทำ ตอนจบ session · "Gate verdicts and approvals" → เจ้าของ gate (session ของ reviewer, ผู้ใช้ที่ H#, หรือ session ถัดไปหลังรัน script check ซ้ำ) · "Plan" → ผู้ใช้ โดยแทนด้วยแถวที่ chain-planner คืนมาหลัง plan change ที่อนุมัติแล้ว · สถานะ DONE → ผู้ใช้ตอนปิดงาน · R0 ไม่เขียนอะไรในโฟลเดอร์นี้ ผู้ใช้เป็นคนบันทึก `research/BRIEF.md`
Spec: SPEC.md (draft, v1) · Chain rules: CLAUDE.md หัวข้อ "Chain rules" · Run document: RUN.md · Prompt ของแต่ละ stage: chain/prompts/<ID>.md (สำเนาจาก RUN.md ห้ามแก้แยก)

## Plan = the chain map (เปลี่ยนได้ผ่าน plan change ที่อนุมัติแล้วเท่านั้น)
| ID | Stage | Model @ env | depends_on | Wave | Reads | Writes (sole writer) | Finish line | Gate | Cut reason |
|---|---|---|---|---|---|---|---|---|---|
| R0 | Research brief | Opus 5.5 @ Claude chat, Research mode | H0 | 1 | prompt ของตัวเอง, เว็บสาธารณะ | (ผู้ใช้บันทึก) `research/BRIEF.md` | brief ที่มีตาราง prior และรายการอ้างอิง | checklist โดย S1 ตอนเริ่ม | ขนาด session: งานอ่านจำนวนมากแยกจากงานโค้ด; ทำคู่กับ S0 ได้เพราะไม่มีไฟล์ร่วมกัน |
| S0 | Setup และข้อมูล (handoff `00-setup`) | Fable 5.2 @ Claude Code บน Mac | H0 | 1 | SPEC, FACTS, `data/raw/zindi/` | โครง repo, `run`, `src/vnoise/{reference,io,infer,submit}`, โครง `src/vnoise/checks/`, test ของตัวเอง, `data/raw/vtuad/`, `data/processed/{vtuad_bank,sa_bg}`, `reports/sa_profile.md`, `compliance/`, `candidates/c00-constant` | ข้อมูลตามสัญญา I1, I2; firewall; ร่างประกาศ | script (S1 รันซ้ำ) แล้ว H1 | ชนิดการตรวจต่างกัน (checksum, จำนวนแถว) และต้องมีการตัดสินใจของคน (โพสต์สาธารณะ) |
| S1 | Simulator และ validation (handoff `01-sim`) | Fable 5.2 @ Claude Code บน Mac | S0, R0 | 2 | SPEC, FACTS, handoff 00, `research/BRIEF.md`, `reports/sa_profile.md` | `src/vnoise/{sim,splits,eval,baselines}`, `src/vnoise/checks/s1.py`, test ของตัวเอง, `configs/variants/`, `data/processed/val/`, `reports/s1_*.md`, รายการใน DECISIONS | simulator, variants ที่ตรึงแล้ว, ชุด validation, baseline | script แล้ว reviewer (Opus 5.5) | ความผิดพลาดขยายต่อ: ตัวเลขทุกตัวหลังจากนี้ขึ้นกับมัน |
| S2 | Modelling round ทำซ้ำเป็น S2.1 ถึง S2.6 (handoff `02-model-r<n>`) | Fable 5.2 @ Claude Code บน Mac | S1 (รอบแรก); รอบก่อนหน้าและ H2 ของรอบนั้น (รอบถัดไป) | 3 เป็นต้นไป | SPEC, FACTS, handoff 01 และรอบก่อน, บรรทัด H2 ใน ledger, DECISIONS | `src/vnoise/{features,models,train,predict}`, `src/vnoise/checks/{candidates,repro}.py`, test ของตัวเอง, `configs/models/`, `candidates/c01` เป็นต้นไป, `artifacts/<cid>/`, `reports/s2_r<n>.md`, รายการใน DECISIONS | candidate พร้อมอัปโหลดไม่เกิน 2 ตัว (รอบสุดท้ายไม่เกิน 4) และ gate report | script (session ถัดไปรันซ้ำ) แล้ว H2 | ต้องหยุดรอคะแนน public และการตัดสินใจของคน (ใช้โควตา) |
| W1 | หลักฐานจากข้อมูลจริง (handoff `03-evidence`) | Fable 5.2 @ Claude Code บน Mac | S2.1 | หลัง S2.2 | SPEC, FACTS, BRIEF, handoff 01 และ S2 ล่าสุด | `writeup/{results,figures,code}`, `writeup/RESULTS.md`, `writeup/MANIFEST.csv`, `writeup/MODEL.txt`, `src/vnoise/analysis/`, test ของตัวเอง, `artifacts/writeup/` | ชุดหลักฐานที่สร้างซ้ำได้ | script (W2 รันซ้ำ) | ชนิดการตรวจต่างกัน (ตัวเลขและรูปจากข้อมูลจริง) |
| W2 | Write-up PDF (handoff `04-writeup`) | Fable 5.2 @ Claude Code บน Mac | W1, R0 | หลัง W1 | SPEC, FACTS, BRIEF, handoff 03, `writeup/`, template ใน `data/raw/zindi/` | `writeup/tex/`, `writeup/final/`, `writeup/checks/` | PDF, `code.zip`, `FORM.md` | script แล้ว reviewer (Opus 5.5) แล้ว H3 | งานเขียนเสียงเดียว; ต้องมีการตัดสินใจของคน (ส่งฟอร์ม) |
| S5 | Release และการเลือก final (handoff `05-release`) | Fable 5.2 @ Claude Code บน Mac | S2 รอบสุดท้ายและ H2 ของรอบนั้น | สุดท้าย | SPEC, FACTS, ledger, card ของทุก candidate, DECISIONS | `release/`, `docs/WALKTHROUGH-TH.md`, `compliance/DECLARATION-final.md`, `src/vnoise/checks/release.py`, test ของตัวเอง | แพ็กเกจ reproducible และ gate report เสนอ 2 ไฟล์ | script แล้ว H4 | ชนิดการตรวจต่างกัน (สร้างซ้ำใน checkout ใหม่) และการตัดสินใจของคน (เลือก final) |
Caps: ไม่เกิน 3 ครั้งต่อ gate นับรอบแรกของ stage ด้วย แล้วยกให้ผู้ใช้

## Current state (เขียนใหม่ทุกครั้งที่จบ session; ไม่เกิน 40 บรรทัด)
- Chain: running · Active stage: S0 Setup และข้อมูล | Stage state: งานและ check ของ stage เสร็จแล้ว H1 เสร็จแล้ว รอคำตัดสินของ script gate โดย S1
- Last snapshot: tag `s0-done-1` บน `main` (commit ที่มี handoff `chain/handoffs/00-setup.md`) | Upstream gate re-verified at start: H0 (ผู้ใช้อนุมัติในแชต บันทึกแล้ว)
- Gate for this stage: script โดย S1 ตอนเริ่ม (`./run pytest -q` และ `./run python -m vnoise.checks all`); H1 โพสต์แล้ว (บรรทัด H1 ข้างล่าง)
- In flight: ไม่มี
- Next action: เปิด S1 ใน session ใหม่ด้วย prompt `chain/prompts/S1.md`
- Blockers / decisions awaited: ไม่มี (ประกาศ external data โพสต์แล้ว จึงไม่ขวางการอัปโหลดครั้งแรกที่ใช้โมเดล)
- Must-read next: `chain/handoffs/00-setup.md`, `reports/sa_profile.md`, `chain/DECISIONS.md` (D-005 ถึง D-008), `research/BRIEF.md`
- Self-check ของ S0: เกณฑ์ C1 ถึง C8 ผ่านทุกข้อ (คำสั่งและผลลัพธ์จริงอยู่ใน handoff); test 175 ข้อผ่าน; check `deps`, `firewall`, `s0` ผ่าน
- ข้อมูลในเครื่อง (อยู่นอก git มี manifest SHA-256 ใน `compliance/manifests/`): `data/raw/vtuad/` 17 GB (525 clip ตรวจ checksum ครบ), `data/processed/vtuad_bank/` (525 clip, 2,511 นาที), `data/processed/sa_bg/` (1,715,779 แถว 10 สถานี)
- `research/BRIEF.md` มีอยู่ในโฟลเดอร์แล้ว (ผู้ใช้บันทึกระหว่างที่ S0 ทำงาน) แต่ยังไม่ถูก commit: S0 ไม่ได้อ่านหรือแตะไฟล์นี้ ให้ S1 ตรวจตาม checklist แล้ว commit
- บรรทัดหัวไฟล์นี้ยังเขียนว่า "Spec: SPEC.md (draft, v1)" ซึ่งอยู่นอกส่วนที่ stage แก้ได้ ผู้ใช้แก้เป็น approved ได้เมื่อสะดวก (status ใน `SPEC.md` เป็น approved แล้ว)

## Gate verdicts and approvals (เพิ่มบรรทัดละหนึ่งรายการ; เจ้าของ gate เป็นผู้เขียน)
- H0 approved 2026-12-08 (user)
- H1 posted 2026-12-08 https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge/discussions/37234
- S0 script gate: PASS 2026-12-08 (S1 start check: ./run pytest -q → 175 passed; ./run python -m vnoise.checks all → deps, firewall, s0 PASS)
- R0 checklist: PASS 2026-12-08 (S1 start check: research/BRIEF.md sections 1–7 present; 19/19 Priors rows cite a source or "no source found")

## Log (เพิ่มต่อท้าย; เก็บราว 10 บรรทัดล่าสุด ย้ายที่เก่ากว่าไป chain/log-archive.md)
- 2026-12-08 planner สร้างแผนและไฟล์เริ่มต้น — ไฟล์การแข่งขัน 6 ไฟล์อยู่ที่ data/raw/zindi/
- 2026-12-08 S0 เริ่ม — session บันทึกบรรทัด H0 และ status ใน SPEC.md แทนผู้ใช้ ตามข้อความ "อนุมัติ H0" ในแชตและคำตอบของผู้ใช้ตอนวางแผน; start check ข้อ 1 ถึง 3 ผ่าน (ขนาดไฟล์ตรง FACTS, ดิสก์ว่าง 343 GiB)
- 2026-12-08 S0 จบ — เกณฑ์ C1 ถึง C8 ผ่านจากการรันของ session เอง (test 175 ข้อ; check deps, firewall, s0 ผ่าน); ดาวน์โหลด VTUAD 4.64 GB ใน 20.4 นาที (รอบแรกล้มเพราะ proxy ของ sandbox ตัดข้อมูล แก้ที่ตัวดาวน์โหลดแล้ว); reference bank 525 clip, background store 1,715,779 แถว; การตัดสินใจ D-005 ถึง D-008; handoff `chain/handoffs/00-setup.md`, gate report `chain/gates/00-setup-report.md`, tag `s0-done-1`; รอ script gate โดย S1 และ H1 โดยผู้ใช้
- 2026-12-08 H1 — ผู้ใช้สั่งในแชตให้ session โพสต์ประกาศด้วย Claude in Chrome แทน (ต่างจากกติกาเดิมที่ให้ผู้ใช้โพสต์เอง) session โพสต์เป็น chat ใหม่ของการแข่งขันด้วยบัญชีของผู้ใช้ เวลา 16:22 น. หัวข้อ "External data declaration: VTUAD v1.3.2 (Zenodo 10.5281/zenodo.23037895)" และบันทึกบรรทัด H1 แทนผู้ใช้; ตรวจหลังโหลดหน้าใหม่: เนื้อหา 43 บรรทัดตรงกับ `compliance/DECLARATION.md` (SHA-256 ของบรรทัดที่ไม่ว่างตรงกัน); ข้อสังเกต: กระดานไม่แปลง Markdown และทำลิงก์ของ URL ในวงเล็บสองจุด (licence, ONC) โดยรวมวงเล็บปิดเข้าไปด้วย ตัวข้อความถูกต้อง; เห็นบนกระดานว่าผู้เข้าแข่งขันบางคนประกาศ VTUAD v1.3.3 (Zenodo record 23773305) ขณะที่ chain นี้ใช้ v1.3.2 ตาม F-40 และ D-003
