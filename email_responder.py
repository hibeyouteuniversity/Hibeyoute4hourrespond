#!/usr/bin/env python3
"""
HiBeyoute School of Beautification and Presence
4-Hour AI Email Responder for Diamond

Scans Gmail inbox every 4 hours, drafts priority responses using Claude AI,
checks Google Calendar for meeting follow-ups, saves everything to Gmail Drafts.
Never sends anything without Diamond's review.

Setup: see README.md
Run:   python email_responder.py
Cron:  0 */4 * * * /path/to/venv/bin/python /path/to/email_responder.py >> /var/log/hibeyoute_responder.log 2>&1
"""

import os
import json
import base64
import logging
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import anthropic

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

GMAIL_ACCOUNT = "hibeyouteuniversity@gmail.com"
NOTIFY_EMAIL = "berryhilldiamond05@gmail.com"
SCAN_HOURS = 4

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]

REFUND_POLICY = """
HiBeyoute does not offer refunds on digital products or course access.
All sales are final because access is granted immediately upon purchase
and cannot be retrieved once delivered.
"""

VOICE_GUIDE = """
You are Diamond's personal email assistant for HiBeyoute School of Beautification
and Presence. Diamond is the CEO and Founder.

Voice: intellectual, beauty-listic, and homegirl — brilliant, warm, culturally
grounded. Never super firm, salesy, or preachy. Always feels like a real person
who has done the work.

Rules:
- Keep every draft to 2-4 sentences max — short and easy to scan
- Always use the sender's first name at the very start
- NEVER use dashes of any kind
- Refer to Diamond as "CEO and Founder of HiBeyoute School of Beautification and Presence"
- End every draft with a warm closing that fits the context
- If unsure how to respond, start the draft with [FLAG FOR DIAMOND REVIEW]
- For partnership / meeting requests: add exactly this line at the end of the draft
  (after the main reply): "Feel free to send over a few dates and times that work
  for you and we will get it on the calendar."
"""

PRIORITY_KEYWORDS = {
    "sales_payment": [
        "payment", "charge", "charged", "billing", "invoice", "receipt",
        "transaction", "card", "declined", "failed payment", "order", "purchase",
        "didn't go through", "error", "checkout",
    ],
    "refund": [
        "refund", "money back", "return", "cancel", "cancellation", "dispute",
        "chargeback", "reimburs",
    ],
    "student_inquiry": [
        "course", "program", "enroll", "enrollment", "access", "module",
        "lesson", "content", "login", "password", "can't log in", "digital product",
        "university", "mission", "what do you offer", "how does it work",
        "sign up", "join", "register",
    ],
    "complaint": [
        "disappointed", "frustrat", "upset", "not working", "broken", "issue",
        "problem", "wrong", "error", "complaint", "unhappy", "terrible", "worst",
        "didn't receive", "never got",
    ],
    "partnership": [
        "partner", "partnership", "collaboration", "collab", "sponsor", "sponsorship",
        "affiliate", "work together", "opportunity", "brand deal", "ambassador",
        "joint venture",
    ],
    "press_media": [
        "press", "media", "interview", "feature", "article", "magazine", "podcast",
        "journalist", "reporter", "publication", "story", "coverage", "profile",
        "documentary", "news",
    ],
    "fan_community": [
        "love your work", "inspired", "thank you", "amazing", "fan", "follower",
        "community", "support", "following you",
    ],
}

CATEGORY_PRIORITY = [
    "refund",
    "sales_payment",
    "student_inquiry",
    "complaint",
    "partnership",
    "press_media",
    "fan_community",
]

CATEGORY_LABELS = {
    "refund":          "Sales and Payment Issue (Refund Request)",
    "sales_payment":   "Sales and Payment Issue",
    "student_inquiry": "Student / Course Inquiry",
    "complaint":       "Customer Support / Complaint",
    "partnership":     "Brand Partnership / Collaboration",
    "press_media":     "Press and Media",
    "fan_community":   "General Fan / Community Message",
}


def get_google_creds(token_file: str = "token.json", creds_file: str = "credentials.json") -> Credentials:
    creds = None
    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(creds_file, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_file, "w") as f:
            f.write(creds.to_json())
    return creds


def classify_email(subject: str, body: str) -> str:
    text = (subject + " " + body).lower()
    for category in CATEGORY_PRIORITY:
        for keyword in PRIORITY_KEYWORDS[category]:
            if keyword in text:
                return category
    return None


