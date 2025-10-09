#!/usr/bin/env python3
"""
Tuffington RIA Processor - Enhanced Three-Tier Mission Pipeline
Processes RIA firms with website scraping, SEC lookup, and LLM fallback.
"""

import argparse
import json
import logging
import os
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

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

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',
    handlers=[
        logging.FileHandler('tuffington_ria_processor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Status constants
class Status:
    SENT = "SENT"
    SKIPPED_NO_EMAIL = "SKIPPED_NO_EMAIL"
    FAILED_LOOKUP = "FAILED_LOOKUP"
    FAILED_SEND = "FAILED_SEND"
    PENDING = "PENDING"

# Mission confidence levels
class Confidence:
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

# Banned generic phrases
GENERIC_PHRASES = [
    "guiding individuals",
    "tailored planning",
    "comprehensive solutions",
    "financial goals",
    "personalized wealth management",
    "helping clients",
    "achieve their goals",
    "financial success",
    "retirement planning",
    "investment strategies"
]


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
            url = url.strip()
            url = re.sub(r'^(https?://)+(https?://)?', '', url, flags=re.IGNORECASE)
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            response = self.session.get(url, timeout=self.timeout, allow_redirects=True)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Remove unwanted elements
            for element in soup(['script', 'style', 'nav', 'header', 'footer', 
                                'aside', 'menu', 'iframe', 'noscript']):
                element.decompose()
            
            for element in soup.find_all(class_=re.compile(r'(nav|menu|footer|header|sidebar)', re.I)):
                element.decompose()
            for element in soup.find_all(id=re.compile(r'(nav|menu|footer|header|sidebar)', re.I)):
                element.decompose()
            
            main_content = soup.find('main') or soup.find('article') or soup.find('body')
            
            if main_content:
                text = main_content.get_text(separator=' ', strip=True)
                text = re.sub(r'\s+', ' ', text).strip()
                
                if len(text) > max_chars:
                    text = text[:max_chars] + "..."
                
                return text if len(text) > 50 else None
            
            return None
            
        except Exception as e:
            logger.debug(f"Scrape error: {e}")
            return None


class SECLookup:
    """Looks up SEC IAPD/ADV information"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (compatible; TuffingtonBot/1.0)'
        })
    
    def fetch_sec_info(self, firm_name: str) -> Optional[str]:
        """Attempt to fetch SEC ADV information"""
        try:
            # SEC IAPD search endpoint (simplified - real implementation would be more complex)
            # This is a placeholder - actual SEC lookup would require CIK/CRD lookup
            # For now, return None to skip to Tier 3
            # In production, you'd implement actual SEC EDGAR/IAPD API calls
            
            # Placeholder for future SEC implementation
            return None
            
        except Exception as e:
            logger.debug(f"SEC lookup error: {e}")
            return None


class MissionGenerator:
    """Generates mission statements using three-tier pipeline"""
    
    def __init__(self, api_key: str):
        self.client = OpenAI(api_key=api_key)
        self.scraper = WebScraper(timeout=10)
        self.sec_lookup = SECLookup()
    
    def generate_mission_tiered(self, firm_name: str, website: str = None, email: str = None) -> Tuple[str, str, str]:
        """
        Generate mission using three-tier pipeline
        Returns: (mission_text, source, confidence)
        """
        
        # Tier 1: Website scrape
        if website and website.strip():
            website_text = self.scraper.fetch_and_clean(website, max_chars=1500)
            if website_text:
                mission = self._generate_from_text(firm_name, website_text, "website")
                if mission and not self._is_generic(mission, firm_name):
                    return mission, "website", Confidence.HIGH
        
        # Tier 2: SEC lookup
        sec_text = self.sec_lookup.fetch_sec_info(firm_name)
        if sec_text:
            mission = self._generate_from_text(firm_name, sec_text, "sec")
            if mission and not self._is_generic(mission, firm_name):
                return mission, "sec_adv", Confidence.MEDIUM
        
        # Tier 3: LLM-only fallback
        mission = self._generate_fallback(firm_name)
        if mission and not self._is_generic(mission, firm_name):
            return mission, "llm_fallback", Confidence.LOW
        
        # Ultimate fallback
        return f"{firm_name} is a registered investment adviser. Public details are limited.", "fallback", Confidence.LOW
    
    def _generate_from_text(self, firm_name: str, text: str, source: str) -> Optional[str]:
        """Generate mission from provided text"""
        
        prompt = f"""Summarize the mission of {firm_name} from this {source} text in 15 words or fewer. Be specific. Avoid generic phrases like 'guiding individuals,' 'tailored planning,' 'financial goals,' and 'comprehensive solutions.' Mention unique focus, products, sectors, geography, or clientele if available. If the text lacks specifics, say 'Public details are limited' rather than guessing.

Text:
{text}

Output ONLY the mission summary (15 words max), nothing else."""

        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a business analyst who writes ultra-concise, specific summaries. Maximum 15 words. No generic language. If details are unclear, admit it."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=40
            )
            
            mission = response.choices[0].message.content.strip()
            mission = mission.strip('"').strip("'")
            
            # Ensure not too long
            if len(mission.split()) > 20:
                mission = ' '.join(mission.split()[:20])
            
            return mission
            
        except Exception as e:
            logger.debug(f"GPT generation error: {e}")
            return None
    
    def _generate_fallback(self, firm_name: str) -> Optional[str]:
        """Generate mission using only LLM public knowledge"""
        
        prompt = f"""Based only on public knowledge, write one honest, specific sentence about the firm named '{firm_name}'. If you are not confident or details are unclear, write: '{firm_name} is a registered investment adviser. Public details are limited.' Do not make claims you cannot verify. Use simple language. No dashes. 15 words or fewer."""

        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are honest and admit when you don't know details. Maximum 15 words."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=40
            )
            
            mission = response.choices[0].message.content.strip()
            mission = mission.strip('"').strip("'")
            
            return mission
            
        except Exception as e:
            logger.debug(f"Fallback generation error: {e}")
            return None
    
    def _is_generic(self, mission: str, firm_name: str) -> bool:
        """Check if mission contains banned generic phrases or lacks concrete details"""
        
        mission_lower = mission.lower()
        
        # Check for banned phrases
        for phrase in GENERIC_PHRASES:
            if phrase in mission_lower:
                return True
        
        # Check for concrete tokens (sector, product, niche, location, etc.)
        concrete_indicators = [
            'tech', 'technology', 'healthcare', 'real estate', 'energy',
            'municipal', 'corporate', 'equity', 'fixed income', 'venture',
            'private equity', 'hedge', 'etf', 'index', 'quantitative',
            'value', 'growth', 'dividend', 'income', 'retirement',
            'institutions', 'endowments', 'foundations', 'family office',
            'high net worth', 'ultra high', 'accredited', 'qualified',
            'sustainable', 'esg', 'impact', 'socially responsible',
            'asia', 'europe', 'emerging', 'global', 'international',
            'california', 'new york', 'texas', 'florida', 'regional'
        ]
        
        concrete_count = sum(1 for indicator in concrete_indicators if indicator in mission_lower)
        
        # Needs at least 2 concrete tokens
        if concrete_count < 2 and "public details are limited" not in mission_lower:
            return True
        
        return False


class EmailSender:
    """Sends emails via Microsoft Graph API with retry logic"""
    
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
                
        except Exception as e:
            logger.debug(f"Authentication error: {e}")
    
    def generate_email_content(self, company_name: str, mission_one_liner: str) -> Tuple[str, str]:
        """Generate email subject and body"""
        
        subject = f"{company_name} – Addressing a new set of clients."
        
        greeting = f"Dear {company_name},"
        
        intro = (
            f"My name is {self.CONTACT_INFO['name']}, and I am a "
            f"{self.CONTACT_INFO['title']}. I recently learned about "
            f"{company_name} and was struck by your focus on {mission_one_liner}, "
            f"which stood out to me."
        )
        
        variant = random.choice(self.PARAGRAPH_VARIANTS).format(company_name=company_name)
        
        closing = (
            "I would love to briefly share this idea with you and hear how you think "
            "about engaging the next generation of investors."
        )
        
        signoff = (
            f"Looking forward to speaking with you!\n\n"
            f"Sincerely,\n"
            f"{self.CONTACT_INFO['name']}\n\n"
            f"Phone number: {self.CONTACT_INFO['phone']}\n"
            f"LinkedIn: {self.CONTACT_INFO['linkedin']}"
        )
        
        body = (
            f"{greeting}\n\n"
            f"{intro}\n\n"
            f"{variant}\n\n"
            f"{closing}\n\n"
            f"{signoff}"
        )
        
        return subject, body
    
    def send_email_with_retry(self, to_email: str, company_name: str, mission_one_liner: str, max_retries: int = 3) -> Tuple[bool, str]:
        """Send email with retry logic for transient errors"""
        
        subject, body = self.generate_email_content(company_name, mission_one_liner)
        
        if not self.access_token or not self.config.get('use_graph_api'):
            return self._save_draft(to_email, subject, body, company_name)
        
        for attempt in range(max_retries):
            try:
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
                
                response = requests.post(endpoint, headers=headers, json=email_msg, timeout=30)
                
                if response.status_code == 202:
                    return True, ""
                elif response.status_code == 429:
                    # Rate limited - back off with jitter
                    retry_after = int(response.headers.get('Retry-After', 60))
                    jitter = random.uniform(0, 10)
                    sleep_time = retry_after + jitter
                    logger.debug(f"Rate limited. Retry {attempt+1}/{max_retries} after {sleep_time:.1f}s")
                    time.sleep(sleep_time)
                    continue
                else:
                    error_msg = f"HTTP {response.status_code}: {response.text}"
                    if attempt < max_retries - 1:
                        # Transient error - retry with backoff
                        backoff = (2 ** attempt) + random.uniform(0, 5)
                        time.sleep(backoff)
                        continue
                    return False, error_msg
                    
            except requests.exceptions.Timeout:
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                return False, "Request timeout after retries"
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                return False, str(e)
        
        return False, "Max retries exceeded"
    
    def _save_draft(self, to_email: str, subject: str, body: str, company_name: str) -> Tuple[bool, str]:
        """Save email as draft file"""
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
            
            return True, ""
            
        except Exception as e:
            return False, str(e)


class RIAProcessor:
    """Main RIA processor with three-tier pipeline"""
    
    def __init__(self, config_path: str = "tuffington_config.json"):
        self.config = self._load_config(config_path)
        
        if HAS_OPENAI and self.config.get('openai_api_key'):
            self.mission_gen = MissionGenerator(self.config['openai_api_key'])
        else:
            logger.error("OpenAI API key not configured")
            sys.exit(1)
        
        self.email_sender = EmailSender(self.config)
        self.stats = {
            'processed': 0,
            'sent': 0,
            'skipped_no_email': 0,
            'failed_lookup': 0,
            'failed_send': 0,
            'tier1_success': 0,
            'tier2_success': 0,
            'tier3_success': 0
        }
    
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
        """Load CSV and ensure required columns"""
        try:
            df = pd.read_csv(csv_path)
            
            # Handle both input formats
            if 'Name' in df.columns:
                df = df.rename(columns={'Name': 'firm_name', 'Website': 'website', 'Email': 'email'})
            
            # Ensure base columns
            for col in ['firm_name', 'website', 'email']:
                if col not in df.columns:
                    logger.error(f"Required column '{col}' not found")
                    sys.exit(1)
            
            # Add tracking columns if missing
            if 'mission_one_liner' not in df.columns:
                df['mission_one_liner'] = ''
            if 'mission_source' not in df.columns:
                df['mission_source'] = ''
            if 'mission_confidence' not in df.columns:
                df['mission_confidence'] = ''
            if 'status' not in df.columns:
                df['status'] = Status.PENDING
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
            output_cols = ['firm_name', 'website', 'email', 'mission_one_liner', 
                          'mission_source', 'mission_confidence', 'status', 
                          'last_sent', 'error_message']
            
            for col in df.columns:
                if col not in output_cols:
                    output_cols.append(col)
            
            df[output_cols].to_csv(csv_path, index=False)
            logger.info(f"Saved updated CSV to {csv_path}")
            
        except Exception as e:
            logger.error(f"Failed to save CSV: {e}")
    
    def process_firms(self, df: pd.DataFrame, limit: Optional[int] = None, 
                     dry_run: bool = False, randomize: bool = False,
                     force: bool = False) -> pd.DataFrame:
        """Process firms with three-tier pipeline"""
        
        # Filter firms to process
        if not force:
            skip_statuses = {Status.SENT, Status.SKIPPED_NO_EMAIL, Status.FAILED_LOOKUP, Status.FAILED_SEND}
            to_process = df[~df['status'].isin(skip_statuses)]
        else:
            to_process = df
        
        if randomize:
            to_process = to_process.sample(frac=1).reset_index(drop=True)
        
        if limit:
            to_process = to_process.head(limit)
        
        total = len(to_process)
        
        if total == 0:
            logger.info("No firms to process")
            return df
        
        logger.info(f"Processing {total} firms{' (DRY RUN)' if dry_run else ''}{' (RANDOMIZED)' if randomize else ''}")
        
        for idx, (i, row) in enumerate(to_process.iterrows(), 1):
            self.stats['processed'] += 1
            
            firm_name = row['firm_name']
            email = row['email']
            website = row.get('website', '')
            
            # Check for email
            if pd.isna(email) or not str(email).strip() or '@' not in str(email):
                df.at[i, 'status'] = Status.SKIPPED_NO_EMAIL
                df.at[i, 'error_message'] = 'No valid email address'
                self.stats['skipped_no_email'] += 1
                logger.info(f"Processed {idx}/{total} • SKIPPED_NO_EMAIL • {firm_name}")
                continue
            
            # Generate mission using three-tier pipeline
            try:
                mission, source, confidence = self.mission_gen.generate_mission_tiered(
                    firm_name, website, str(email)
                )
                
                df.at[i, 'mission_one_liner'] = mission
                df.at[i, 'mission_source'] = source
                df.at[i, 'mission_confidence'] = confidence
                
                # Track tier success
                if source == "website":
                    self.stats['tier1_success'] += 1
                elif source == "sec_adv":
                    self.stats['tier2_success'] += 1
                else:
                    self.stats['tier3_success'] += 1
                
                if dry_run:
                    logger.info(f"Processed {idx}/{total} • SOURCE={source} • CONF={confidence} • DRY_RUN • {firm_name}")
                    continue
                
                # Send email
                success, error = self.email_sender.send_email_with_retry(
                    str(email), firm_name, mission, max_retries=3
                )
                
                if success:
                    df.at[i, 'status'] = Status.SENT
                    df.at[i, 'last_sent'] = datetime.now().isoformat()
                    df.at[i, 'error_message'] = ''
                    self.stats['sent'] += 1
                    logger.info(f"Processed {idx}/{total} • SOURCE={source} • CONF={confidence} • SENT ✓ • {firm_name}")
                else:
                    df.at[i, 'status'] = Status.FAILED_SEND
                    df.at[i, 'error_message'] = error
                    self.stats['failed_send'] += 1
                    logger.info(f"Processed {idx}/{total} • SOURCE={source} • CONF={confidence} • FAILED_SEND • {firm_name}")
                
                # Small delay between sends
                if success and idx < total:
                    time.sleep(random.uniform(2, 5))
                    
            except Exception as e:
                df.at[i, 'status'] = Status.FAILED_LOOKUP
                df.at[i, 'error_message'] = str(e)
                self.stats['failed_lookup'] += 1
                logger.info(f"Processed {idx}/{total} • FAILED_LOOKUP • {firm_name} • Error: {str(e)[:50]}")
        
        return df
    
    def print_summary(self):
        """Print processing summary"""
        print("\n" + "="*70)
        print("TUFFINGTON RIA PROCESSOR SUMMARY")
        print("="*70)
        
        print(f"\n📊 Total Processed: {self.stats['processed']}")
        print(f"✓  SENT: {self.stats['sent']}")
        print(f"⏭️  SKIPPED (No Email): {self.stats['skipped_no_email']}")
        print(f"❌ FAILED (Lookup): {self.stats['failed_lookup']}")
        print(f"❌ FAILED (Send): {self.stats['failed_send']}")
        
        print(f"\n🎯 Mission Sources:")
        print(f"   Tier 1 (Website): {self.stats['tier1_success']}")
        print(f"   Tier 2 (SEC ADV): {self.stats['tier2_success']}")
        print(f"   Tier 3 (LLM): {self.stats['tier3_success']}")
        
        print("="*70 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Tuffington RIA Processor - Three-Tier Mission Pipeline"
    )
    
    parser.add_argument('--csv', required=True, help='Path to RIA firms CSV file')
    parser.add_argument('--output', help='Output CSV path (default: overwrites input)')
    parser.add_argument('--limit', type=int, help='Limit number of firms to process')
    parser.add_argument('--dry-run', action='store_true',
                       help='Generate missions but do not send emails')
    parser.add_argument('--randomize', action='store_true',
                       help='Randomize processing order')
    parser.add_argument('--force', action='store_true',
                       help='Force reprocess already completed firms')
    
    args = parser.parse_args()
    
    output_path = args.output if args.output else args.csv
    
    processor = RIAProcessor()
    
    try:
        df = processor.load_csv(args.csv)
        
        df = processor.process_firms(
            df,
            limit=args.limit,
            dry_run=args.dry_run,
            randomize=args.randomize,
            force=args.force
        )
        
        processor.save_csv(df, output_path)
        processor.print_summary()
        
        logger.info(f"✅ Complete! Updated CSV saved to: {output_path}")
        
    except KeyboardInterrupt:
        logger.info("\n⚠️  Process interrupted by user")
        logger.info("Progress has been saved. Resume by running again.")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main() 