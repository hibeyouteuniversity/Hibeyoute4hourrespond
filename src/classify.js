'use strict';
const Anthropic = require('@anthropic-ai/sdk');

const client = new Anthropic();

const CATEGORIES = [
  'SALES_PAYMENT',
  'STUDENT_COURSE',
  'CUSTOMER_SUPPORT',
  'BRAND_PARTNERSHIP',
  'PRESS_MEDIA',
  'FAN_COMMUNITY',
  'IRRELEVANT',
];

const CATEGORY_DESCRIPTIONS = {
  SALES_PAYMENT: 'Charges, payments, refunds, billing, orders, payment failures, transaction issues',
  STUDENT_COURSE: 'Course questions, program interest, enrollment, curriculum, student access, how it works',
  CUSTOMER_SUPPORT: 'Complaints, technical issues, problems, frustrated customers, things not working',
  BRAND_PARTNERSHIP: 'Partnership proposals, collaboration requests, sponsorship inquiries, affiliate, ambassador',
  PRESS_MEDIA: 'Media inquiries, interview requests, article features, podcast invitations, journalists, reporters',
  FAN_COMMUNITY: 'Fan messages, appreciation emails, general community love, followers reaching out personally',
  IRRELEVANT: 'Spam, newsletters, automated notifications, unrelated vendor solicitations',
};

async function classifyEmail(email) {
  const categoryList = CATEGORIES.map(
    c => `- ${c}: ${CATEGORY_DESCRIPTIONS[c]}`
  ).join('\n');

  const message = await client.messages.create({
    model: 'claude-sonnet-4-6',
    max_tokens: 20,
    messages: [
      {
        role: 'user',
        content: `You are classifying emails for Diamond, CEO and Founder of HiBeyoute School of Beautification and Presence, a transformative program for incarcerated women.

Classify this email into exactly one category:
${categoryList}

Email subject: ${email.subject}
From: ${email.senderName} <${email.senderEmail}>
Body (first 800 chars): ${email.body.substring(0, 800)}

Respond with ONLY the category name, nothing else.`,
      },
    ],
  });

  const result = message.content[0].text.trim().toUpperCase();
  return CATEGORIES.includes(result) ? result : 'IRRELEVANT';
}

module.exports = { classifyEmail, CATEGORIES };
