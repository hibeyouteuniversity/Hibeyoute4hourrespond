'use strict';
const { google } = require('googleapis');

function getDrive(authClient) {
  return google.drive({ version: 'v3', auth: authClient });
}

async function findMeetingNotes(authClient, meeting) {
  const drive = getDrive(authClient);
  const meetingDate = new Date(meeting.startTime).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });

  const searchTerms = [
    `name contains "${meeting.title}"`,
    `fullText contains "${meeting.title}"`,
    `name contains "Meeting Notes"`,
    `name contains "transcript"`,
  ];

  for (const q of searchTerms) {
    try {
      const res = await drive.files.list({
        q: `(${q}) and modifiedTime > '${new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString()}'`,
        fields: 'files(id, name, mimeType)',
        pageSize: 5,
        orderBy: 'modifiedTime desc',
      });

      const files = res.data.files || [];
      if (files.length === 0) continue;

      const file = files[0];
      let content = '';

      if (file.mimeType === 'application/vnd.google-apps.document') {
        const docs = google.docs({ version: 'v1', auth: authClient });
        const doc = await docs.documents.get({ documentId: file.id });
        content = doc.data.body.content
          .map(el => {
            if (!el.paragraph) return '';
            return el.paragraph.elements
              .map(e => (e.textRun ? e.textRun.content : ''))
              .join('');
          })
          .join('')
          .trim();
      } else if (file.mimeType === 'text/plain') {
        const mediaRes = await drive.files.get(
          { fileId: file.id, alt: 'media' },
          { responseType: 'text' }
        );
        content = mediaRes.data;
      }

      if (content.length > 50) {
        return { fileName: file.name, content };
      }
    } catch (err) {
      // Continue searching with next term
    }
  }

  return null;
}

module.exports = { findMeetingNotes };
