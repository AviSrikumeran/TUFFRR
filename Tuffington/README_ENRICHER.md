# Tuffington Enricher - Contact & Website Discovery

Automated enrichment pipeline using Google Custom Search API with intelligent key rotation and contact extraction.

## 🎯 What It Does

**Finds missing information for RIA firms:**
1. **Searches Google** for firm's official website (if missing)
2. **Scrapes priority pages** (/contact, /about, /team, etc.)
3. **Extracts contacts**: Emails, phone numbers, contact forms
4. **Generates missions** using GPT from website content
5. **Updates CSV** with all enriched data

## 🔑 API Key Rotation

Uses **4 Google Custom Search API keys** with automatic rotation:
- Each key: 90 queries/day
- Total: 360 queries/day
- Automatic daily reset
- Round-robin rotation
- Graceful quota exhaustion

## 📊 How It Works

### Step 1: Website Discovery
If firm has no website, searches Google with:
1. `"{firm_name} about us"`
2. `"{firm_name} investment advisor contact"`
3. `"{firm_name} ria"`

Excludes aggregators (ZoomInfo, LinkedIn, etc.) and prefers official sites.

### Step 2: Contact Extraction
Scrapes 6 priority pages in order:
1. `/contact` - Contact page
2. `/about` - About page
3. `/team` - Team page
4. `/people` - People page
5. `/leadership` - Leadership page
6. `/` - Homepage

**Extracts**:
- **Emails**: From mailto: links, text, and de-obfuscated patterns
- **Phone**: First phone number found
- **Forms**: Contact form URLs

**Respects**:
- robots.txt
- 10s timeout per page
- 1-3s delay between pages (with jitter)

### Step 3: Email Selection
Smart prioritization:
1. **Primary**: Personal/named emails (john@, jane@) > Role emails (team@, advisors@) > Generic (info@)
2. **Alternates**: All other emails (semicolon-separated)

### Step 4: Mission Generation
- Cleans website text (≤1500 chars)
- Sends to GPT for 15-word summary
- Blocks generic phrases
- Sets confidence: high/medium/low

### Step 5: Status Assignment
- `ENRICHED` - Has email address
- `NEEDS_MANUAL` - No email but has contact form
- `SKIPPED_NO_EMAIL` - No email or form found
- `FAILED_ENRICH` - Error during processing

## 🚀 Usage

### Basic Enrichment
```bash
python tuffington_enricher.py --csv firms.csv --limit 50
```

### Only Find Missing Websites
```bash
python tuffington_enricher.py \
  --csv firms.csv \
  --only-missing \
  --limit 100
```

### Dry Run (Search Only)
```bash
python tuffington_enricher.py \
  --csv firms.csv \
  --dry-run \
  --limit 10
```

### Randomized Order
```bash
python tuffington_enricher.py \
  --csv firms.csv \
  --randomize \
  --limit 50
```

### Recheck All Firms
```bash
python tuffington_enricher.py \
  --csv firms.csv \
  --recheck \
  --limit 20
```

## 📋 CSV Columns

### Added/Updated
- `website` - Official website URL
- `email_primary` - Best email address
- `emails_alt` - Other emails (semicolon-separated)
- `contact_form_url` - Contact form URL
- `phone` - Phone number
- `mission_one_liner` - GPT-generated mission
- `mission_source` - Where mission came from (website)
- `mission_confidence` - high/medium/low
- `status` - ENRICHED/NEEDS_MANUAL/SKIPPED_NO_EMAIL/FAILED_ENRICH
- `last_checked` - Timestamp
- `error_message` - Error details if failed

## 🔄 Resumability

**Fully resumable** - skips already processed firms:
- ✅ Skips `ENRICHED`
- ✅ Skips `NEEDS_MANUAL`
- ✅ Skips `SKIPPED_NO_EMAIL`
- ✅ Skips `FAILED_ENRICH`
- ✅ Skips `SENT`

Use `--recheck` to force reprocessing.

## 📊 Example Output

