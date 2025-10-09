#!/usr/bin/env python3
"""
Tuffington Automation - Complete RIA Outreach Pipeline
Processes firms, scrapes websites, generates missions, and sends personalized emails.
"""

import argparse
import json
import logging
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import re

# Core dependencies
import pandas as pd
import requests
from bs4 import BeautifulSoup

# OpenAI API
try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False
    print("Error: OpenAI library not installed. Install with: pip install openai")
    sys.exit(1)

# Microsoft Graph API
try:
    import msal
    HAS_MSAL = True
except ImportError:
    HAS_MSAL = False
    print("Warning: MSAL library not installed. Email sending will be disabled.")
    print("Install with: pip install msal")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('tuffington_automation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Status constants
class Status:
    READY = "READY"
    SENT = "SENT"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class WebScraper:
    """Scrapes and cleans website content"""
    
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        })
    
    def fetch_and_clean(self, url: str, max_chars: int = 1500) -> Optional[str]:
        """Fetch website and return cleaned body text"""
        try:
            # Clean and normalize URL
            url = url.strip()
            
            # Remove duplicate protocols (e.g., "HTTPS://HTTP://...")
            url = re.sub(r'^(https?://)+(https?://)?', '', url, flags=re.IGNORECASE)
            
            # Ensure URL has protocol
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            # Fetch page
            response = self.session.get(url, timeout=self.timeout, allow_redirects=True)
            response.raise_for_status()
            
            # Parse HTML
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Remove unwanted elements
            for element in soup(['script', 'style', 'nav', 'header', 'footer', 
                                'aside', 'menu', 'iframe', 'noscript']):
                element.decompose()
            
            # Also remove common navigation classes/ids
            for element in soup.find_all(class_=re.compile(r'(nav|menu|footer|header|sidebar)', re.I)):
                element.decompose()
            for element in soup.find_all(id=re.compile(r'(nav|menu|footer|header|sidebar)', re.I)):
                element.decompose()
            
            # Get main content - prioritize main, article, or body
            main_content = soup.find('main') or soup.find('article') or soup.find('body')
            
            if main_content:
                # Extract text and clean it
                text = main_content.get_text(separator=' ', strip=True)
                # Clean up whitespace
                text = re.sub(r'\s+', ' ', text).strip()
                
                # Truncate to max_chars
                if len(text) > max_chars:
                    text = text[:max_chars] + "..."
                
                return text
            
            return None
            
        except requests.exceptions.Timeout:
            logger.warning(f"Timeout fetching {url}")
            return None
        except requests.exceptions.RequestException as e:
            logger.warning(f"Error fetching {url}: {e}")
            return None
        except Exception as e:
            logger.warning(f"Unexpected error scraping {url}: {e}")
            return None


class MissionGenerator:
    """Generates mission one-liners using GPT"""
    
    def __init__(self, api_key: str):
        self.client = OpenAI(api_key=api_key)
    
    def generate_mission(self, firm_name: str, website_text: str) -> str:
        """Generate mission one-liner from website text"""
        
        prompt = f"""Summarize the mission of {firm_name} from this website text. STRICT REQUIREMENTS:
- Maximum 15 words
- Be specific, avoid generic terms like 'guiding individuals' or 'tailored planning'
- Mention unique focus areas, products, or clientele
- Use simple, clear language
- NO fluff or jargon

Website text:
{website_text}

Output ONLY the mission summary (15 words max), nothing else."""

        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a business analyst who writes ultra-concise, specific summaries. Maximum 15 words. No generic language."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=40
            )
            
            mission = response.choices[0].message.content.strip()
            
            # Remove quotes if GPT added them
            mission = mission.strip('"').strip("'")
            
            # Ensure it's not too long
            if len(mission.split()) > 20:
                mission = ' '.join(mission.split()[:20])
            
            logger.info(f"Generated mission for {firm_name}: {mission}")
            return mission
            
        except Exception as e:
            logger.error(f"Failed to generate mission for {firm_name}: {e}")
            return "providing financial services and investment management"


