"""
HiBeyoute School of Beautification and Presence
AI Email Responder — Diamond's 4-Hour Inbox Scan

Standalone deployment script. Requires:
  - Google OAuth credentials (credentials.json) with Gmail, Calendar, Drive scopes
  - Anthropic API key (ANTHROPIC_API_KEY env var)
  - Python packages: see requirements.txt

Run: python email_responder.py
"""

import os
import json
import base64
import datetime
import re
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import anthropic
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

GMAIL_ADDRESS = "hibeyouteuniversity@gmail.com"
SCAN_WINDOW_HOURS = 4

GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]

PRIORITY_CATEGORIES = {
    1: "Sales and Payment Issues",
    2: "Student and Course Inquiries",
    3: "Customer Support and Complaints",
    4: "Brand Partnerships and Collaborations",
    5: "Press and Media",
    6: "General Fan and Community Messages",
    0: "Not Priority",
}

REFUND_POLICY = (
    "All sales of digital products and course access are final. "
    "Access is granted immediately upon purchase and cannot be retrieved once delivered. "
    "The policy is communicated at checkout."
)

VOICE_SYSTEM_PROMPT = """You are drafting emails for Diamond, CEO and Founder of HiBeyoute School of Beautification and Presence.

Diamond's voice: intellectual, beauty-listic, homegirl. Brilliant, warm, grounded. Speaks with clarity and cultural depth.

Rules for every draft:
- 2 to 4 sentences. Short and scannable.
- Open with the sender's first name.
- Never use dashes of any kind.
- Never sound super firm, salesy, or preachy.
- If the right response is unclear, open the draft with: [FLAG FOR DIAMOND REVIEW]
- Refer to Diamond as the CEO and Founder of HiBeyoute School of Beautification and Presence.
- Close with a warm closing that fits the context.
- For partnership or collaboration meeting requests, end with: "Feel free to send over a few dates and times that work for you and we will get it on the calendar."

Refund request rules:
- Lead with empathy. Acknowledge the frustration.
- Explain that because digital access is delivered immediately the transaction cannot be reversed.
- Reference that this is communicated at checkout.
- Offer to resolve any technical access issues immediately.
- Never use the words: firm, policy, or non-negotiable.

Voice context by category:
- Sales/Payment: Acknowledge the concern immediately, show it was reviewed, offer a clear and calm next step.
- Student Inquiry: Acknowledge where they are in their journey, speak to the mission, guide toward next step with warmth.
- Complaint: Lead with empathy never defensiveness, acknowledge the experience, offer resolution.
- Brand Partnership: Reference something specific from research, connect to HiBeyoute mission, invite next step.
- Press/Media: Acknowledge the opportunity, express genuine interest, confirm next steps quickly.

Return only the draft email body. No subject line. No extra commentary."""

# ---------------------------------------------------------------------------
# Google authentication
# ---------------------------------------------------------------------------


def authenticate_google():
    """Runs OAuth flow and returns (gmail_service, calendar_service, drive_service)."""
    creds = None
    token_path = "token.json"

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, GOOGLE_SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", GOOGLE_SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w") as f:
            f.write(creds.to_json())

    gmail = build("gmail", "v1", credentials=creds)
    calendar = build("calendar", "v3", credentials=creds)
    drive = build("drive", "v3", credentials=creds)
    return gmail, calendar, drive


# ---------------------------------------------------------------------------
# Gmail helpers
# ---------------------------------------------------------------------------


def get_recent_threads(gmail, hours=SCAN_WINDOW_HOURS):
    """Return threads received in the last `hours` hours, excluding drafts/sent."""
    after_ts = int(
        (datetime.datetime.utcnow() - datetime.timedelta(hours=hours)).timestamp()
    )
    query = f"in:inbox after:{after_ts}"
    result = gmail.users().threads().list(userId="me", q=query, maxResults=50).execute()
    return result.get("threads", [])


def get_thread_details(gmail, thread_id):
    """Fetch full thread content and return a parsed dict."""
    thread = gmail.users().threads().get(userId="me", id=thread_id, format="full").execute()
    messages = thread.get("messages", [])
    if not messages:
        return None

    first = messages[0]
    headers = {h["name"].lower(): h["value"] for h in first.get("payload", {}).get("headers", [])}

    body = ""
    payload = first.get("payload", {})
    if payload.get("body", {}).get("data"):
        body = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    else:
        for part in payload.get("parts", []):
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                body = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
                break

    sender_email = headers.get("from", "")
    sender_name = re.split(r"[<\s]", sender_email)[0].strip('"').strip()

    return {
        "thread_id": thread_id,
        "message_id": first["id"],
        "subject": headers.get("subject", "(no subject)"),
        "from": sender_email,
        "sender_name": sender_name,
        "body": body[:3000],
        "snippet": first.get("snippet", ""),
    }


def save_gmail_draft(gmail, to, subject, body, reply_to_message_id=None):
    """Save a draft to Gmail drafts folder. Never sends."""
    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["Subject"] = subject
    if reply_to_message_id:
        msg["In-Reply-To"] = reply_to_message_id
        msg["References"] = reply_to_message_id
    msg.attach(MIMEText(body, "plain"))

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    draft_body = {"message": {"raw": raw}}
    if reply_to_message_id:
        draft_body["message"]["threadId"] = reply_to_message_id

    draft = gmail.users().drafts().create(userId="me", body=draft_body).execute()
    return draft["id"]


