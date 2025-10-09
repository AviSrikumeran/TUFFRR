# Tuffington Email Drafter

An AI-powered email drafting assistant that generates personalized outreach emails for financial firms using GPT.

## Overview

Tuffington generates outreach emails with a fixed structure while personalizing them based on company information. It uses GPT to analyze company data and create appropriate mission statements and keywords, then assembles emails following your exact specifications.

## Features

- **Fixed Email Structure**: Every email follows the exact format you specified
- **GPT-Powered Personalization**: Automatically generates mission one-liners and keywords from company data
- **Three Paragraph Variants**: Randomly selects from three different value proposition paragraphs
- **Batch Processing**: Process multiple firms from CSV files
- **Preview Mode**: Test with individual companies before batch processing

## Installation

Make sure you have the required dependencies:

```bash
pip install openai
```

## Usage

### Preview a Single Email

Test the email generation with a single company:

```bash
python tuffington_email_drafter.py preview --company "Goldman Sachs"
```

Or provide your own mission and keyword:

```bash
python tuffington_email_drafter.py preview \
  --company "Morgan Stanley" \
  --mission "helping institutions manage complex portfolios with data driven strategies" \
  --keyword "institutional wealth"
```

### Draft Emails from CSV

Generate emails for all firms in your CSV file:

```bash
python tuffington_email_drafter.py draft \
  --csv ../RIA/FIRMS/ria_firms_complete.csv \
  --output drafts
```

Draft emails for the first 10 firms only:

```bash
python tuffington_email_drafter.py draft \
  --csv ../RIA/FIRMS/ria_firms_complete.csv \
  --limit 10 \
  --output drafts
```

Generate only a combined file (no individual files):

```bash
python tuffington_email_drafter.py draft \
  --csv ../RIA/FIRMS/ria_firms_complete.csv \
  --limit 5 \
  --no-individual
```

## Email Structure

Every email follows this exact structure:

1. **Subject**: `[company_name] – Addressing a new set of clients.`

2. **Greeting**: `Dear [company_name],`

3. **Introduction**: 
   > My name is Avinash, and I am a second-year studying Computer Science and Mathematics at the University of Illinois Urbana-Champaign. I recently learned about [company_name] and was struck by your focus on [mission_one_liner], which stood out to me.

4. **Value Proposition** (randomly selected from 3 variants)

5. **Closing**: 
   > I would love to briefly share this idea with you and hear how you think about engaging the next generation of investors.

6. **Sign-off**:
   > Looking forward to speaking with you!
   > Sincerely, Avinash
   > Phone number: (408) 460 6775
   > LinkedIn: https://www.linkedin.com/in/avinash-sri-kumeran-695191203/

## The Three Paragraph Variants

### Variant 1
> I guarantee that with [company_name]'s partnership we can address an entirely new set of clients. By combining your strategies with my project TUFFRR, we can manage the equity of college students across the nation. This unique form of capital management would give millions of young investors the confidence to enter the market, creating an unprecedented stream of capital that only [company_name] has the expertise to guide.

### Variant 2
> With [company_name]'s partnership we can redefine capital management for the next generation. TUFFRR is designed to make trading so simple that every college student can participate, turning small contributions into a powerful stream of capital. No other firm is better positioned than [company_name] to guide this wave of new investors with proven strategies.

### Variant 3
> I know that partnering with [company_name] and TUFFRR can unlock an entirely new capital base. Millions of students and young adults, each starting with just a few dollars, can build confidence through simple setups. Together we can mobilize this equity into a powerful force that reshapes how the next generation invests and how capital is managed at scale.

## Output

The script generates:

1. **Individual email files**: One `.txt` file per firm in the output directory
2. **Combined file**: All emails in a single timestamped file
3. **Log file**: `tuffington_drafter.log` with processing details

## CSV Format

The script expects a CSV file with these columns:
- `Name`: Company name (required)
- `Website`: Company website (optional but helps GPT)
- `Email`: Contact email (optional)
- `City`: City location (optional)
- `State_Province`: State (optional)

## Configuration

The script uses `tuffington_config.json` for:
- OpenAI API key
- Other configuration settings

Make sure your `openai_api_key` is set in the config file.

## Examples

### Example Output

```
Subject: Morgan Stanley – Addressing a new set of clients.

Dear Morgan Stanley,

My name is Avinash, and I am a second-year studying Computer Science and Mathematics at the University of Illinois Urbana-Champaign. I recently learned about Morgan Stanley and was struck by your focus on helping institutions manage complex portfolios with data driven strategies, which stood out to me.

With Morgan Stanley's partnership we can redefine capital management for the next generation. TUFFRR is designed to make trading so simple that every college student can participate, turning small contributions into a powerful stream of capital. No other firm is better positioned than Morgan Stanley to guide this wave of new investors with proven strategies.

I would love to briefly share this idea with you and hear how you think about engaging the next generation of investors.

Looking forward to speaking with you!

Sincerely,
Avinash

Phone number: (408) 460 6775
LinkedIn: https://www.linkedin.com/in/avinash-sri-kumeran-695191203/
```

## Tips

1. **Start with Preview**: Test with a few companies using preview mode before batch processing
2. **Use Limits**: When testing, use `--limit 5` to process just a few firms first
3. **Check Logs**: Review `tuffington_drafter.log` for any issues
4. **API Costs**: Each email requires 1 GPT API call (~$0.001-0.002 per email)
5. **Rate Limiting**: The script adds small delays every 5 emails to avoid rate limits

## Troubleshooting

**"OpenAI API key not found"**
- Check that `tuffington_config.json` exists and contains `openai_api_key`

**"Could not load CSV file"**
- Verify the CSV path is correct
- Check CSV has a `Name` column

**GPT generates jargon**
- The script has fallback options if GPT fails
- Mission generation should be simple by design

## Files Created

- `drafts/001_Company_Name.txt` - Individual email files
- `drafts/all_emails_YYYYMMDD_HHMMSS.txt` - Combined file
- `tuffington_drafter.log` - Processing log 