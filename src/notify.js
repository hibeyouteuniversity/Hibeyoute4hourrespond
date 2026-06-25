'use strict';
const { sendNotificationEmail } = require('./gmail');

const CATEGORY_LABELS = {
  SALES_PAYMENT: 'Sales and Payment',
  STUDENT_COURSE: 'Student and Course Inquiry',
  CUSTOMER_SUPPORT: 'Customer Support and Complaint',
  BRAND_PARTNERSHIP: 'Brand Partnership',
  PRESS_MEDIA: 'Press and Media',
  FAN_COMMUNITY: 'Fan and Community',
};

async function notifyDiamond(authClient, options) {
  const {
    type = 'EMAIL',
    flagged,
    flagReason,
    senderName,
    subject,
    summary,
    category,
    researchNote,
    draftId,
    meetingName,
    attendees,
  } = options;

  let notificationSubject;
  let lines = [];

  if (type === 'MEETING_FOLLOWUP') {
    notificationSubject = `[HiBeyoute Assistant] Meeting follow-up draft ready: ${meetingName}`;
    if (flagged) {
      lines.push(`FLAG FOR REVIEW: ${flagReason}`);
      lines.push('');
    }
    lines.push(`Meeting: ${meetingName}`);
    lines.push(
      `Attendees: ${(attendees || []).map(a => `${a.name} <${a.email}>`).join(', ')}`
    );
    lines.push('');
    lines.push('A follow-up email draft has been saved to your Gmail drafts folder.');
    lines.push('Please review and send when ready.');
  } else {
    const categoryLabel = CATEGORY_LABELS[category] || category;
    const priorityNote =
      category === 'FAN_COMMUNITY'
        ? ' (BATCH: suggest sending 2 to 3 times per week)'
        : '';

    notificationSubject = `[HiBeyoute Assistant] Draft ready: ${categoryLabel}${priorityNote} from ${senderName}`;

    if (flagged) {
      lines.push(`FLAG FOR DIAMOND REVIEW: ${flagReason}`);
      lines.push('Please review this draft carefully before sending.');
      lines.push('');
    }

    lines.push(`Sender: ${senderName}`);
    lines.push(`Subject: ${subject}`);
    lines.push(`Category: ${categoryLabel}${priorityNote}`);
    lines.push('');
    lines.push(`Summary: ${summary}`);
    if (researchNote) {
      lines.push('');
      lines.push(`Research pulled: ${researchNote}`);
    }
    lines.push('');
    lines.push('A draft response has been saved to your Gmail drafts folder.');
    lines.push('Please review and send when ready. Nothing has been sent.');
  }

  const body = lines.join('\n');

  try {
    await sendNotificationEmail(
      authClient,
      process.env.DIAMOND_EMAIL,
      notificationSubject,
      body
    );
    console.log(`  Notification sent for: ${notificationSubject}`);
  } catch (err) {
    console.error('  Failed to send notification:', err.message);
  }
}

module.exports = { notifyDiamond };
