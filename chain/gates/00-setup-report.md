# Gate report: S0 — Setup และข้อมูล      2026-12-08
**Self-check result:** PASS     **Decision needed:** คุณจะโพสต์ข้อความประกาศ external data ในหัวข้อ "ข้อความประกาศสำหรับ H1" ข้างล่าง บน discussion board ของการแข่งขันหรือไม่ (ใช่หรือไม่ใช่)
(การตัดสินใจของผู้ใช้คือคำตัดสินของ gate ผู้ใช้เป็นคนบันทึกใน ledger)

S0 เสร็จครบทุกข้อ: โปรเจกต์รันได้จากไฟล์ lock, ข้อมูลที่กติกาอนุญาตอยู่ในเครื่องและตรวจ checksum แล้ว, มี test firewall, ตัวตรวจ submission, candidate ค่าคงที่ และร่างประกาศ สิ่งที่รอคุณมีอย่างเดียวคือ H1 ซึ่งต้องเสร็จก่อนการอัปโหลดครั้งแรกที่ใช้โมเดล และไม่ขวางการเปิด S1

## Evidence — หลักฐาน (ผลลัพธ์จริง ไม่ใช่คำกล่าวอ้าง)
คำสั่งเต็มและผลลัพธ์ของทุกข้ออยู่ใน `chain/handoffs/00-setup.md`
- C1: สร้างสภาพแวดล้อมใหม่จาก lock (`uv sync --locked`) แล้วรัน `./run python -m vnoise.checks deps` → `[PASS] deps` ทั้งสภาพแวดล้อมใหม่และ `.venv`; 47 แพ็กเกจในไฟล์ lock, ไม่มี AutoML หรือ client ของบริการเสียเงิน  ✅
- C2: South African archive `14/14 OK`; VTUAD `14/14 MD5 OK`, `10/10 SHA-256 OK`, archive ที่ประกอบแล้วตรงทั้งขนาดและ SHA-256, WAV `525/525 OK`; มี 4 ไฟล์เล็กที่ต้นทางไม่มี SHA-256 จึงตรวจได้เฉพาะ MD5  ✅
- C3: `clips in index 525, WAV files 525`; `./run pytest tests/test_reference.py -q` → `13 passed`; cache ต่างจากฟังก์ชันอ้างอิง 0.0 บน clip สุ่ม 5 ตัว  ✅
- C4: `./run pytest tests/test_sa_store.py -q` → `27 passed`; จำนวนแถวตรง `stations.csv` ทุกสถานี รวม 1,715,779  ✅
- C5: `./run pytest tests/test_firewall.py -q` → `11 passed`; `./run python -m vnoise.checks firewall` → `violations: 0`  ✅
- C6: `./run python -m vnoise.submit validate candidates/c00-constant/submission.csv` → `PASS ... rows=1500`  ✅
- C7: `./run python -m vnoise.checks s0` → `every field of sources.yaml is stated: yes`, `[PASS] s0`  ✅
- C8: `git status --short SPEC.md chain/FACTS.md RUN.md chain/prompts` ว่างเปล่า; `shasum -a 256 -c compliance/manifests/zindi_raw.sha256` → `OK` ทั้ง 6 ไฟล์  ✅
- Gate script ที่ S1 จะรันซ้ำ: `./run pytest -q` → `175 passed`; `./run python -m vnoise.checks all` → `[PASS]` ทั้ง deps, firewall, s0  ✅

## ข้อความประกาศสำหรับ H1 (คัดลอกทั้งบล็อกไปโพสต์)
หัวข้อโพสต์ที่แนะนำ: `External data declaration: VTUAD v1.3.2 (Zenodo 10.5281/zenodo.23037895)`
ข้อความข้างล่างตรงกับ `compliance/DECLARATION.md` ทุกตัวอักษร เขียนเป็น Markdown ถ้ากระดานไม่แปลง Markdown ก็ยังอ่านได้ตามปกติ หลังโพสต์ให้เปิด URL ดูว่าขึ้นจริง แล้วเพิ่มบรรทัด `- H1 posted <วันที่> <URL ของโพสต์>` ใต้ "Gate verdicts and approvals" ใน `chain/LEDGER.md`

````markdown
# External data declaration: VTUAD v1.3.2

This post declares the external data used in my solution to the French Embassy Underwater Vessel Noise Challenge, with the URL, version, preprocessing and access requirements that the rules ask for. One external source is used. No other external data is used.

## Source