class EmailSender:
    """Sends emails via Microsoft Graph API"""
    
    # Three paragraph variants
    PARAGRAPH_VARIANTS = [
        "I guarantee that with {company_name}'s partnership we can address an entirely new set of clients. By combining your strategies with my project TUFFRR, we can manage the equity of college students across the nation. This unique form of capital management would give millions of young investors the confidence to enter the market, creating an unprecedented stream of capital that only {company_name} has the expertise to guide.",
        
        "With {company_name}'s partnership we can redefine capital management for the next generation. TUFFRR is designed to make trading so simple that every college student can participate, turning small contributions into a powerful stream of capital. No other firm is better positioned than {company_name} to guide this wave of new investors with proven strategies.",
        
        "I know that partnering with {company_name} and TUFFRR can unlock an entirely new capital base. Millions of students and young adults, each starting with just a few dollars, can build confidence through simple setups. Together we can mobilize this equity into a powerful force that reshapes how the next generation invests and how capital is managed at scale."
    ]
    
    CONTACT_INFO = {
        'name': 'Avinash',
        'title': 'second-year studying Computer Science and Mathematics at the University of Illinois Urbana-Champaign',
        'phone': '(408) 460 6775',
        'linkedin': 'https://www.linkedin.com/in/avinash-sri-kumeran-695191203/'
    }
    
    def __init__(self, config: Dict):
        self.config = config
        self.access_token = None
        
        if HAS_MSAL and config.get('use_graph_api'):
            self._authenticate()
    
    def _authenticate(self):
        """Authenticate with Microsoft Graph API"""
        try:
            app = msal.ConfidentialClientApplication(
                self.config.get('client_id'),
                authority=f"https://login.microsoftonline.com/{self.config.get('tenant_id')}",
                client_credential=self.config.get('client_secret'),
            )
            
            result = app.acquire_token_silent(
                ["https://graph.microsoft.com/.default"],
                account=None
            )
            
            if not result:
                result = app.acquire_token_for_client(
                    scopes=["https://graph.microsoft.com/.default"]
                )
            
            if "access_token" in result:
                self.access_token = result["access_token"]
                logger.info("Successfully authenticated with Microsoft Graph API")
            else:
                logger.error(f"Authentication failed: {result.get('error_description')}")
                
        except Exception as e:
            logger.error(f"Failed to authenticate: {e}")
    
    def generate_email_content(self, company_name: str, mission_one_liner: str) -> Tuple[str, str]:
        """Generate email subject and body"""
        
        # Subject line
        subject = f"{company_name} – Addressing a new set of clients."
        
        # Greeting
        greeting = f"Dear {company_name},"
        
        # Introduction paragraph
        intro = (
            f"My name is {self.CONTACT_INFO['name']}, and I am a "
            f"{self.CONTACT_INFO['title']}. I recently learned about "
            f"{company_name} and was struck by your focus on {mission_one_liner}, "
            f"which stood out to me."
        )
        
        # Randomly select one of three variants
        variant = random.choice(self.PARAGRAPH_VARIANTS).format(company_name=company_name)
        
        # Closing paragraph
        closing = (
            "I would love to briefly share this idea with you and hear how you think "
            "about engaging the next generation of investors."
        )
        
        # Sign-off
        signoff = (
            f"Looking forward to speaking with you!\n\n"
            f"Sincerely,\n"
            f"{self.CONTACT_INFO['name']}\n\n"
            f"Phone number: {self.CONTACT_INFO['phone']}\n"
            f"LinkedIn: {self.CONTACT_INFO['linkedin']}"
        )
        
        # Combine all parts
        body = (
            f"{greeting}\n\n"
            f"{intro}\n\n"
            f"{variant}\n\n"
            f"{closing}\n\n"
            f"{signoff}"
        )
        
        return subject, body
    
    def send_email(self, to_email: str, company_name: str, mission_one_liner: str) -> Tuple[bool, str]:
        """Send email via Microsoft Graph API"""
        
        # Generate email content
        subject, body = self.generate_email_content(company_name, mission_one_liner)
        
        # If Graph API is not configured, save to drafts folder
        if not self.access_token or not self.config.get('use_graph_api'):
            return self._save_draft(to_email, subject, body, company_name)
        
        try:
            # Send via Graph API
            endpoint = f"https://graph.microsoft.com/v1.0/users/{self.config.get('sender_email')}/sendMail"
            
            email_msg = {
                "message": {
                    "subject": subject,
                    "body": {
                        "contentType": "Text",
                        "content": body
                    },
                    "toRecipients": [
                        {
                            "emailAddress": {
                                "address": to_email
                            }
                        }
                    ]
                }
            }
            
            headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.post(endpoint, headers=headers, json=email_msg)
            
            if response.status_code == 202:
                logger.info(f"Email sent successfully to {to_email}")
                return True, ""
            else:
                error_msg = f"Failed to send email: {response.status_code} - {response.text}"
                logger.error(error_msg)
                return False, error_msg
                
        except Exception as e:
            error_msg = f"Exception sending email: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def _save_draft(self, to_email: str, subject: str, body: str, company_name: str) -> Tuple[bool, str]:
        """Save email as draft file (fallback when Graph API not available)"""
        try:
            drafts_dir = Path("email_drafts")
            drafts_dir.mkdir(exist_ok=True)
            
            safe_name = "".join(c if c.isalnum() else "_" for c in company_name[:50])
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = drafts_dir / f"{timestamp}_{safe_name}.txt"
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"To: {to_email}\n")
                f.write(f"Subject: {subject}\n\n")
                f.write(body)
            
            logger.info(f"Email draft saved to {filename}")
            return True, ""
            
        except Exception as e:
            error_msg = f"Failed to save draft: {str(e)}"
            logger.error(error_msg)
            return False, error_msg


