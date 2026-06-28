# HiBeyoute Email Responder — System Reference

**Account:** hibeyouteuniversity@gmail.com  
**Schedule:** Every 4 hours (runs at :07 past each 4-hour mark)  
**Mode:** Scan only — all drafts saved to Gmail Drafts, nothing is ever sent

---

## What runs each scan

1. **Gmail scan** — searches `in:inbox newer_than:4h` and classifies each email by priority category
2. **Research phase** — for Sales/Payment and Brand Partnership emails, gathers context before drafting
3. **Draft phase** — writes a response in Diamond's voice, saves to Gmail Drafts
4. **Calendar check** — finds meetings that ended in the last 4 hours
5. **Drive check** — locates transcripts or notes for those meetings
6. **Follow-up drafts** — writes warm follow-up emails for completed meetings, saves to Gmail Drafts
7. **Notification** — sends Diamond a push notification summarizing every draft created (or confirming a clean scan)

---

## Priority order (processed in this order every scan)

| Priority | Category | Response window |
|---|---|---|
| 1 | Sales and Payment Issues | 2 to 4 hours — ALWAYS first |
| 2 | Student and Course Inquiries | 24 hours |
| 3 | Customer Support and Complaints | 24 hours |
| 4 | Brand Partnerships and Collaborations | 48 hours |
| 5 | Press and Media | 48 hours |
| 6 | General Fan and Community Messages | 2 to 3 times per week |

---

## Refund rule

All digital product sales are final. Access is granted immediately upon purchase and cannot be reversed. Respond with empathy. Never use the words firm, policy, or non-negotiable. If there is a technical issue, offer to resolve it.

---

## Draft voice rules

- Start with the sender's first name
- Diamond's voice: intellectual, beauty-listic, homegirl — warm, brilliant, grounded
- 2 to 4 sentences max
- No dashes of any kind
- Never super firm, salesy, or preachy
- Refer to Diamond as CEO and Founder of HiBeyoute School of Beautification and Presence
- End with a warm closing
- For meeting or partnership requests: "Feel free to send over a few dates and times that work for you and we will get it on the calendar."
- When unsure: write [FLAG FOR DIAMOND REVIEW] at the top — never guess

---

## Cron job details

- **Expression:** `7 */4 * * *` (fires at 0:07, 4:07, 8:07, 12:07, 16:07, 20:07 UTC)
- **Stored in:** `.claude/scheduled_tasks.json`
- **Auto-expires:** 7 days from creation (renews each session start)
- **Job ID:** 8db1c76d

---

## Prompt reference

Full scan prompt: `email_responder_prompt.md`