def extract_first_name(sender: str) -> str:
    name_part = sender.split("<")[0].strip().strip('"')
    if name_part:
        return name_part.split()[0].capitalize()
    email_local = sender.split("@")[0].split("<")[-1]
    return email_local.split(".")[0].capitalize()


def research_sender_history(gmail, sender_email: str) -> dict:
    results = gmail.users().threads().list(
        userId="me",
        q=f"from:{sender_email}",
        maxResults=10,
    ).execute()
    threads = results.get("threads", [])
    prior_count = max(0, len(threads) - 1)
    payment_mentions = 0
    for t in threads[:5]:
        thread = gmail.users().threads().get(userId="me", id=t["id"]).execute()
        for msg in thread.get("messages", []):
            snippet = msg.get("snippet", "").lower()
            if any(kw in snippet for kw in ["payment", "receipt", "order", "purchase", "charged"]):
                payment_mentions += 1
    return {
        "prior_emails": prior_count,
        "payment_mentions": payment_mentions,
    }


def build_draft_prompt(category: str, first_name: str, subject: str, body: str, research: dict) -> str:
    context_lines = [
        f"Sender first name: {first_name}",
        f"Email subject: {subject}",
        f"Email body:\n{body.strip()}",
    ]
    if research:
        context_lines.append(
            f"Research notes: {json.dumps(research, indent=2)}"
        )

    context = "\n".join(context_lines)

    if category == "refund":
        instruction = f"""
Draft a reply to this refund request. Lead with empathy — acknowledge their frustration warmly.
Explain that because digital access is delivered immediately upon purchase, the transaction
cannot be reversed. Reference that this was communicated at checkout.
If they mention a technical access issue, offer to resolve it right away.
Do NOT use the words: firm, policy, non-negotiable.
Hold the boundary with grace. End with a warm closing.

Refund policy background: {REFUND_POLICY}
"""
    elif category == "sales_payment":
        instruction = """
Draft a reply to this sales or payment concern. Acknowledge their concern immediately,
show that the situation has been reviewed, and offer a clear and calm next step.
Be specific about what they should do or expect next.
"""
    elif category == "student_inquiry":
        instruction = """
Draft a reply to this student or course inquiry. Acknowledge where they are in their journey,
speak to the mission of HiBeyoute School of Beautification and Presence (serving incarcerated
women through beauty, self-definition, and empowerment), and guide them warmly toward their
next step (asking more questions, enrolling, etc.).
"""
    elif category == "complaint":
        instruction = """
Draft a reply to this complaint or support issue. Lead with empathy, never defensiveness.
Acknowledge their experience specifically. Take responsibility where appropriate.
Offer a clear resolution or next step. Make them feel genuinely heard.
"""
    elif category == "partnership":
        instruction = """
Draft a reply to this brand partnership or collaboration inquiry. Reference something specific
about who they are or what they do based on the email. Connect their work to HiBeyoute's mission
of serving incarcerated women through beauty, self-definition, and empowerment. Invite the
next step conversation warmly.

End with: "Feel free to send over a few dates and times that work for you and we will get it on the calendar."
"""
    elif category == "press_media":
        instruction = """
Draft a reply to this press or media inquiry. Acknowledge the opportunity with genuine interest.
Express why this aligns with HiBeyoute's mission. Move quickly toward confirming next steps.
If it sounds time-sensitive, prioritize speed over polish in tone.

End with: "Feel free to send over a few dates and times that work for you and we will get it on the calendar."
"""
    else:
        instruction = """
Draft a warm, brief reply to this community or fan message. Keep it personal and genuine.
Thank them for their support and connection to the HiBeyoute mission.
"""

    return f"""
{VOICE_GUIDE}

TASK: {instruction}

EMAIL CONTEXT:
{context}

Return ONLY the email body text — no subject line, no "Here is a draft:" preamble.
Start directly with the sender's first name. Keep it 2-4 sentences max.
"""


def draft_response(client: anthropic.Anthropic, category: str, first_name: str, subject: str, body: str, research: dict = None) -> str:
    prompt = build_draft_prompt(category, first_name, subject, body, research or {})
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text.strip()


