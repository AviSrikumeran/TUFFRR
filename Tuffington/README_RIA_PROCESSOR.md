# Tuffington RIA Processor - Enhanced Three-Tier Mission Pipeline

Complete RIA firm processing with intelligent mission generation and email outreach.

## 🎯 Overview

This enhanced processor features a **three-tier mission generation pipeline** that ensures every firm gets the best possible mission statement:

### Three-Tier Pipeline

**Tier 1: Website Scrape** (Highest Quality)
- Fetches and cleans company website
- Removes navigation, menus, footers
- Sends up to 1500 chars to GPT
- **Result**: `mission_source=website`, `mission_confidence=high`

**Tier 2: SEC Lookup** (Medium Quality)
- Falls back if Tier 1 fails
- Looks up SEC IAPD/ADV filings
- Extracts firm brochure text
- **Result**: `mission_source=sec_adv`, `mission_confidence=medium`

**Tier 3: LLM Fallback** (Low Quality)
- Falls back if Tier 2 fails
- GPT uses only public knowledge
- Admits when details are unclear
- **Result**: `mission_source=llm_fallback`, `mission_confidence=low`

### Generic Filter

All missions are checked for banned generic phrases:
- ❌ "guiding individuals"
- ❌ "tailored planning"
- ❌ "comprehensive solutions"
- ❌ "financial goals"
- ❌ "personalized wealth management"

If generic or lacking 2+ concrete details → Falls back to:  
*"{firm_name} is a registered investment adviser. Public details are limited."*

## 📋 CSV Format

### Required Columns
- `firm_name` - Company name
- `website` - Website URL (optional but recommended)
- `email` - Contact email (**REQUIRED** to send)

### Auto-Added Tracking Columns
- `mission_one_liner` - Generated mission (≤15 words)
- `mission_source` - Where mission came from (website/sec_adv/llm_fallback/fallback)
- `mission_confidence` - Quality level (high/medium/low)
- `status` - Processing state
- `last_sent` - Timestamp when email was sent
- `error_message` - Error details if failed

### Status Values
- `PENDING` - Not yet processed
- `SENT` - Email successfully sent
- `SKIPPED_NO_EMAIL` - No email address provided
- `FAILED_LOOKUP` - All 3 tiers failed
- `FAILED_SEND` - Email sending failed after retries

## 🚀 Usage

### Basic Processing

Process firms and send emails:
```bash
python tuffington_ria_processor.py \
  --csv /Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv \
  --limit 50
```

### Dry Run Mode

Generate missions but DON'T send emails:
```bash
python tuffington_ria_processor.py \
  --csv firms.csv \
  --dry-run \
  --limit 10
```

Perfect for testing mission quality before sending!

### Randomized Order

Process firms in random order:
```bash
python tuffington_ria_processor.py \
  --csv firms.csv \
  --randomize \
  --limit 100
```

### Force Reprocess

Reprocess already completed firms:
```bash
python tuffington_ria_processor.py \
  --csv firms.csv \
  --force \
  --limit 20
```

Normally skips SENT/FAILED/SKIPPED firms. Use `--force` to reprocess them.

### Custom Output

Save to different file:
```bash
python tuffington_ria_processor.py \
  --csv input.csv \
  --output output_processed.csv \
  --limit 100
```

## 📊 Example Output

### Console Logging

```
Loaded 22456 firms from ria_firms_complete.csv
Processing 100 firms

Processed 1/100 • SKIPPED_NO_EMAIL • ABC Advisors
Processed 2/100 • SOURCE=website • CONF=high • SENT ✓ • XYZ Capital
Processed 3/100 • SOURCE=website • CONF=high • SENT ✓ • Peak Planning
Processed 4/100 • SOURCE=sec_adv • CONF=medium • SENT ✓ • Wealth Management AG
Processed 5/100 • SOURCE=llm_fallback • CONF=low • SENT ✓ • Bay Point Advisors
Processed 6/100 • SOURCE=website • CONF=high • FAILED_SEND • Morgan Stanley

======================================================================
TUFFINGTON RIA PROCESSOR SUMMARY
======================================================================

📊 Total Processed: 100
✓  SENT: 83
⏭️  SKIPPED (No Email): 12
❌ FAILED (Lookup): 2
❌ FAILED (Send): 3

🎯 Mission Sources:
   Tier 1 (Website): 65
   Tier 2 (SEC ADV): 8
   Tier 3 (LLM): 10

======================================================================
```

### CSV Before

```csv
Name,Website,Email
Morgan Stanley,https://morganstanley.com,contact@ms.com
Goldman Sachs,,
Fidelity,https://fidelity.com,info@fidelity.com
```

### CSV After

```csv
firm_name,website,email,mission_one_liner,mission_source,mission_confidence,status,last_sent,error_message
Morgan Stanley,https://morganstanley.com,contact@ms.com,providing investment banking and wealth management for institutions and individuals,website,high,SENT,2025-09-30T16:30:00,
Goldman Sachs,,,,,SKIPPED_NO_EMAIL,,No valid email address
Fidelity,https://fidelity.com,info@fidelity.com,offering retirement services and investment products to millions of clients,website,high,SENT,2025-09-30T16:30:15,
```