- Dataset: VTUAD: An AIS-Auto-Labeled Vessel-Type Underwater Acoustic Dataset Reconstructed from Ocean Networks Canada Archives
- Authors: Hao Yuan, Wenbo Wang, Tian Li, Guici Chen, Lingjiang Zeng, Sixian Liu
- DOI: 10.5281/zenodo.23037895
- URL: https://zenodo.org/records/23037895
- Version: 1.3.2
- Licence: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)
- Upstream data: Ocean Networks Canada, Oceans 3.0 (https://doi.org/10.17616/R3RW43)
- Access: Open access. Direct HTTPS download from Zenodo; no registration, approval or payment is required.

## Files used

Fourteen files of the record, about 4.6 GB in total.

Audio, the strict-interval clips only (525 clips):

- vtuad_strict_wav_vessel.zip.part01
- vtuad_strict_wav_vessel.zip.part02
- vtuad_strict_wav_vessel.zip.part03
- vtuad_strict_wav_background.zip

Clip tables:

- registry_anonymized.csv
- metadata.csv
- clip_acoustic_stats.csv
- vtuad_wraparound_splice_clips_v1.csv

Documentation and checksum lists:

- vtuad_wraparound_splice_clips_v1_README.md
- dataset_card.md
- SHA256SUMS.txt
- strict_interval_wav_SHA256SUMS.txt
- README_vtuad_strict_wav_vessel_parts.txt
- CITATION.cff

Not used: the per-class WAV archives and the log-mel feature stores of the same record, HearMyShip, and any other Ocean Networks Canada data.

## Preprocessing

1. The three parts of vtuad_strict_wav_vessel.zip are concatenated in order as the record's README describes, and the restored archive is checked against the size and SHA-256 stated there.
2. Both strict-interval archives are extracted and every WAV clip is verified against the record's per-clip SHA-256 list.
3. Each clip (32 kHz, one channel) is read as full-scale floating-point samples and converted with the reference conversion of the challenge's starter notebook (function minute_band_power): non-overlapping 2-second segments, removal of each segment's mean, a one-sided power spectral density with a Hann window, and summation into the 25 deci-decade bands with centres from 31.6 Hz to 7.94 kHz.
4. The band power of every complete 2-second segment is kept, and minute values are the linear mean of 30 consecutive segments. No calibration to acoustic pressure is applied; the digital gain of the recordings is treated as arbitrary.
5. From registry_anonymized.csv the clip label, the pseudonymous hull_id, the UTC interval, the class code, the length and the beam are used. Clips are grouped by hull_id so that a hull never appears on both sides of a validation split. Vessel identifiers (MMSI) are not used.

## Use

The band-energy summaries of these clips are mixed, with our own augmentation, into the released South African background measurements to build simulated training and validation windows with known targets.

## Test inputs

Test.csv is used for inference only. It is not used for training, fitting, calibration, pseudo-labelling, validation, simulator design or matching against any recording.

## Attribution

VTUAD (rebuilt) v1.3.2 by Hao Yuan, Wenbo Wang, Tian Li, Guici Chen, Lingjiang Zeng and Sixian Liu, licensed under CC BY 4.0, derived from data of Ocean Networks Canada, Oceans 3.0. The audio was converted into band-energy summaries as described under Preprocessing. No original audio is redistributed.
````

## What changed — สิ่งที่เปลี่ยน
- `run`, `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore` — สภาพแวดล้อม Python 3.13 ที่ล็อกเวอร์ชัน และตัวรันคำสั่ง
- `src/vnoise/reference.py` — ฟังก์ชันอ้างอิงของผู้จัด (คัดลอกตามตัวอักษร) และตัวคำนวณราย 2 วินาที
- `src/vnoise/io/` — paths, checksum, แตก archive อย่างปลอดภัย, ตัวดาวน์โหลด Zenodo, background store, reference bank, รายงาน profile
- `src/vnoise/infer.py`, `src/vnoise/submit.py` — ตัวอ่าน Test.csv ตัวเดียว และตัวตรวจ submission
- `src/vnoise/checks/` — โครง check และ check `deps`, `firewall`, `s0`
- `tests/` — 12 ไฟล์ 175 test
- `data/raw/vtuad/`, `data/raw/zindi/sa/`, `data/processed/vtuad_bank/`, `data/processed/sa_bg/` — ข้อมูล (อยู่นอก git)
- `reports/sa_profile.md` — รายงานข้อมูล train
- `compliance/` — ร่างประกาศ, รายการแหล่งข้อมูล, manifest SHA-256, metadata ของ Zenodo record
- `candidates/c00-constant/` — candidate ค่าคงที่
- `chain/DECISIONS.md` (D-005 ถึง D-008), `chain/handoffs/00-setup.md`, `chain/LEDGER.md` (H0, Current state, Log), `SPEC.md` (status เป็น approved ตามที่คุณสั่ง), `SOURCES.md`, `docs/superpowers/plans/2026-12-08-s0-setup.md`

## Findings that affect later stages — ข้อค้นพบที่กระทบ stage ถัดไป
- South African data มี 653 แถวที่ทุก band เท่ากับ −156.5 dB (ค่า sentinel) S0 จึงนิยามแถว valid ว่าต้องผ่าน QC flag ครบสามตัว (D-007) ถ้า S1 ใช้แถวที่ไม่ valid ต้องกรองค่านี้เอง
- สถานี 3 และ 6 ไม่มีหน้าต่าง 15 นาทีเต็มเลย และสถานี 7 กับ 9 มีน้อยมาก เพราะเครื่องบันทึกทำงานเป็นช่วงสั้น หน้าต่างเต็มร้อยละ 62 มาจากสถานี 1 แห่งเดียว
- clip ของ VTUAD สั้น: มัธยฐาน 3 นาที และมีเพียง 23 จาก 525 clip ที่ยาว 15 นาทีขึ้นไป
- มี 8,684 แถวจากไฟล์ชนิด `MinRes_ERROR` ที่สถานี 1 ระดับเสียงสูงกว่าปกติราว 17 dB เอกสารของ archive ไม่ได้อธิบายชนิดนี้
- มัธยฐานของระดับเสียงรายสถานีต่างกัน 29 dB ที่ band 1000 Hz และถึง 52 dB ที่ band 7943.3 Hz จึงเทียบระดับสัมบูรณ์ข้ามเครื่องบันทึกไม่ได้
- PyTorch MPS ใช้ไม่ได้ภายใน sandbox งานเทรนที่ต้องใช้ MPS ต้องให้คุณอนุมัติรันนอก sandbox

## Deviations from spec — สิ่งที่ต่างจาก spec (และข้อเสนอแก้ spec ถ้ามี)
- ไม่มีสิ่งใดต่างจาก `SPEC.md` และไม่มีข้อเสนอแก้ spec
- สิ่งที่ต่างจากแผนของ S0 ที่คุณอนุมัติ (เหตุผลอยู่ใน D-005 ถึง D-008 และใน handoff): นิยามแถว valid ใช้ QC flag สามตัวแทนสองตัว; เพิ่มคอลัมน์ `file_kind` กับ `n_error_rows`; ตัวดาวน์โหลดเปลี่ยนจาก urllib เป็น `http.client` หลังรอบแรกล้ม; firewall ค้นข้อความทุกไฟล์แทนการอ่านโครงสร้างโค้ด; เพิ่ม test ของรายงาน profile
- ไฟล์นอกรายการ "เขียนได้" ของ stage: `SOURCES.md` (คุณอนุมัติตอนวางแผน) และ `.python-version` (ส่วนของสภาพแวดล้อม uv)
- ไม่มี reviewer แยกตามที่ prompt ของ S0 กำหนด การตรวจปิดท้ายเป็นการทบทวนโดย session เอง ซึ่งอ่อนกว่าผู้ตรวจอิสระ S1 จะรัน script gate ซ้ำ

## Blocked / waiting on — ติดอยู่ที่ใคร (เจ้าของ)
- H1: โพสต์ประกาศและบันทึก URL ใน ledger (คุณ) ก่อนการอัปโหลดครั้งแรกที่ใช้โมเดล
- คำตัดสินของ script gate: S1 รัน `./run pytest -q` และ `./run python -m vnoise.checks all` ตอนเริ่ม (S1)

## External content used — เนื้อหาภายนอกที่ใช้
- X1 (README ของ Zenodo record เรื่องการประกอบ archive; อยู่ใน handoff) — มีผลต่อ: ค่าขนาดและ SHA-256 ที่ใช้ยอมรับ archive ที่ประกอบแล้ว
- X2 (metadata ของ Zenodo record; อยู่ใน handoff) — มีผลต่อ: การตรวจว่า licence และเวอร์ชันตรงกับ F-40 ก่อนดาวน์โหลด
- README และ DATA_DICTIONARY ใน South African archive กับ starter notebook ถูกอ่านเป็นข้อมูล — มีผลต่อ: การเลือก QC flag, ข้อควรระวังใน `reports/sa_profile.md` และฟังก์ชันอ้างอิง ไม่พบข้อความเชิงสั่งที่น่าสงสัย

## Spot-checks for you — จุดให้คุณสุ่มตรวจ (ไม่เกิน 3 ข้อ ราว 2 นาที)
1. เปิด https://zenodo.org/records/23037895 แล้วดูว่า version เป็น 1.3.2 และ licence เป็น CC BY 4.0 ตรงกับข้อความประกาศ
2. รัน `./run python -m vnoise.checks all` ใน Terminal ที่โฟลเดอร์โปรเจกต์ ควรได้ `[PASS] deps`, `[PASS] firewall`, `[PASS] s0`
3. เปิด `candidates/c00-constant/submission.csv` ดูว่าสามบรรทัดแรกเป็นหัวคอลัมน์ `ID,share_added_vessel,score_added_vessel` ตามด้วยค่า `0.1,0.5`
