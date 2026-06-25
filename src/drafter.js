'use strict';
const Anthropic = require('@anthropic-ai/sdk');

const client = new Anthropic();

const DIAMOND_VOICE = `
Diamond's voice is: intellectual, beauty-listic, and homegirl. Think the brilliant woman who has done the work, knows the culture, and speaks with warmth and clarity.
Never super firm, salesy, or preachy. Always warm, grounded, and genuine.
Never cold or dismissive.
`.trim();

const FORMAT_RULES = `
STRICT FORMATTING RULES (violations are not acceptable):
1. Never use dashes of any kind (no hyphens, em dashes, en dashes, or any type of dash)
2. Always start the response with the sender's first name
3. Keep it short: 2 to 4 sentences maximum
4. End with a warm, contextually appropriate closing
5. If there is genuine uncertainty about how to respond, place [FLAG FOR DIAMOND REVIEW: <specific reason>] on the very first line, before anything else
6. Never use the words "firm", "policy", or "non-negotiable" under any circumstances
`.trim();

const CATEGORY_INSTRUCTIONS = {
  SALES_PAYMENT: `
This is a sales or payment concern. Acknowledge the concern immediately. Show that the situation has been reviewed. Offer a clear and calm next step.
If this is a refund request: lead with empathy, acknowledge their frustration warmly, explain that because digital access is delivered immediately the transaction cannot be reversed, and offer to resolve any technical issue immediately. The answer may be no, but they should feel heard and respected.
  `.trim(),

  STUDENT_COURSE: `
This is a student or course inquiry. Acknowledge where they are in their journey. Speak to the mission of the program. Guide them toward the next step with warmth. Make them feel seen and excited about what is possible.
  `.trim(),

  CUSTOMER_SUPPORT: `
This is a complaint or support issue. Lead with empathy, never defensiveness. Acknowledge their experience. Take responsibility where appropriate. Offer a resolution or clear next step. The goal is for them to feel heard and cared for.
  `.trim(),

  BRAND_PARTNERSHIP: `
This is a brand partnership or collaboration inquiry. Reference something specific from the research about who they are. Connect their work to HiBeyoute's mission of serving incarcerated women through beauty, self-definition, and empowerment. Invite the next step conversation. Never respond generically.
If this is a meeting request or collaboration invitation: after the main response, add exactly this line on its own: "Feel free to send over a few dates and times that work for you and we will get it on the calendar."
  `.trim(),

  PRESS_MEDIA: `
This is a press or media inquiry. Acknowledge the opportunity. Express genuine interest. Move quickly toward confirming next steps. If this is a meeting or interview request: after the main response, add exactly this line on its own: "Feel free to send over a few dates and times that work for you and we will get it on the calendar."
  `.trim(),

  FAN_COMMUNITY: `
This is a fan or community message. Respond with warmth and genuine appreciation. Keep it short and heartfelt. Make them feel seen and celebrated as part of the HiBeyoute community.
  `.trim(),
};

async function draftEmailResponse(email, context) {
  const categoryInstructions =
    CATEGORY_INSTRUCTIONS[email.category] || CATEGORY_INSTRUCTIONS.CUSTOMER_SUPPORT;

  const contextSection = context && context.summary
    ? `RESEARCH CONTEXT:\n${context.summary}`
    : '';

  const refundPolicySection =
    email.category === 'SALES_PAYMENT' && context && context.isRefundRequest
      ? `
REFUND POLICY CONTEXT:
HiBeyoute does not offer refunds on digital products or course access. All sales are final because access is granted immediately upon purchase and cannot be retrieved once delivered. This policy is communicated at checkout. However, if there is a technical issue accessing the purchase, offer to resolve it immediately.
      `.trim()
      : '';

  const message = await client.messages.create({
    model: 'claude-sonnet-4-6',
    max_tokens: 300,
    messages: [
      {
        role: 'user',
        content: `You are drafting an email response for Diamond, CEO and Founder of HiBeyoute School of Beautification and Presence.

${DIAMOND_VOICE}

${FORMAT_RULES}

CATEGORY: ${email.category}
SENDER FIRST NAME: ${email.senderFirstName}
SENDER EMAIL: ${email.senderEmail}
SUBJECT: ${email.subject}
EMAIL BODY:
${email.body.substring(0, 1000)}

${contextSection}

${refundPolicySection}

INSTRUCTIONS FOR THIS CATEGORY:
${categoryInstructions}

Draft the email response now. Output ONLY the email body. No subject line. No "From:" or "To:" headers. Just the body text starting with the sender's first name.`,
      },
    ],
  });

  const body = message.content[0].text.trim();
  const flagged = body.startsWith('[FLAG FOR DIAMOND REVIEW');
  const flagMatch = body.match(/^\[FLAG FOR DIAMOND REVIEW:\s*([^\]]+)\]/i);
  const flagReason = flagMatch ? flagMatch[1].trim() : null;

  return { body, flagged, flagReason };
}

async function draftMeetingFollowup(meeting, notes) {
  const attendeeNames = meeting.attendees
    .map(a => a.firstName)
    .filter(Boolean)
    .join(' and ');

  const message = await client.messages.create({
    model: 'claude-sonnet-4-6',
    max_tokens: 300,
    messages: [
      {
        role: 'user',
        content: `You are drafting a meeting follow-up email for Diamond, CEO and Founder of HiBeyoute School of Beautification and Presence.

${DIAMOND_VOICE}

${FORMAT_RULES}

MEETING TITLE: ${meeting.title}
ATTENDEES: ${meeting.attendees.map(a => `${a.name} <${a.email}>`).join(', ')}
MEETING NOTES / TRANSCRIPT EXCERPT:
${notes.content.substring(0, 1500)}

Draft a short, warm follow-up email. Start with the attendee's first name (${attendeeNames}). Thank them for the conversation. Recap the key point or decision in one to two lines. Confirm the agreed next step. Keep it under 4 sentences.

Output ONLY the email body. No subject line. No headers. Just the body starting with the first name.`,
      },
    ],
  });

  const body = message.content[0].text.trim();
  const flagged = body.startsWith('[FLAG FOR DIAMOND REVIEW');
  const flagMatch = body.match(/^\[FLAG FOR DIAMOND REVIEW:\s*([^\]]+)\]/i);
  const flagReason = flagMatch ? flagMatch[1].trim() : null;

  return { body, flagged, flagReason };
}

module.exports = { draftEmailResponse, draftMeetingFollowup };