# ---------------------------------------------------------------------------
# Email classification
# ---------------------------------------------------------------------------


def classify_email(thread, client):
    """Return (priority_number, category_name) for a thread."""
    prompt = f"""Classify this email into exactly one of the following categories by number:
1 = Sales and Payment Issues (purchases, charges, billing, payment failures, refund requests)
2 = Student and Course Inquiries (questions about enrollment, curriculum, program access, learning)
3 = Customer Support and Complaints (technical problems, dissatisfaction, negative experience)
4 = Brand Partnerships and Collaborations (sponsorships, collaborations, partnership proposals)
5 = Press and Media (interview requests, features, media coverage, journalism)
6 = General Fan and Community Messages (praise, general interest, non-urgent community messages)
0 = Not Priority (spam, newsletters, automated notifications)

Subject: {thread['subject']}
From: {thread['from']}
Body excerpt: {thread['snippet']}

Reply with only the number."""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=10,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = response.content[0].text.strip()
    num = int(raw) if raw.isdigit() else 0
    return num, PRIORITY_CATEGORIES.get(num, "Not Priority")


# ---------------------------------------------------------------------------
# Research helpers
# ---------------------------------------------------------------------------


def research_sales_issue(thread, gmail, client):
    """Pull order history context and summarize for the draft."""
    search = (
        gmail.users()
        .threads()
        .list(userId="me", q=f"from:{thread['from']} OR to:{thread['from']}", maxResults=10)
        .execute()
    )
    prior_count = len(search.get("threads", []))

    prompt = f"""Summarize this payment/sales email in 2 sentences for quick context:
Subject: {thread['subject']}
Body: {thread['body']}

Also note: this sender has {prior_count} prior thread(s) in the inbox."""

    resp = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=200,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text.strip()


def research_partnership(thread, client):
    """Extract company info from the email body for a personalized response."""
    prompt = f"""Extract and summarize the following from this partnership inquiry email:
1. Company or sender name
2. What they sell or offer
3. Their target audience
4. Any mission or values mentioned
5. Potential alignment with HiBeyoute's mission (serving incarcerated women through beauty, self-definition, empowerment)
6. Any red flags

Email subject: {thread['subject']}
Email body: {thread['body']}

Keep the summary under 100 words. If something is unclear, say so."""

    resp = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text.strip()


# ---------------------------------------------------------------------------
# Draft generation
# ---------------------------------------------------------------------------


def generate_draft(thread, category_name, research_notes, client):
    """Generate a reply draft in Diamond's voice."""
    is_refund = any(
        word in (thread["subject"] + thread["body"]).lower()
        for word in ["refund", "money back", "cancel", "charge back", "chargeback"]
    )

    context_parts = [f"Category: {category_name}"]
    if research_notes:
        context_parts.append(f"Research notes: {research_notes}")
    if is_refund:
        context_parts.append(f"Refund policy: {REFUND_POLICY}")
    context_parts.append(f"Sender name: {thread['sender_name']}")
    context_parts.append(f"Email subject: {thread['subject']}")
    context_parts.append(f"Email body:\n{thread['body']}")

    prompt = "\n\n".join(context_parts)

    resp = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=400,
        system=VOICE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text.strip()


# ---------------------------------------------------------------------------
# Google Calendar + Drive — meeting follow-ups
# ---------------------------------------------------------------------------