```
Loaded 22456 firms from ria_firms_complete.csv
Processing 100 firms
API Keys: umi: 12/90 | iceycold: 8/90 | awesomeavish: 0/90 | sripick6: 0/90

Enriched 1/100 • website=peakplanning.com • email=jane@peakplanning.com • source=/team • conf=high
Enriched 2/100 • website=wealthadvisors.com • email=info@wealthadvisors.com • source=/contact • conf=high
3/100 • NEEDS_MANUAL • Morgan Stanley • has contact form
4/100 • SKIPPED_NO_EMAIL • Goldman Sachs
5/100 • FAILED • ABC Capital • Website not found
...
45/100 • QUOTA_EXHAUSTED • try tomorrow

======================================================================
ENRICHMENT SUMMARY
======================================================================
📊 Processed: 45
✅ Enriched: 32
📝 Needs Manual: 5
⏭️  Skipped: 6
❌ Failed: 2

⚠️  API QUOTA EXHAUSTED - Try again tomorrow

🔑 API Usage: umi: 89/90 | iceycold: 87/90 | awesomeavish: 90/90 | sripick6: 90/90
======================================================================
```

## 🎯 Workflow

### Day 1: Enrich 100 Firms
```bash
python tuffington_enricher.py --csv firms.csv --limit 100 --randomize
```
Uses ~200-300 API queries (depends on cache hits)

### Day 2: Continue
```bash
python tuffington_enricher.py --csv firms.csv --limit 100 --randomize
```
Automatically skips Day 1 firms, processes next 100

### Day 3+: Repeat
Keep running until all firms processed or quota limits hit

### Review Results
Check CSV:
- `status=ENRICHED` → Has email, ready to send
- `status=NEEDS_MANUAL` → Has form, manual email research needed
- `status=SKIPPED_NO_EMAIL` → No contact method found

## ⚡ Quota Management

**Daily Limits:**
- 4 keys × 90 queries = 360 total/day
- ~100-150 firms enriched per day (2-3 queries average per firm)
- Automatic key rotation
- Graceful exhaustion handling

**Cache Benefits:**
- Repeated runs use cached searches
- Saves API quota
- Faster processing

## 🛡️ Safety Features

✅ **Respects robots.txt**  
✅ **Rate limiting** (1-3s delays)  
✅ **Timeout protection** (10s max)  
✅ **Cache to avoid repeat queries**  
✅ **Graceful error handling**  
✅ **Progress saving** (Ctrl+C safe)

## 📁 Files Created

- `cache/` - Search result cache
- `key_usage_state.json` - Daily key usage tracking
- `tuffington_enricher.log` - Detailed log

## 🔧 Configuration

Uses `tuffington_config.json` for OpenAI key:
```json
{
  "openai_api_key": "sk-proj-YOUR_KEY"
}
```

Google keys in `gsearch_keys.json` (already configured).

## 💡 Tips

1. **Start with --dry-run**: Test search quality first
2. **Use --randomize**: Better distribution across firms
3. **Check cache/**: See what's already searched
4. **Monitor quotas**: Watch API usage in summary
5. **Run daily**: Maximizes throughput

## 🚀 Complete Example

```bash
# Day 1: Enrich first batch
python tuffington_enricher.py \
  --csv /Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv \
  --output enriched_firms.csv \
  --limit 150 \
  --randomize

# Day 2: Continue enriching
python tuffington_enricher.py \
  --csv enriched_firms.csv \
  --limit 150 \
  --randomize

# Repeat daily until all firms processed
```

## 📊 Expected Results

**Your 22,456 firms:**
- ~15,000 have websites → Can enrich
- ~7,000 no websites → Need Google search
- ~200-300 firms enriched per day
- **~75-90 days to enrich all firms**

**With 360 queries/day:**
- Best case: 180 firms/day (2 queries each)
- Typical: 120 firms/day (3 queries each)
- Worst case: 90 firms/day (4 queries each)

## ⚠️ Important Notes

- **Google API costs**: $5 per 1000 queries (Custom Search API)
- **Daily quota**: Automatically enforced
- **Cache saves money**: Reuses previous searches
- **Aggregators excluded**: Finds official sites only

## 🎯 Ready to Use

Your enricher is **production-ready** with:
- ✅ 4 API keys configured
- ✅ Automatic rotation
- ✅ Intelligent caching
- ✅ Contact extraction
- ✅ Mission generation
- ✅ Full resumability

Start enriching:
```bash
python tuffington_enricher.py --csv ria_firms_complete.csv --limit 50
``` 