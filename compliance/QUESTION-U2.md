# ร่างคำถามถึงผู้จัด (U2) — ยังไม่โพสต์ รอผู้ใช้อนุมัติ

ผู้ใช้เป็นคนโพสต์เองบน discussion board ของการแข่งขัน (session ไม่โพสต์) หลังโพสต์ให้เปิดดูว่าโพสต์ขึ้นจริง แล้วเพิ่มบรรทัดใต้ "Gate verdicts and approvals" ใน `chain/LEDGER.md`:
`- U2 question posted <วันที่ UTC> <URL>` และเมื่อผู้จัดตอบ: `- U2 answer <วันที่ UTC>: allowed <URL>` หรือ `- U2 answer <วันที่ UTC>: not allowed <URL>`
ถ้าคำตอบคือ not allowed: ไม่เลือก candidate ที่พึ่ง variant ชุด B เป็น final (D-101 ข้อ 8) และ S5 จะรายงานตามนั้น

## Title
Adding further pre-declared simulator variants after public feedback, with nothing tuned on scores or test inputs

## Body
Hello Zindi team,

A compliance question that follows on from threads 36366 and 36407.

My pipeline trains only on my own simulated mixtures: the released South African backgrounds plus the declared VTUAD v1.3.2 references. Before my first submission I wrote down and committed a fixed set of simulator variants. My first complete submissions scored far below my own validation on the public leaderboard. I read that only as: the variants I declared do not describe the hidden generation well.

Before the deadline I would like to do the following, and I want to be sure it is inside the rules:

1. Add one small, closed second set of simulator variants. Each one is written down and committed before any model is trained on it. Each is justified only from the published task description, the starter notebook, acoustics and published literature. No parameter comes from Test.csv, from statistics of the test inputs, or from fitting to leaderboard scores.
2. Train complete models on these pre-declared variants and submit them as complete, compliant submissions.
3. Compare the public scores of those complete submissions only to choose my final entries. No simulator parameter, scale, calibration or blend weight is adjusted with a public score; those come from my own validation data.
4. Freeze the variant set after this single addition and disclose the full timeline in my code package.

Is this acceptable? If it is not, which step is the problem?

Thank you.