## 🔄 Retry Logic

### Email Sending Retries
- **HTTP 429 (Rate Limited)**: Respects Retry-After header + random jitter (0-10s)
- **Transient Errors**: Exponential backoff (2^attempt seconds)
- **Max Retries**: 3 attempts total
- **Timeout Errors**: Retry with backoff

### Backoff Strategy
1. First retry: Wait 1-2 seconds
2. Second retry: Wait 2-4 seconds
3. Third retry: Wait 4-8 seconds

All with random jitter to avoid thundering herd.

## 📧 Email Template

Every email follows the exact structure:

**Subject**: `{company_name} – Addressing a new set of clients.`

**Body**:
```
Dear {company_name},

My name is Avinash, and I am a second-year studying Computer Science 
and Mathematics at the University of Illinois Urbana-Champaign. I 
recently learned about {company_name} and was struck by your focus on 
{mission_one_liner}, which stood out to me.

[Randomly selected variant paragraph - one of 3 options]

I would love to briefly share this idea with you and hear how you think 
about engaging the next generation of investors.

Looking forward to speaking with you!

Sincerely,
Avinash

Phone number: (408) 460 6775
LinkedIn: https://www.linkedin.com/in/avinash-sri-kumeran-695191203/
```

## 🎯 Complete Workflow Example

```bash
# Step 1: Dry run to generate missions only
python tuffington_ria_processor.py \
  --csv ria_firms_complete.csv \
  --output ria_with_missions.csv \
  --dry-run \
  --limit 100

# Step 2: Review missions in CSV
# Check mission_one_liner, mission_source, mission_confidence columns

# Step 3: Send emails to firms with good missions
python tuffington_ria_processor.py \
  --csv ria_with_missions.csv \
  --limit 50

# Step 4: Continue with more (automatically resumes)
python tuffington_ria_processor.py \
  --csv ria_with_missions.csv \
  --limit 100
```

## 🛡️ Resumability

The system is **fully resumable**:

- ✅ Skips firms with `status=SENT`
- ✅ Skips firms with `status=SKIPPED_NO_EMAIL`
- ✅ Skips firms with `status=FAILED_LOOKUP`
- ✅ Skips firms with `status=FAILED_SEND`
- ✅ Only processes `status=PENDING` firms

**Interrupted mid-run?** Just run it again - it picks up where it left off!

## 🎲 Randomization

Use `--randomize` to shuffle order:
- Prevents sequential processing of similar firms
- Better distribution if rate limits hit
- Useful for testing random samples

## ⚠️ Important Notes

### Email Requirement
**Firms WITHOUT email addresses are ALWAYS skipped** (status=SKIPPED_NO_EMAIL).  
The system will NOT attempt to look up or guess email addresses.

### Current CSV Issue
Your `ria_firms_complete.csv` has:
- **22,456 total firms**
- **Only 7 with email addresses** (0.03%!)
- Most Email column values are empty or malformed (e.g., "Twitter@DPC.io")

**Action needed**: You need to populate the Email column with real email addresses before the system can send emails. The mission generation works fine, but sending requires valid emails.

### Workaround
1. Run in `--dry-run` mode to generate all missions
2. Separately populate emails (manual research, another tool, etc.)
3. Then run without `--dry-run` to send

## 📁 Files Created

- `tuffington_ria_processor.log` - Detailed processing log
- `email_drafts/*.txt` - Draft emails (if Graph API not configured)
- Updated CSV with all tracking columns

## 🔧 Configuration

Uses `tuffington_config.json`:

```json
{
  "openai_api_key": "sk-proj-YOUR_KEY",
  "use_graph_api": true,
  "client_id": "azure-app-client-id",
  "tenant_id": "azure-tenant-id",
  "client_secret": "azure-client-secret",
  "sender_email": "your@illinois.edu"
}
```

Without Graph API, emails save to `email_drafts/` folder.

## 💡 Best Practices

1. **Start with dry-run**: Test mission quality first
2. **Use small limits**: Process 10-50 at a time
3. **Review missions**: Check CSV after dry-run
4. **Gradual scale**: Increase limits gradually
5. **Monitor logs**: Check `tuffington_ria_processor.log`

## 🚀 Ready to Use

The system is production-ready and will:
- ✅ Generate high-quality missions using 3-tier pipeline
- ✅ Skip firms without emails (not fail!)
- ✅ Handle errors gracefully
- ✅ Retry transient failures
- ✅ Resume from interruptions
- ✅ Track everything in CSV

```bash
# Your first real run:
python tuffington_ria_processor.py \
  --csv /Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv \
  --dry-run \
  --limit 100
```

**Note**: Since your CSV has almost no emails, the system will generate missions for firms with websites, but skip almost all firms at the email-sending stage. You'll need to populate emails separately before emails can be sent. 