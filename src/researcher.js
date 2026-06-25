'use strict';
const { searchPreviousEmails } = require('./gmail');
const Anthropic = require('@anthropic-ai/sdk');

const client = new Anthropic();

async function researchSalesPayment(authClient, email) {
  const previousEmails = await searchPreviousEmails(authClient, email.senderEmail);

  const hasPreviousContact = previousEmails.length > 0;
  const isRefundRequest = /refund|money back|charge|charged incorrectly|dispute|cancel/i.test(
    email.body + ' ' + email.subject
  );
  const isPaymentFailure = /payment fail|card declin|couldn.t process|unable to charge/i.test(
    email.body + ' ' + email.subject
  );
  const isTechnicalAccess = /can.t access|not loading|error|broken|login|password/i.test(
    email.body + ' ' + email.subject
  );

  let summary = '';
  if (isRefundRequest) summary += 'Customer is requesting a refund. ';
  if (isPaymentFailure) summary += 'Payment processing issue detected. ';
  if (isTechnicalAccess) summary += 'Technical access issue reported. ';
  if (hasPreviousContact)
    summary += `Previous contact found: ${previousEmails[0].subject} (${previousEmails[0].date}). `;

  return {
    type: 'SALES_PAYMENT',
    isRefundRequest,
    isPaymentFailure,
    isTechnicalAccess,
    hasPreviousContact,
    previousEmails,
    summary: summary.trim() || 'New sales or payment inquiry with no prior history.',
  };
}

async function researchPartnership(email) {
  const analysisMessage = await client.messages.create({
    model: 'claude-sonnet-4-6',
    max_tokens: 400,
    messages: [
      {
        role: 'user',
        content: `You are a brand research assistant for HiBeyoute School of Beautification and Presence, a program serving incarcerated women through beauty, self-definition, and empowerment.

Analyze this partnership or sponsorship inquiry. Based ONLY on what is in the email itself (names, company descriptions, website mentions, mission statements, product descriptions), provide a brief assessment:

1. What does this person or company do?
2. Who do they serve?
3. Any apparent alignment with HiBeyoute's mission of serving incarcerated women through beauty and empowerment?
4. Any red flags or misalignment?
5. Overall fit assessment (strong/moderate/weak/unclear)

If information is insufficient, say so clearly and flag for Diamond's review.

From: ${email.senderName} <${email.senderEmail}>
Subject: ${email.subject}
Body: ${email.body.substring(0, 1000)}

Respond in 3 to 5 sentences. Be specific about what you found.`,
      },
    ],
  });

  const analysis = analysisMessage.content[0].text.trim();
  const isUnclear = /insufficient|unclear|cannot determine|not enough/i.test(analysis);

  return {
    type: 'BRAND_PARTNERSHIP',
    analysis,
    requiresMoreResearch: isUnclear,
    summary: analysis,
  };
}

async function researchContext(authClient, email) {
  switch (email.category) {
    case 'SALES_PAYMENT':
      return researchSalesPayment(authClient, email);
    case 'BRAND_PARTNERSHIP':
      return researchPartnership(email);
    default:
      return { type: email.category, summary: '' };
  }
}

module.exports = { researchContext };