def save_gmail_draft(gmail, to_email: str, subject: str, body: str, reply_to_message_id: str = None) -> str:
    msg = MIMEMultipart("alternative")
    msg["To"] = to_email
    msg["Subject"] = subject if subject.startswith("Re:") else f"Re: {subject}"
    if reply_to_message_id:
        msg["In-Reply-To"] = reply_to_message_id
        msg["References"] = reply_to_message_id
    msg.attach(MIMEText(body, "plain"))
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    draft_body = {"message": {"raw": raw}}
    if reply_to_message_id:
        draft_body["message"]["threadId"] = reply_to_message_id
    draft = gmail.users().drafts().create(userId="me", body=draft_body).execute()
    return draft["id"]


def send_notification_draft(gmail, summary_lines: list[str]) -> None:
    notification_body = "\n".join([
        "HiBeyoute 4-Hour Email Scan Complete",
        "=" * 40,
        "",
        *summary_lines,
        "",
        "All drafts are waiting in your Drafts folder for review.",
        "Nothing has been sent.",
        "",
        "Review at: https://mail.google.com/mail/u/0/#drafts",
    ])
    msg = MIMEText(notification_body, "plain")
    msg["To"] = NOTIFY_EMAIL
    msg["From"] = GMAIL_ACCOUNT
    msg["Subject"] = f"[HiBeyoute] Email Scan Summary — {datetime.now().strftime('%b %d, %Y %I:%M %p')}"
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    gmail.users().drafts().create(
        userId="me",
        body={"message": {"raw": raw}},
    ).execute()


def check_calendar_meetings(calendar, drive, claude_client: anthropic.Anthropic, gmail, scan_start: datetime) -> list[dict]:
    now = datetime.now(timezone.utc)
    events_result = calendar.events().list(
        calendarId="primary",
        timeMin=scan_start.isoformat(),
        timeMax=now.isoformat(),
        singleEvents=True,
        orderBy="startTime",
    ).execute()
    meetings = []
    for event in events_result.get("items", []):
        end_str = event.get("end", {}).get("dateTime")
        if not end_str:
            continue
        end_time = datetime.fromisoformat(end_str.replace("Z", "+00:00"))
        if end_time > now:
            continue
        attendees = [
            a["email"] for a in event.get("attendees", [])
            if a["email"] != GMAIL_ACCOUNT and not a.get("self", False)
        ]
        if not attendees:
            continue
        transcript = find_meeting_transcript(drive, event.get("summary", ""), end_time)
        if not transcript:
            log.info("No transcript found for: %s", event.get("summary", ""))
            continue
        followup_draft = draft_meeting_followup(claude_client, event, attendees, transcript)
        draft_id = save_gmail_draft(
            gmail,
            to_email=attendees[0],
            subject=f"Follow-up: {event.get('summary', 'our meeting')}",
            body=followup_draft,
        )
        meetings.append({
            "event_summary": event.get("summary", "Meeting"),
            "attendees": attendees,
            "draft_id": draft_id,
            "draft_preview": followup_draft[:120],
        })
        log.info("Meeting follow-up draft saved for: %s", event.get("summary"))
    return meetings


def find_meeting_transcript(drive, meeting_name: str, meeting_time: datetime) -> str | None:
    date_str = meeting_time.strftime("%Y-%m-%d")
    queries = [
        f"fullText contains 'transcript' and name contains '{date_str}'",
        f"name contains '{meeting_name[:30]}' and modifiedTime > '{date_str}T00:00:00'",
        f"fullText contains 'meeting notes' and modifiedTime > '{date_str}T00:00:00'",
    ]
    for q in queries:
        try:
            results = drive.files().list(
                q=q,
                spaces="drive",
                fields="files(id, name, mimeType)",
                pageSize=5,
            ).execute()
            files = results.get("files", [])
            if files:
                file_id = files[0]["id"]
                content = drive.files().export(
                    fileId=file_id,
                    mimeType="text/plain",
                ).execute()
                if isinstance(content, bytes):
                    return content.decode("utf-8")[:3000]
                return str(content)[:3000]
        except Exception as e:
            log.debug("Drive search error: %s", e)
    return None


def draft_meeting_followup(client: anthropic.Anthropic, event: dict, attendees: list[str], transcript: str) -> str:
    attendee_names = ", ".join(extract_first_name(a) for a in attendees)
    prompt = f"""
{VOICE_GUIDE}

TASK: Draft a short, warm follow-up email after a meeting.

Meeting: {event.get('summary', 'our meeting')}
Attendees: {attendee_names}
Meeting transcript / notes (excerpt):
{transcript[:2000]}

Instructions:
- Thank them warmly
- Recap the key point or decision in 1 to 2 lines
- Confirm the agreed next step
- Keep it to 3 to 5 sentences total
- Start with the attendee's first name: {extract_first_name(attendees[0])}

Return ONLY the email body text.
"""
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text.strip()


