'use strict';
require('dotenv').config();

const { createAuthClient } = require('./google-auth');
const { scanInbox, saveDraft } = require('./gmail');
const { getRecentMeetings } = require('./calendar');
const { findMeetingNotes } = require('./drive');
const { classifyEmail } = require('./classify');
const { researchContext } = require('./researcher');
const { draftEmailResponse, draftMeetingFollowup } = require('./drafter');
const { notifyDiamond } = require('./notify');

const FOUR_HOURS_MS = 4 * 60 * 60 * 1000;

const PRIORITY_ORDER = [
  'SALES_PAYMENT',
  'STUDENT_COURSE',
  'CUSTOMER_SUPPORT',
  'BRAND_PARTNERSHIP',
  'PRESS_MEDIA',
  'FAN_COMMUNITY',
];

async function processEmail(authClient, email) {
  console.log(
    `  Processing [${email.category}]: "${email.subject}" from ${email.senderName}`
  );

  const context = await researchContext(authClient, email);

  const { body, flagged, flagReason } = await draftEmailResponse(email, context);

  const draftId = await saveDraft(
    authClient,
    email.senderEmail,
    `Re: ${email.subject}`,
    body,
    email.threadId
  );

  await notifyDiamond(authClient, {
    type: 'EMAIL',
    flagged,
    flagReason,
    senderName: email.senderName,
    subject: email.subject,
    summary: email.snippet || email.body.substring(0, 120),
    category: email.category,
    researchNote: context.summary || null,
    draftId,
  });

  console.log(
    `  Draft saved${flagged ? ' [FLAGGED]' : ''}: ${email.senderName} (${email.category})`
  );
}

async function processMeetingFollowUps(authClient) {
  let meetings;
  try {
    meetings = await getRecentMeetings(authClient, FOUR_HOURS_MS);
  } catch (err) {
    console.log('  Calendar check skipped:', err.message);
    return;
  }

  console.log(`Found ${meetings.length} recent meetings to follow up on`);

  for (const meeting of meetings) {
    if (!meeting.attendees || meeting.attendees.length === 0) continue;

    let notes;
    try {
      notes = await findMeetingNotes(authClient, meeting);
    } catch (err) {
      console.log(`  Drive search skipped for "${meeting.title}":`, err.message);
      continue;
    }

    if (!notes) {
      console.log(`  No notes found for meeting: ${meeting.title}`);
      continue;
    }

    console.log(`  Drafting follow-up for: ${meeting.title}`);

    const { body, flagged, flagReason } = await draftMeetingFollowup(meeting, notes);

    const toAddresses = meeting.attendees.map(a => a.email).join(', ');

    const draftId = await saveDraft(
      authClient,
      toAddresses,
      `Follow-up: ${meeting.title}`,
      body
    );

    await notifyDiamond(authClient, {
      type: 'MEETING_FOLLOWUP',
      flagged,
      flagReason,
      meetingName: meeting.title,
      attendees: meeting.attendees,
      draftId,
    });

    console.log(
      `  Meeting follow-up draft saved${flagged ? ' [FLAGGED]' : ''}: ${meeting.title}`
    );
  }
}

async function main() {
  console.log(`\n[${new Date().toISOString()}] HiBeyoute email scan starting...`);

  const authClient = createAuthClient();

  let emails;
  try {
    emails = await scanInbox(authClient, FOUR_HOURS_MS);
  } catch (err) {
    console.error('Failed to scan inbox:', err.message);
    process.exit(1);
  }

  console.log(`Scanned inbox: ${emails.length} emails in the last 4 hours`);

  if (emails.length === 0) {
    console.log('No new emails to process.');
  } else {
    const classified = [];
    for (const email of emails) {
      const category = await classifyEmail(email);
      if (category !== 'IRRELEVANT') {
        classified.push({ ...email, category });
      }
    }

    const prioritized = classified.sort(
      (a, b) => PRIORITY_ORDER.indexOf(a.category) - PRIORITY_ORDER.indexOf(b.category)
    );

    console.log(
      `Processing ${prioritized.length} priority emails (${emails.length - classified.length} irrelevant skipped)`
    );

    for (const email of prioritized) {
      try {
        await processEmail(authClient, email);
      } catch (err) {
        console.error(
          `  Error processing email from ${email.senderName}:`,
          err.message
        );
      }
    }
  }

  await processMeetingFollowUps(authClient);

  console.log(`[${new Date().toISOString()}] Scan complete.\n`);
}

main().catch(err => {
  console.error('Fatal error:', err);
  process.exit(1);
});
