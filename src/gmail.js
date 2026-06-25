'use strict';
const { google } = require('googleapis');

function getGmail(authClient) {
  return google.gmail({ version: 'v1', auth: authClient });
}

function extractSenderName(from) {
  const match = from.match(/^"?([^"<]+)"?\s*</);
  return match ? match[1].trim() : from.split('@')[0];
}

function extractFirstName(fullName) {
  return fullName.split(/\s+/)[0];
}

function decodeBody(payload) {
  const parts = payload.parts || [payload];
  for (const part of parts) {
    if (part.mimeType === 'text/plain' && part.body && part.body.data) {
      return Buffer.from(part.body.data, 'base64').toString('utf-8');
    }
  }
  for (const part of parts) {
    if (part.parts) {
      const nested = decodeBody(part);
      if (nested) return nested;
    }
  }
  return '';
}

function getHeader(headers, name) {
  const h = headers.find(h => h.name.toLowerCase() === name.toLowerCase());
  return h ? h.value : '';
}

async function scanInbox(authClient, sinceMs) {
  const gmail = getGmail(authClient);
  const after = Math.floor((Date.now() - sinceMs) / 1000);
  const query = `in:inbox after:${after} -from:me`;

  const listRes = await gmail.users.messages.list({
    userId: 'me',
    q: query,
    maxResults: 50,
  });

  const messages = listRes.data.messages || [];
  const emails = [];

  for (const msg of messages) {
    const full = await gmail.users.messages.get({
      userId: 'me',
      id: msg.id,
      format: 'full',
    });
    const headers = full.data.payload.headers;
    const fromRaw = getHeader(headers, 'From');
    const senderName = extractSenderName(fromRaw);
    const senderFirstName = extractFirstName(senderName);
    const senderEmail = fromRaw.match(/<([^>]+)>/)
      ? fromRaw.match(/<([^>]+)>/)[1]
      : fromRaw;

    emails.push({
      id: full.data.id,
      threadId: full.data.threadId,
      senderName,
      senderFirstName,
      senderEmail,
      subject: getHeader(headers, 'Subject'),
      body: decodeBody(full.data.payload),
      snippet: full.data.snippet,
      receivedAt: new Date(parseInt(full.data.internalDate)),
    });
  }

  return emails;
}

async function searchPreviousEmails(authClient, senderEmail) {
  const gmail = getGmail(authClient);
  const res = await gmail.users.messages.list({
    userId: 'me',
    q: `from:${senderEmail} OR to:${senderEmail}`,
    maxResults: 5,
  });

  const messages = res.data.messages || [];
  const threads = [];

  for (const msg of messages) {
    const full = await gmail.users.messages.get({
      userId: 'me',
      id: msg.id,
      format: 'full',
    });
    const headers = full.data.payload.headers;
    threads.push({
      subject: getHeader(headers, 'Subject'),
      snippet: full.data.snippet,
      date: new Date(parseInt(full.data.internalDate)).toLocaleDateString(),
    });
  }

  return threads;
}

async function saveDraft(authClient, to, subject, body, threadId) {
  const gmail = getGmail(authClient);
  const raw = [
    `To: ${to}`,
    `Subject: ${subject}`,
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=utf-8',
    '',
    body,
  ].join('\r\n');

  const encoded = Buffer.from(raw).toString('base64url');

  const draftBody = { message: { raw: encoded } };
  if (threadId) draftBody.message.threadId = threadId;

  const res = await gmail.users.drafts.create({
    userId: 'me',
    requestBody: draftBody,
  });

  return res.data.id;
}

async function sendNotificationEmail(authClient, toEmail, subject, body) {
  const gmail = getGmail(authClient);
  const raw = [
    `To: ${toEmail}`,
    `Subject: ${subject}`,
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=utf-8',
    '',
    body,
  ].join('\r\n');

  const encoded = Buffer.from(raw).toString('base64url');

  await gmail.users.messages.send({
    userId: 'me',
    requestBody: { raw: encoded },
  });
}

module.exports = {
  scanInbox,
  saveDraft,
  searchPreviousEmails,
  sendNotificationEmail,
};
