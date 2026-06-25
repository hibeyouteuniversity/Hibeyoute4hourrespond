#!/usr/bin/env bash
set -e

echo ""
echo "HiBeyoute Email Responder - Setup"
echo "=================================="

# Install dependencies
echo ""
echo "Installing dependencies..."
npm install

# Check for .env
if [ ! -f .env ]; then
  cp .env.example .env
  echo ""
  echo "Created .env from .env.example"
  echo "Please fill in your credentials in .env before continuing."
  echo ""
  echo "Required values:"
  echo "  GOOGLE_CLIENT_ID       - From Google Cloud Console"
  echo "  GOOGLE_CLIENT_SECRET   - From Google Cloud Console"
  echo "  GOOGLE_REFRESH_TOKEN   - Run: npm run auth"
  echo "  DIAMOND_EMAIL          - Diamond's Gmail address"
  echo "  ANTHROPIC_API_KEY      - From console.anthropic.com"
  echo ""
  echo "After filling in .env, run: npm run auth"
  echo "Then run: bash setup.sh --cron to install the cron job"
  exit 0
fi

# Install cron if --cron flag passed
if [ "$1" = "--cron" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  LOG_FILE="$SCRIPT_DIR/hibeyoute-responder.log"
  CRON_CMD="0 */4 * * * cd $SCRIPT_DIR && /usr/bin/node src/index.js >> $LOG_FILE 2>&1"

  # Check if cron entry already exists
  if crontab -l 2>/dev/null | grep -q "hibeyoute"; then
    echo "Cron job already exists. Skipping."
  else
    (crontab -l 2>/dev/null; echo "$CRON_CMD") | crontab -
    echo "Cron job installed: runs every 4 hours"
    echo "Logs will be written to: $LOG_FILE"
  fi

  echo ""
  echo "Setup complete. The email responder will run automatically every 4 hours."
  echo "To test immediately, run: npm start"
fi
