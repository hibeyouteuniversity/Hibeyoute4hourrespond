'use strict';
const { google } = require('googleapis');

function getCalendar(authClient) {
  return google.calendar({ version: 'v3', auth: authClient });
}

async function getRecentMeetings(authClient, sinceMs) {
  const calendar = getCalendar(authClient);
  const timeMin = new Date(Date.now() - sinceMs).toISOString();
  const timeMax = new Date().toISOString();

  const res = await calendar.events.list({
    calendarId: 'primary',
    timeMin,
    timeMax,
    singleEvents: true,
    orderBy: 'startTime',
  });

  const events = res.data.items || [];

  return events
    .filter(e => {
      const endTime = e.end && (e.end.dateTime || e.end.date);
      if (!endTime) return false;
      return new Date(endTime) <= new Date();
    })
    .map(e => ({
      id: e.id,
      title: e.summary || 'Untitled Meeting',
      startTime: e.start.dateTime || e.start.date,
      endTime: e.end.dateTime || e.end.date,
      attendees: (e.attendees || []).map(a => ({
        name: a.displayName || a.email.split('@')[0],
        firstName: (a.displayName || a.email.split('@')[0]).split(' ')[0],
        email: a.email,
      })),
      description: e.description || '',
    }));
}

module.exports = { getRecentMeetings };