def get_recently_ended_meetings(calendar, hours=SCAN_WINDOW_HOURS):
    """Return calendar events that ended within the last `hours` hours."""
    now = datetime.datetime.utcnow()
    window_start = now - datetime.timedelta(hours=hours)

    events_result = (
        calendar.events()
        .list(
            calendarId="primary",
            timeMin=window_start.isoformat() + "Z",
            timeMax=now.isoformat() + "Z",
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )

    ended = []
    for event in events_result.get("items", []):
        end_str = event.get("end", {}).get("dateTime", "")
        if not end_str:
            continue
        end_dt = datetime.datetime.fromisoformat(end_str.replace("Z", "+00:00"))
        if end_dt.replace(tzinfo=None) <= now:
            ended.append(event)
    return ended


def find_meeting_notes(drive, meeting_title):
    """Search Drive for a transcript or notes file matching the meeting title."""
    keywords = " ".join(meeting_title.split()[:4])
    query = f"fullText contains '{keywords}' and mimeType != 'application/vnd.google-apps.folder'"

    results = drive.files().list(
        q=query,
        pageSize=5,
        orderBy="modifiedTime desc",
        fields="files(id, name, mimeType, modifiedTime)",
    ).execute()

    files = results.get("files", [])
    if not files:
        return None

    file_id = files[0]["id"]
    export = drive.files().export(fileId=file_id, mimeType="text/plain").execute()
    if isinstance(export, bytes):
        return export.decode("utf-8", errors="replace")[:3000]
    return str(export)[:3000]


def generate_meeting_followup(event, notes, client):
    """Draft a warm follow-up email for a completed meeting."""
    attendees = [
        a.get("email", "") for a in event.get("attendees", []) if a.get("email") != GMAIL_ADDRESS
    ]
    attendee_str = ", ".join(attendees) if attendees else "the attendee"

    notes_section = f"Meeting notes/transcript:\n{notes}" if notes else "No transcript found in Drive."

    prompt = f"""Draft a short warm follow-up email for a meeting that just ended.

Meeting title: {event.get('summary', 'Our meeting')}
Attendees: {attendee_str}
{notes_section}

Follow all of Diamond's voice and formatting rules. Thank the attendee(s), recap the key point or decision in 1 to 2 lines, and confirm the agreed next step. If no notes are available, keep it warm and brief."""

    resp = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=400,
        system=VOICE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text.strip(), attendees


# ---------------------------------------------------------------------------
# Notification
# ---------------------------------------------------------------------------


def build_notification(results):
    """Build a plain-text summary notification for Diamond."""
    if not results:
        return "HiBeyoute scan complete. No priority emails or follow-ups found in the last 4 hours."

    lines = ["HiBeyoute 4-Hour Scan Complete\n"]
    flagged = [r for r in results if "[FLAG FOR DIAMOND REVIEW]" in r.get("draft", "")]
    if flagged:
        lines.append(f"ACTION NEEDED: {len(flagged)} draft(s) flagged for your review.\n")

    for r in results:
        flag = " [FLAGGED]" if "[FLAG FOR DIAMOND REVIEW]" in r.get("draft", "") else ""
        lines.append(
            f"From: {r['from']}\n"
            f"Subject: {r['subject']}{flag}\n"
            f"Category: {r['category']}\n"
            f"Summary: {r['summary']}\n"
            f"Research: {r.get('research', 'Standard response')}\n"
            f"Draft saved to Gmail Drafts.\n"
        )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main scan
# ---------------------------------------------------------------------------


def run_scan():
    print("HiBeyoute Email Responder — starting 4-hour scan...")
    gmail, calendar, drive = authenticate_google()
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    results = []

    # Step 1: Scan inbox
    threads = get_recent_threads(gmail)
    print(f"Found {len(threads)} thread(s) in the last {SCAN_WINDOW_HOURS} hours.")

    # Sort by priority — process priority 1 first
    prioritized = []
    for t in threads:
        details = get_thread_details(gmail, t["id"])
        if not details:
            continue
        priority_num, category = classify_email(details, client)
        if priority_num == 0:
            continue
        prioritized.append((priority_num, details, category))

    prioritized.sort(key=lambda x: x[0])

    for priority_num, thread, category in prioritized:
        print(f"Processing [{category}]: {thread['subject']}")

        research = ""
        if priority_num == 1:
            research = research_sales_issue(thread, gmail, client)
        elif priority_num == 4:
            research = research_partnership(thread, client)

        draft = generate_draft(thread, category, research, client)

        sender_email = re.search(r"<(.+?)>", thread["from"])
        to_addr = sender_email.group(1) if sender_email else thread["from"]
        subject = "Re: " + thread["subject"] if not thread["subject"].startswith("Re:") else thread["subject"]

        draft_id = save_gmail_draft(gmail, to_addr, subject, draft, reply_to_message_id=thread["message_id"])
        print(f"  Draft saved (id={draft_id})")

        summary_resp = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=80,
            messages=[
                {
                    "role": "user",
                    "content": f"Summarize this email in one sentence: {thread['snippet']}",
                }
            ],
        )
        summary = summary_resp.content[0].text.strip()

        results.append(
            {
                "from": thread["sender_name"],
                "subject": thread["subject"],
                "category": category,
                "summary": summary,
                "research": research,
                "draft": draft,
                "draft_id": draft_id,
            }
        )

    # Step 2: Meeting follow-ups
    meetings = get_recently_ended_meetings(calendar)
    print(f"Found {len(meetings)} recently ended meeting(s).")

    for event in meetings:
        title = event.get("summary", "Meeting")
        print(f"Processing meeting follow-up: {title}")

        notes = find_meeting_notes(drive, title)
        draft, attendees = generate_meeting_followup(event, notes, client)

        for attendee in attendees:
            draft_id = save_gmail_draft(
                gmail,
                attendee,
                f"Great connecting with you about {title}",
                draft,
            )
            print(f"  Follow-up draft saved for {attendee} (id={draft_id})")

        results.append(
            {
                "from": ", ".join(attendees) if attendees else "meeting attendees",
                "subject": f"Follow-up: {title}",
                "category": "Meeting Follow-Up",
                "summary": f"Follow-up for '{title}' meeting",
                "research": "Meeting notes from Google Drive" if notes else "No Drive notes found",
                "draft": draft,
                "draft_id": draft_id if attendees else "N/A",
            }
        )

    notification = build_notification(results)
    print("\n" + "=" * 60)
    print(notification)
    print("=" * 60)
    print("\nScan complete. All drafts saved. Nothing sent.")


if __name__ == "__main__":
    run_scan()
