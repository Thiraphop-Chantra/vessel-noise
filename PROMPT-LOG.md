# PROMPT-LOG — วิธีที่ prompt แต่ละอันถูกเรียบเรียง (ผู้เขียน: planner; อัปเดตทุกครั้งที่เรียบเรียง prompt ใหม่)

| Session | Model as resolved | Environment | Language | Draft | Reply | How the wording was produced |
|---|---|---|---|---|---|---|
| Chain rules | Claude Fable 5.2 | Claude Code บน Mac ของผู้ใช้ (ส่วนหนึ่งของ CLAUDE.md) | ไทย | drafts/RULES.md | drafts/RULES.reply.md (รอบที่ 2; รอบแรกเก็บที่ drafts/RULES.reply.v1.md) | model-prompt-writer (Skill tool), reference: fable-5-2.md; เรียบเรียงใหม่หลัง pre-delivery check แก้บรรทัด Subagent; session reviewer ที่ใช้ Opus 5.5 อ่านไฟล์เดียวกัน |
| R0 | Claude Opus 5.5 | แอป Claude (chat) เปิด Research mode, ข้อความแรกของบทสนทนาใหม่ | ไทย (ตัว brief เป็นอังกฤษ) | drafts/R0.md | drafts/R0.reply.md | model-prompt-writer (Skill tool), reference: opus-5-5.md |
| S0 | Claude Fable 5.2 | Claude Code บน Mac ของผู้ใช้, ข้อความแรกของ session ใหม่ | ไทย | drafts/S0.md | drafts/S0.reply.md (รอบที่ 2; รอบแรกเก็บที่ drafts/S0.reply.v1.md) | model-prompt-writer (Skill tool), reference: fable-5-2.md; เรียบเรียงใหม่หลัง pre-delivery check แก้บรรทัดนำของรายการหยุด |
| S1 | Claude Fable 5.2 | Claude Code บน Mac ของผู้ใช้, ข้อความแรกของ session ใหม่ | ไทย | drafts/S1.md | drafts/S1.reply.md | model-prompt-writer (Skill tool), reference: fable-5-2.md |
| S2 (ทุกรอบ S2.1 ถึง S2.6) | Claude Fable 5.2 | Claude Code บน Mac ของผู้ใช้, ข้อความแรกของ session ใหม่ | ไทย | drafts/S2.md | drafts/S2.reply.md | model-prompt-writer (Skill tool), reference: fable-5-2.md |
| W1 | Claude Fable 5.2 | Claude Code บน Mac ของผู้ใช้, ข้อความแรกของ session ใหม่ | ไทย | drafts/W1.md | drafts/W1.reply.md | model-prompt-writer (Skill tool), reference: fable-5-2.md |
| W2 | Claude Fable 5.2 | Claude Code บน Mac ของผู้ใช้, ข้อความแรกของ session ใหม่ | ไทย (ตัวบทความเป็นอังกฤษ) | drafts/W2.md | drafts/W2.reply.md | model-prompt-writer (Skill tool), reference: fable-5-2.md |
| S5 | Claude Fable 5.2 | Claude Code บน Mac ของผู้ใช้, ข้อความแรกของ session ใหม่ | ไทย | drafts/S5.md | drafts/S5.reply.md | model-prompt-writer (Skill tool), reference: fable-5-2.md |
| Reviewer (generic; ใช้ที่ gate ของ S1 และ W2) | Claude Opus 5.5 | Claude Code บน Mac ของผู้ใช้, ข้อความแรกของ session ใหม่ | ไทย | drafts/REVIEW.md | drafts/REVIEW.reply.md | model-prompt-writer (Skill tool), reference: opus-5-5.md |
| Fix / resume (generic; ใช้กับ S0, S1, S2, W1, W2, S5) | Claude Fable 5.2 | Claude Code บน Mac ของผู้ใช้, ข้อความแรกของ session ใหม่ | ไทย | drafts/FIX.md | drafts/FIX.reply.md (รอบที่ 2; รอบแรกเก็บที่ drafts/FIX.reply.v1.md) | model-prompt-writer (Skill tool), reference: fable-5-2.md; เรียบเรียงใหม่หลัง pre-delivery check แก้ประโยคเงื่อนไขการหยุด |
