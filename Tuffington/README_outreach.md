# Outlook (.edu) Outreach Sender

A comprehensive email outreach system designed for student researchers to safely and compliantly contact RIA firms with proper throttling, validation, and tracking.

## 🚀 Features

- **Complete Workflow Management**: Tracks emails from draft to follow-up
- **Student-Safe Throttling**: 40 emails/day, batches of 5, with smart delays
- **Compliance Built-in**: Do-not-contact lists, opt-out handling, bounce management
- **Status Tracking**: Live CSV checklist showing email status at a glance
- **Duplicate Prevention**: Prevents sending to same email twice
- **Error Handling**: Comprehensive logging and error recovery
- **Dry-Run Mode**: Preview emails before sending
- **Resume Capability**: Pick up where you left off

## 📋 Status Values

- `PENDING`: Ready to process
- `DRAFTED`: Draft created but not sent
- `SENT`: Email successfully sent
- `BOUNCED`: Email bounced (added to do-not-contact)
- `REPLIED`: Recipient replied
- `UNSUB`: Recipient unsubscribed (added to do-not-contact)
- `SKIPPED_DUP`: Duplicate email address
- `SKIPPED_INVALID`: Invalid email format
- `ERROR`: Processing error occurred

## 🛠 Installation

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Settings**:
   Edit `outreach_config.json` with your details:
   ```json
   {
     "sender_name": "Your Full Name",
     "sender_title": "Graduate Student | Business Research",
     "sender_address": "Your University\nDepartment\nAddress",
     "sender_email": "your.name@university.edu"
   }
   ```

## 📊 CSV Format

Your CSV must have these columns:

| Column | Required | Description |
|--------|----------|-------------|
| FirmName | Yes | Company name |
| ContactName | No | Contact person name |
| Email | Yes | Email address |
| City | No | City location |
| State | No | State/Province |
| Website | No | Company website |
| Notes | No | Additional notes |

**Status columns are auto-added**: Status, DraftedAt, SentAt, FollowUpDueAt, LastEventAt, Attempts, MessageId, LastError

## 🎯 Quick Start

### 1. Convert RIA Data to Outreach Format

```bash
# Convert your RIA data (limit to 100 for testing)
python convert_ria_to_outreach.py ria_firms_complete.csv outreach_firms.csv --limit 100
```

### 2. Test with Dry Run

```bash
# Generate 5 preview emails to check formatting
python outreach_sender.py --csv outreach_firms.csv --mode draft --limit 5 --dry-run --config outreach_config.json
```

Check the `previews/` folder for generated email drafts.

### 3. Create Drafts

```bash
# Create actual email drafts (safe mode)
python outreach_sender.py --csv outreach_firms.csv --mode draft --limit 10 --config outreach_config.json
```

### 4. Send Emails (Production)

```bash
# Send emails with throttling (production mode)
python outreach_sender.py --csv outreach_firms.csv --mode send --limit 20 --config outreach_config.json
```

## 🔧 Command Line Options

```bash
python outreach_sender.py [options]

Required:
  --csv PATH              Path to CSV file with firm data

Options:
  --mode {draft|send}     Create drafts or send emails (default: draft)
  --limit N               Process only N records
  --resume                Skip already processed records
  --tags TEXT             Additional tags for categorization
  --dry-run               Generate previews instead of real drafts
  --config PATH           Path to configuration file
```

## 📈 Throttling & Safety

The system implements student-safe throttling:

- **Daily Limit**: 40 emails maximum
- **Batch Size**: 5 emails per batch
- **Email Delays**: 30-90 seconds between emails
- **Batch Delays**: 5-10 minutes between batches
- **Bounce Protection**: Stops if bounce rate >5% over last 50 sends
- **Error Backoff**: Exponential delays on consecutive errors

## 📝 Compliance Features

### Do-Not-Contact Management
- Automatic `do_not_contact.csv` file
- Bounced emails automatically added
- "STOP" replies automatically processed
- Manual additions supported

### Email Footer
Every email includes:
```
---
This message was sent by [Your Name]
[Your Address]

To opt out of future communications, reply with "STOP" in the subject line.
This is a one-time outreach regarding potential business opportunities.
```

### Logging
- **outbox_log.csv**: Append-only log of all attempts
- **outreach_sender.log**: Detailed system logs
- **CSV updates**: Atomic updates to main CSV file

## 📊 Monitoring Progress

Your CSV file becomes a live checklist:

```csv
FirmName,Email,Status,SentAt,FollowUpDueAt,Attempts,LastError
"Peak Planning",info@peak.com,SENT,2025-01-15T10:30:00,2025-01-22T10:30:00,1,
"Wealth Corp",contact@wealth.com,BOUNCED,,,1,"550 No such user"
"Advisory LLC",hello@advisory.com,DRAFTED,2025-01-15T10:25:00,,,1,
```

## 🔄 Resume Processing

```bash
# Resume where you left off
python outreach_sender.py --csv outreach_firms.csv --mode send --resume --config outreach_config.json
```

Only processes records with `Status = PENDING`.

## 📧 Email Template

The system generates professional emails:

**Subject**: `Partnership Opportunity - [Firm Name]`

**Body**:
```
Dear [Contact Name / Team],

I hope this message finds you well. I'm [Your Name], [Your Title], and I'm reaching out regarding potential partnership opportunities with [Firm Name] in [City, State].

[Website mention if available]

I believe there may be synergies between our organizations that could be mutually beneficial. I'd welcome the opportunity to discuss how we might collaborate or support each other's growth.

Would you be open to a brief conversation in the coming weeks? I'm happy to work around your schedule.

Thank you for your time and consideration.

Best regards,
[Your Name]
```

## 🎯 Best Practices

1. **Start Small**: Use `--limit 5 --dry-run` to test
2. **Check Previews**: Review generated emails before sending
3. **Monitor Bounces**: Watch for high bounce rates
4. **Respect Limits**: Don't exceed 40 emails/day
5. **Update Config**: Personalize your details in config file
6. **Backup Data**: Keep copies of your CSV files

## 🚨 Error Handling

The system handles:
- **Invalid Emails**: Marked as `SKIPPED_INVALID`
- **Duplicates**: Marked as `SKIPPED_DUP`
- **Bounces**: Marked as `BOUNCED`, added to do-not-contact
- **API Errors**: Exponential backoff, detailed logging
- **Network Issues**: Retry logic with delays

## 📈 Summary Reports

After each run, get detailed statistics:

```
📊 Processed: 25
📝 Drafted: 20
📧 Sent: 15
⏭️  Skipped (Duplicate): 3
❌ Skipped (Invalid): 2
💥 Errors: 0

📅 Next 10 Follow-ups Due:
   • 2025-01-22: Peak Planning (info@peak.com)
   • 2025-01-23: Wealth Corp (contact@wealth.com)
```

## 🔐 Security Notes

- Never commit config files with credentials
- Use app-specific passwords for email
- Keep do-not-contact lists backed up
- Monitor logs for suspicious activity

## 🤝 Support

For issues or questions:
1. Check logs in `outreach_sender.log`
2. Review error messages in CSV `LastError` column
3. Use `--dry-run` to debug email generation
4. Start with small `--limit` values for testing

---

**Remember**: This tool is designed for legitimate business outreach. Always respect recipients' wishes and comply with anti-spam regulations. 