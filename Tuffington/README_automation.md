# Tuffington Automation Pipeline

Complete end-to-end automation for RIA firm outreach: scraping, mission generation, and email sending with full state tracking.

## Overview

This automation processes RIA firms from a CSV file and handles the entire outreach workflow:

1. **Website Scraping** - Fetches and cleans homepage content
2. **Mission Generation** - Uses GPT to create personalized mission statements  
3. **Email Sending** - Sends emails via Microsoft Graph API (or saves drafts)
4. **State Tracking** - Tracks status (READY/SENT/FAILED/SKIPPED) and is fully resumable

## Features

- ✅ **Resumable** - Skip already processed firms, never duplicate
- ✅ **State Tracking** - Full status tracking with timestamps and errors
- ✅ **Website Scraping** - Intelligent cleaning (removes nav, menus, footers)
- ✅ **GPT Integration** - Generates specific, non-generic mission statements
- ✅ **Email Sending** - Microsoft Graph API with fallback to file drafts
- ✅ **Progress Logging** - Real-time console output
- ✅ **Error Handling** - Graceful failures with detailed error messages

## Installation

Install required dependencies:

```bash
pip install pandas requests beautifulsoup4 openai msal
```

## CSV Format

### Input Columns (from RIA_Firms_Complete.csv):
- `Name` - Firm name (required)
- `Website` - Company website URL (required for processing)
- `Email` - Contact email (required for sending)

### Output Columns (automatically added):
- `firm_name` - Normalized firm name
- `website` - Website URL
- `email` - Contact email
- `mission_one_liner` - GPT-generated mission (≤15 words)
- `status` - Processing state: READY, SENT, FAILED, SKIPPED
- `last_sent` - Timestamp when email was sent
- `error_message` - Error details if failed

## Status Flow

```
READY → [process missions] → READY (with mission)
READY → [send email] → SENT ✓
READY → [send email] → FAILED ❌
READY → [no website] → SKIPPED ⏭️
READY → [no email] → SKIPPED ⏭️
```

Once a row is marked SENT, FAILED, or SKIPPED, it will be skipped on future runs.

## Usage

### Step 1: Generate Missions

Process firms to scrape websites and generate mission one-liners:

```bash
python tuffington_automation.py \
  --csv /Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv \
  --process-missions \
  --limit 10
```

This will:
- Load the CSV
- For each firm with status=READY:
  - If no website → mark SKIPPED
  - If website exists → scrape it
  - Send website text to GPT
  - Save mission_one_liner
- Update the CSV with results

### Step 2: Send Emails

Send emails to firms that are ready (have missions):

```bash
python tuffington_automation.py \
  --csv /Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv \
  --send-emails \
  --limit 10
```

This will:
- Find all rows with status=READY and mission_one_liner filled
- Generate personalized emails
- Send via Microsoft Graph API (or save drafts)
- Mark as SENT on success or FAILED on error

### Step 3: Complete Pipeline

Run both steps in one command:

```bash
python tuffington_automation.py \
  --csv /Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv \
  --all \
  --limit 20
```

### Dry Run Mode

Test without actually sending emails:

```bash
python tuffington_automation.py \
  --csv ria_firms_complete.csv \
  --send-emails \
  --dry-run \
  --limit 5
```

### Resume Processing

The script is automatically resumable. Just run it again:

```bash
# First run - processes 50 firms
python tuffington_automation.py --csv firms.csv --all --limit 50

# Later - continues from where it left off
python tuffington_automation.py --csv firms.csv --all --limit 100
```

Already SENT/FAILED/SKIPPED firms are automatically skipped.

### Custom Output File

Save to a different CSV:

```bash
python tuffington_automation.py \
  --csv input.csv \
  --output output_with_results.csv \
  --process-missions
```

## Configuration

### Microsoft Graph API (for email sending)

To send emails via Outlook, add these to `tuffington_config.json`:

```json
{
  "openai_api_key": "sk-proj-YOUR_KEY_HERE",
  "use_graph_api": true,
  "client_id": "your-azure-app-client-id",
  "tenant_id": "your-azure-tenant-id",
  "client_secret": "your-azure-client-secret",
  "sender_email": "your-email@illinois.edu"
}
```