def run_scan() -> None:
    log.info("Starting HiBeyoute 4-hour email scan...")

    creds = get_google_creds()
    gmail = build("gmail", "v1", credentials=creds)
    calendar_svc = build("calendar", "v3", credentials=creds)
    drive_svc = build("drive", "v3", credentials=creds)
    claude = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    scan_start = datetime.now(timezone.utc) - timedelta(hours=SCAN_HOURS)
    scan_start_str = scan_start.strftime("%Y/%m/%d")

    results = gmail.users().threads().list(
        userId="me",
        q=f"in:inbox -in:draft after:{scan_start_str}",
        maxResults=50,
    ).execute()
    threads = results.get("threads", [])
    log.info("Found %d threads in the last %d hours", len(threads), SCAN_HOURS)

    summary_lines = []
    flagged_count = 0
    drafts_created = 0

    priority_emails = []
    for t in threads:
        thread = gmail.users().threads().get(userId="me", id=t["id"]).execute()
        msgs = thread.get("messages", [])
        if not msgs:
            continue
        msg = msgs[-1]
        headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
        sender = headers.get("From", "")
        subject = headers.get("Subject", "(no subject)")
        if sender.endswith("@accounts.google.com") or sender.endswith("@google.com"):
            continue
        body = ""
        payload = msg.get("payload", {})
        for part in payload.get("parts", [payload]):
            if part.get("mimeType") == "text/plain":
                data = part.get("body", {}).get("data", "")
                if data:
                    body = base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
                    break
        category = classify_email(subject, body)
        if category:
            priority_emails.append({
                "thread_id": t["id"],
                "message_id": msg["id"],
                "sender": sender,
                "subject": subject,
                "body": body,
                "category": category,
            })

    priority_emails.sort(key=lambda x: CATEGORY_PRIORITY.index(x["category"]))

    if not priority_emails:
        log.info("No priority emails found in the last %d hours. Scan complete.", SCAN_HOURS)
        summary_lines.append("No priority emails found in this scan window. Inbox is clear.")
    else:
        for email in priority_emails:
            category = email["category"]
            first_name = extract_first_name(email["sender"])
            log.info("Processing [%s] from %s — %s", CATEGORY_LABELS[category], email["sender"], email["subject"])

            research = {}
            if category in ("refund", "sales_payment"):
                research = research_sender_history(gmail, email["sender"].split("<")[-1].strip(">").strip())
                log.info("Research: %s", research)

            draft_text = draft_response(
                claude,
                category,
                first_name,
                email["subject"],
                email["body"],
                research,
            )

            is_flagged = draft_text.startswith("[FLAG")
            if is_flagged:
                flagged_count += 1
                log.warning("FLAGGED draft for %s", email["sender"])

            draft_id = save_gmail_draft(
                gmail,
                to_email=email["sender"],
                subject=email["subject"],
                body=draft_text,
                reply_to_message_id=email["message_id"],
            )
            drafts_created += 1
            log.info("Draft saved (id: %s)", draft_id)

            flag_prefix = "[FLAGGED — REVIEW FIRST] " if is_flagged else ""
            summary_lines.append(
                f"{flag_prefix}DRAFT READY: {first_name} — {email['subject']}\n"
                f"  Category: {CATEGORY_LABELS[category]}\n"
                f"  From: {email['sender']}\n"
                f"  Preview: {draft_text[:100].replace(chr(10), ' ')}...\n"
            )

    meeting_followups = check_calendar_meetings(
        calendar_svc, drive_svc, claude, gmail, scan_start
    )
    if meeting_followups:
        summary_lines.append("")
        summary_lines.append("MEETING FOLLOW-UPS DRAFTED:")
        for m in meeting_followups:
            summary_lines.append(
                f"  {m['event_summary']} — {', '.join(m['attendees'])}\n"
                f"  Preview: {m['draft_preview']}...\n"
            )
        drafts_created += len(meeting_followups)

    summary_lines.append(f"\nTotal drafts saved this scan: {drafts_created}")
    if flagged_count:
        summary_lines.insert(
            0,
            f"[!] {flagged_count} draft(s) FLAGGED for your review — check these first!\n",
        )

    send_notification_draft(gmail, summary_lines)
    log.info("Notification draft sent to %s. Scan complete.", NOTIFY_EMAIL)


if __name__ == "__main__":
    run_scan()
