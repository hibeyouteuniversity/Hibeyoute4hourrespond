'use strict';

/**
 * One-time setup script to obtain a Google OAuth2 refresh token.
 * Run: node src/auth-setup.js
 *
 * Prerequisites:
 *   1. Go to https://console.cloud.google.com
 *   2. Create a project and enable: Gmail API, Google Calendar API, Google Drive API, Google Docs API
 *   3. Create OAuth2 credentials (Desktop App type)
 *   4. Download credentials and note client_id and client_secret
 *   5. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to your .env file
 *   6. Run this script, open the URL shown, authorize access, paste the code back
 *   7. Copy the refresh_token printed to your .env file as GOOGLE_REFRESH_TOKEN
 */

require('dotenv').config();
const { google } = require('googleapis');
const readline = require('readline');
const { SCOPES } = require('./google-auth');

const oauth2Client = new google.auth.OAuth2(
  process.env.GOOGLE_CLIENT_ID,
  process.env.GOOGLE_CLIENT_SECRET,
  'urn:ietf:wg:oauth:2.0:oob'
);

const authUrl = oauth2Client.generateAuthUrl({
  access_type: 'offline',
  scope: SCOPES,
  prompt: 'consent',
});

console.log('\nHiBeyoute Email Responder - Google Auth Setup\n');
console.log('Step 1: Open this URL in your browser:\n');
console.log(authUrl);
console.log('\nStep 2: Authorize access, then paste the authorization code below.\n');

const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
rl.question('Authorization code: ', async code => {
  rl.close();
  try {
    const { tokens } = await oauth2Client.getToken(code.trim());
    console.log('\nSuccess! Add these to your .env file:\n');
    console.log(`GOOGLE_REFRESH_TOKEN=${tokens.refresh_token}`);
    console.log('\nSetup complete. Run npm start to begin scanning emails.\n');
  } catch (err) {
    console.error('Failed to get token:', err.message);
    process.exit(1);
  }
});