### Without Graph API

If Graph API is not configured, emails are saved as draft files in `email_drafts/` folder.

## Example Workflow

```bash
# 1. Start small - test with 5 firms
python tuffington_automation.py \
  --csv ria_firms_complete.csv \
  --process-missions \
  --limit 5

# 2. Review the output CSV - check mission_one_liner column
# 3. If looks good, do a dry run
python tuffington_automation.py \
  --csv ria_firms_complete.csv \
  --send-emails \
  --dry-run \
  --limit 5

# 4. Send for real
python tuffington_automation.py \
  --csv ria_firms_complete.csv \
  --send-emails \
  --limit 5

# 5. Scale up gradually
python tuffington_automation.py \
  --csv ria_firms_complete.csv \
  --all \
  --limit 50
```

## Output Example

Console output:

```
2025-09-30 16:00:00 - INFO - Loaded 500 firms from ria_firms_complete.csv
2025-09-30 16:00:00 - INFO - 🔄 Starting mission generation...
2025-09-30 16:00:00 - INFO - Processing missions for 10 firms
2025-09-30 16:00:01 - INFO - [1/10] Processing Morgan Stanley...
2025-09-30 16:00:02 - INFO -   ✓ Mission generated: helping institutions invest globally
2025-09-30 16:00:03 - INFO - [2/10] Processing Goldman Sachs...
2025-09-30 16:00:04 - INFO -   ✓ Mission generated: providing investment banking for corporations
...
2025-09-30 16:00:30 - INFO - 📧 Starting email sending...
2025-09-30 16:00:30 - INFO - [1/10] Morgan Stanley...
2025-09-30 16:00:32 - INFO -   ✓ SENT to contact@morganstanley.com
```

## CSV States

### Before Processing
```csv
Name,Website,Email
Morgan Stanley,https://morganstanley.com,contact@ms.com
Goldman Sachs,,info@gs.com
Fidelity,https://fidelity.com,
```

### After --process-missions
```csv
firm_name,website,email,mission_one_liner,status,last_sent,error_message
Morgan Stanley,https://morganstanley.com,contact@ms.com,helping institutions invest globally,READY,,
Goldman Sachs,,,No website provided,SKIPPED,,No website provided
Fidelity,https://fidelity.com,,,SKIPPED,,Invalid or missing email
```

### After --send-emails
```csv
firm_name,website,email,mission_one_liner,status,last_sent,error_message
Morgan Stanley,https://morganstanley.com,contact@ms.com,helping institutions invest globally,SENT,2025-09-30T16:00:32,
Goldman Sachs,,,No website provided,SKIPPED,,No website provided
Fidelity,https://fidelity.com,,,SKIPPED,,Invalid or missing email
```

## Troubleshooting

### "OpenAI API key not configured"
- Make sure `openai_api_key` is set in `tuffington_config.json`

### "Could not scrape website"
- Website may be blocking scrapers
- Check if URL is valid
- Firm will be marked SKIPPED

### "Failed to send email"
- Check Graph API configuration
- Emails will be saved to `email_drafts/` folder as fallback

### Resume after error
- Just run the script again
- It will skip already processed rows

## Files Created

- `tuffington_automation.log` - Detailed processing log
- `email_drafts/*.txt` - Draft emails (if Graph API not configured)
- Updated CSV with all tracking columns

## Rate Limiting

The script includes automatic delays:
- 1 second delay every 5 missions generated
- 2-5 second random delay between emails

## Tips

1. **Start small** - Test with `--limit 5` first
2. **Use dry-run** - Verify emails before sending
3. **Monitor logs** - Check `tuffington_automation.log`
4. **Backup CSV** - Keep a copy before processing
5. **Review missions** - Check mission quality before sending
6. **Gradual scale** - Process in batches of 50-100

## Summary Statistics

At the end of each run, you'll see:

```
======================================================================
TUFFINGTON AUTOMATION SUMMARY
======================================================================

📊 Total Firms: 500
✓  SENT: 342
⏳ READY: 23
❌ FAILED: 12
⏭️  SKIPPED: 123

🔍 Sample Failures:
   • ABC Firm: Invalid email
   • XYZ Corp: Network timeout
======================================================================
``` 