# Tuffington - Quick Start Guide

## 🎯 What You Have

You now have **TWO powerful tools** for RIA firm outreach:

### 1. Email Drafter (`tuffington_email_drafter.py`)
Simple tool to generate personalized emails from a CSV.

### 2. Complete Automation (`tuffington_automation.py`)
Full pipeline: scraping → mission generation → email sending → state tracking.

## 🚀 Quick Start - Complete Automation

### Step 1: Test with 5 Firms

```bash
cd /Users/avinashsri/Desktop/TUFFRR/Tuffington

# Generate missions for 5 firms
python tuffington_automation.py \
  --csv /Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv \
  --process-missions \
  --limit 5
```

This will:
- ✅ Scrape websites
- ✅ Generate mission one-liners with GPT
- ✅ Update the CSV with results
- ✅ Mark firms as READY, SKIPPED, etc.

### Step 2: Review Results

Check the CSV - you should see:
- `mission_one_liner` column filled
- `status` column showing READY or SKIPPED

### Step 3: Send Test Emails (Dry Run)

```bash
python tuffington_automation.py \
  --csv ria_firms_complete.csv \
  --send-emails \
  --dry-run \
  --limit 3
```

This shows what emails would be sent (without actually sending).

### Step 4: Send Real Emails

```bash
python tuffington_automation.py \
  --csv ria_firms_complete.csv \
  --send-emails \
  --limit 3
```

Emails will be saved to `email_drafts/` folder (since Microsoft Graph API isn't configured yet).

### Step 5: Scale Up

```bash
# Process 100 firms - scrape + generate missions
python tuffington_automation.py \
  --csv ria_firms_complete.csv \
  --process-missions \
  --limit 100

# Send emails to those firms
python tuffington_automation.py \
  --csv ria_firms_complete.csv \
  --send-emails \
  --limit 100
```

## 📊 Understanding the Output

### CSV Columns

After processing, your CSV will have:

| Column | Description |
|--------|-------------|
| `firm_name` | Company name |
| `website` | Website URL |
| `email` | Contact email |
| `mission_one_liner` | GPT-generated mission (≤15 words) |
| `status` | READY / SENT / FAILED / SKIPPED |
| `last_sent` | Timestamp when email was sent |
| `error_message` | Error details if failed |

### Status Meanings

- **READY** - Has mission, ready to send email
- **SENT** - Email successfully sent
- **FAILED** - Email send failed (see error_message)
- **SKIPPED** - No website or no email address

## 🎨 Simple Email Drafter

If you just want to generate emails manually (no automation):

```bash
# Preview one email
python tuffington_email_drafter.py preview --company "Goldman Sachs"

# Generate emails for 10 firms
python tuffington_email_drafter.py draft \
  --csv /Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv \
  --limit 10 \
  --output my_drafts
```

## 🔄 Resumable Processing

The automation is **fully resumable**. If it stops for any reason:

```bash
# Just run it again - it skips already processed firms
python tuffington_automation.py --csv firms.csv --all --limit 200
```

## 📧 Microsoft Graph API Setup (Optional)

To send emails via Outlook automatically:

1. Create an Azure app registration
2. Get: `client_id`, `tenant_id`, `client_secret`
3. Add to `tuffington_config.json`:

```json
{
  "openai_api_key": "sk-proj-YOUR_KEY",
  "use_graph_api": true,
  "client_id": "your-azure-client-id",
  "tenant_id": "your-azure-tenant-id",
  "client_secret": "your-azure-client-secret",
  "sender_email": "your@illinois.edu"
}
```

Without this, emails are saved to `email_drafts/` folder (which is fine for now!).

## 💡 Recommended Workflow

```bash
# Day 1: Process 50 missions
python tuffington_automation.py --csv firms.csv --process-missions --limit 50

# Day 2: Review missions in CSV, then send 20 emails
python tuffington_automation.py --csv firms.csv --send-emails --limit 20

# Day 3: Send 30 more
python tuffington_automation.py --csv firms.csv --send-emails --limit 30

# And so on...
```

## 🛠️ Common Commands

### Process missions only
```bash
python tuffington_automation.py --csv firms.csv --process-missions --limit 50
```

### Send emails only
```bash
python tuffington_automation.py --csv firms.csv --send-emails --limit 20
```

### Do both (complete pipeline)
```bash
python tuffington_automation.py --csv firms.csv --all --limit 50
```

### Dry run (test without sending)
```bash
python tuffington_automation.py --csv firms.csv --send-emails --dry-run
```

## 📁 Files & Logs

- `tuffington_automation.log` - Detailed processing log
- `email_drafts/` - Draft emails (if Graph API not configured)
- Updated CSV - Contains all status tracking

## 🎯 Ready to Go!

Your system is **production-ready**. Start with small batches (5-10 firms), review the quality, then scale up!

```bash
# Your first real run:
cd /Users/avinashsri/Desktop/TUFFRR/Tuffington

python tuffington_automation.py \
  --csv /Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv \
  --all \
  --limit 10
```

Good luck! 🚀 