class TuffingtonAutomation:
    """Main automation orchestrator"""
    
    def __init__(self, config_path: str = "tuffington_config.json"):
        self.config = self._load_config(config_path)
        self.scraper = WebScraper(timeout=self.config.get('scrape_timeout', 10))
        
        if HAS_OPENAI and self.config.get('openai_api_key'):
            self.mission_gen = MissionGenerator(self.config['openai_api_key'])
        else:
            logger.error("OpenAI API key not configured")
            sys.exit(1)
        
        self.email_sender = EmailSender(self.config)
    
    def _load_config(self, config_path: str) -> Dict:
        """Load configuration"""
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load config: {e}")
                sys.exit(1)
        else:
            logger.error(f"Config file not found: {config_path}")
            sys.exit(1)
    
    def load_csv(self, csv_path: str) -> pd.DataFrame:
        """Load CSV and ensure required columns exist"""
        try:
            df = pd.read_csv(csv_path)
            
            # Handle both input format (Name, Website, Email) and output format (firm_name, website, email)
            if 'Name' in df.columns:
                df = df.rename(columns={
                    'Name': 'firm_name',
                    'Website': 'website',
                    'Email': 'email'
                })
            
            # Ensure required columns exist
            required_cols = ['firm_name', 'website', 'email']
            for col in required_cols:
                if col not in df.columns:
                    logger.error(f"Required column '{col}' not found in CSV. CSV must have 'Name', 'Website', 'Email' or 'firm_name', 'website', 'email'")
                    sys.exit(1)
            
            # Add tracking columns if they don't exist
            if 'mission_one_liner' not in df.columns:
                df['mission_one_liner'] = ''
            if 'status' not in df.columns:
                df['status'] = Status.READY
            if 'last_sent' not in df.columns:
                df['last_sent'] = ''
            if 'error_message' not in df.columns:
                df['error_message'] = ''
            
            logger.info(f"Loaded {len(df)} firms from {csv_path}")
            return df
            
        except Exception as e:
            logger.error(f"Failed to load CSV: {e}")
            sys.exit(1)
    
    def save_csv(self, df: pd.DataFrame, csv_path: str):
        """Save updated CSV"""
        try:
            # Select only the required columns in the right order
            output_cols = ['firm_name', 'website', 'email', 'mission_one_liner', 
                          'status', 'last_sent', 'error_message']
            
            # Keep any other original columns
            for col in df.columns:
                if col not in output_cols:
                    output_cols.append(col)
            
            df[output_cols].to_csv(csv_path, index=False)
            logger.info(f"Saved updated CSV to {csv_path}")
            
        except Exception as e:
            logger.error(f"Failed to save CSV: {e}")
    
    def process_missions(self, df: pd.DataFrame, limit: Optional[int] = None) -> pd.DataFrame:
        """Process firms to generate mission one-liners"""
        
        # Find firms that need mission generation
        needs_mission = df[
            (df['status'] == Status.READY) & 
            (df['mission_one_liner'].isna() | (df['mission_one_liner'] == ''))
        ]
        
        if limit:
            needs_mission = needs_mission.head(limit)
        
        total = len(needs_mission)
        logger.info(f"Processing missions for {total} firms")
        
        for idx, (i, row) in enumerate(needs_mission.iterrows(), 1):
            firm_name = row['firm_name']
            website = row['website']
            
            logger.info(f"[{idx}/{total}] Processing {firm_name}...")
            
            # Check if website exists
            if pd.isna(website) or not str(website).strip():
                logger.info(f"  ⏭️  No website - SKIPPED")
                df.at[i, 'status'] = Status.SKIPPED
                df.at[i, 'error_message'] = 'No website provided'
                continue
            
            # Scrape website
            website_text = self.scraper.fetch_and_clean(str(website))
            
            if not website_text:
                logger.info(f"  ⏭️  Could not scrape website - SKIPPED")
                df.at[i, 'status'] = Status.SKIPPED
                df.at[i, 'error_message'] = 'Could not scrape website'
                continue
            
            # Generate mission
            mission = self.mission_gen.generate_mission(firm_name, website_text)
            df.at[i, 'mission_one_liner'] = mission
            
            logger.info(f"  ✓ Mission generated: {mission}")
            
            # Small delay to avoid rate limits
            if idx % 5 == 0:
                time.sleep(1)
        
        return df
    
    def send_emails(self, df: pd.DataFrame, limit: Optional[int] = None, 
                   dry_run: bool = False) -> pd.DataFrame:
        """Send emails to firms with READY status"""
        
        # Find firms ready to email
        ready_to_send = df[df['status'] == Status.READY]
        
        if limit:
            ready_to_send = ready_to_send.head(limit)
        
        total = len(ready_to_send)
        
        if total == 0:
            logger.info("No firms ready to send emails")
            return df
        
        logger.info(f"Sending emails to {total} firms{' (DRY RUN)' if dry_run else ''}")
        
        for idx, (i, row) in enumerate(ready_to_send.iterrows(), 1):
            firm_name = row['firm_name']
            email = row['email']
            mission = row['mission_one_liner']
            
            logger.info(f"[{idx}/{total}] {firm_name}...")
            
            # Validate email
            if pd.isna(email) or not str(email).strip() or '@' not in str(email):
                logger.info(f"  ❌ Invalid email - SKIPPED")
                df.at[i, 'status'] = Status.SKIPPED
                df.at[i, 'error_message'] = 'Invalid or missing email'
                continue
            
            # Validate mission
            if pd.isna(mission) or not str(mission).strip():
                logger.info(f"  ❌ No mission - SKIPPED")
                df.at[i, 'status'] = Status.SKIPPED
                df.at[i, 'error_message'] = 'No mission one-liner'
                continue
            
            if dry_run:
                logger.info(f"  🔍 DRY RUN - Would send to {email}")
                continue
            
            # Send email
            success, error = self.email_sender.send_email(str(email), firm_name, str(mission))
            
            if success:
                logger.info(f"  ✓ SENT to {email}")
                df.at[i, 'status'] = Status.SENT
                df.at[i, 'last_sent'] = datetime.now().isoformat()
                df.at[i, 'error_message'] = ''
            else:
                logger.info(f"  ❌ FAILED - {error}")
                df.at[i, 'status'] = Status.FAILED
                df.at[i, 'error_message'] = error
            
            # Delay between sends
            if success and idx < total:
                delay = random.uniform(2, 5)
                time.sleep(delay)
        
        return df
    
    def print_summary(self, df: pd.DataFrame):
        """Print processing summary"""
        print("\n" + "="*70)
        print("TUFFINGTON AUTOMATION SUMMARY")
        print("="*70)
        
        status_counts = df['status'].value_counts()
        
        print(f"\n📊 Total Firms: {len(df)}")
        print(f"✓  SENT: {status_counts.get(Status.SENT, 0)}")
        print(f"⏳ READY: {status_counts.get(Status.READY, 0)}")
        print(f"❌ FAILED: {status_counts.get(Status.FAILED, 0)}")
        print(f"⏭️  SKIPPED: {status_counts.get(Status.SKIPPED, 0)}")
        
        # Show some failures if any
        failed = df[df['status'] == Status.FAILED]
        if len(failed) > 0:
            print(f"\n🔍 Sample Failures:")
            for _, row in failed.head(3).iterrows():
                print(f"   • {row['firm_name']}: {row['error_message']}")
        
        print("="*70 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Tuffington Automation - Complete RIA Outreach Pipeline"
    )
    
    parser.add_argument('--csv', required=True, help='Path to RIA firms CSV file')
    parser.add_argument('--output', help='Output CSV path (default: overwrites input)')
    parser.add_argument('--process-missions', action='store_true', 
                       help='Process firms to generate mission one-liners')
    parser.add_argument('--send-emails', action='store_true',
                       help='Send emails to ready firms')
    parser.add_argument('--limit', type=int, help='Limit number of firms to process')
    parser.add_argument('--dry-run', action='store_true',
                       help='Dry run mode (no actual emails sent)')
    parser.add_argument('--all', action='store_true',
                       help='Run complete pipeline (process missions + send emails)')
    
    args = parser.parse_args()
    
    # Determine output path
    output_path = args.output if args.output else args.csv
    
    # Initialize automation
    automation = TuffingtonAutomation()
    
    try:
        # Load CSV
        df = automation.load_csv(args.csv)
        
        # Process missions if requested
        if args.process_missions or args.all:
            logger.info("🔄 Starting mission generation...")
            df = automation.process_missions(df, limit=args.limit)
            automation.save_csv(df, output_path)
        
        # Send emails if requested
        if args.send_emails or args.all:
            logger.info("📧 Starting email sending...")
            df = automation.send_emails(df, limit=args.limit, dry_run=args.dry_run)
            automation.save_csv(df, output_path)
        
        # If neither flag set, show help
        if not (args.process_missions or args.send_emails or args.all):
            logger.info("No action specified. Use --process-missions, --send-emails, or --all")
            parser.print_help()
            return
        
        # Print summary
        automation.print_summary(df)
        
        logger.info(f"✅ Complete! Updated CSV saved to: {output_path}")
        
    except KeyboardInterrupt:
        logger.info("\n⚠️  Process interrupted by user")
        logger.info("Progress has been saved. You can resume by running the script again.")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main() 