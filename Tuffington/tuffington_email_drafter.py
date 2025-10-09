#!/usr/bin/env python3
"""
Tuffington Email Drafter - Personalized Outreach Email Generator
Generates emails with fixed structure using company info and GPT-generated missions.
"""

import argparse
import csv
import json
import logging
import os
import random
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime

# OpenAI dependency
try:
    import openai
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False
    print("Error: OpenAI library not installed. Install with: pip install openai")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('tuffington_drafter.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class TuffingtonEmailDrafter:
    """Email drafting assistant for personalized outreach"""
    
    # Three paragraph variants as specified
    PARAGRAPH_VARIANTS = [
        "I guarantee that with {company_name}'s partnership we can address an entirely new set of clients. By combining your strategies with my project TUFFRR, we can manage the equity of college students across the nation. This unique form of capital management would give millions of young investors the confidence to enter the market, creating an unprecedented stream of capital that only {company_name} has the expertise to guide.",
        
        "With {company_name}'s partnership we can redefine capital management for the next generation. TUFFRR is designed to make trading so simple that every college student can participate, turning small contributions into a powerful stream of capital. No other firm is better positioned than {company_name} to guide this wave of new investors with proven strategies.",
        
        "I know that partnering with {company_name} and TUFFRR can unlock an entirely new capital base. Millions of students and young adults, each starting with just a few dollars, can build confidence through simple setups. Together we can mobilize this equity into a powerful force that reshapes how the next generation invests and how capital is managed at scale."
    ]
    
    # Contact details
    CONTACT_INFO = {
        'name': 'Avinash',
        'title': 'second-year studying Computer Science and Mathematics at the University of Illinois Urbana-Champaign',
        'phone': '(408) 460 6775',
        'linkedin': 'https://www.linkedin.com/in/avinash-sri-kumeran-695191203/'
    }
    
    def __init__(self, config_path: str = "tuffington_config.json"):
        """Initialize the email drafter with config"""
        self.config = self._load_config(config_path)
        
        # Set up OpenAI API (supports both old and new versions)
        if HAS_OPENAI and self.config.get('openai_api_key'):
            try:
                # Try new client-based API (openai >= 1.0.0)
                from openai import OpenAI
                self.client = OpenAI(api_key=self.config['openai_api_key'])
                self.use_new_api = True
            except ImportError:
                # Fall back to old API (openai < 1.0.0)
                openai.api_key = self.config['openai_api_key']
                self.client = None
                self.use_new_api = False
        else:
            logger.error("OpenAI API key not found in config")
            sys.exit(1)
    
    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from JSON file"""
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
    
    def load_firms_from_csv(self, csv_path: str, limit: Optional[int] = None) -> List[Dict]:
        """Load firm data from CSV file"""
        firms = []
        try:
            with open(csv_path, 'r', newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader):
                    if limit and i >= limit:
                        break
                    
                    # Extract relevant fields
                    firm = {
                        'name': row.get('Name', '').strip(),
                        'website': row.get('Website', '').strip(),
                        'email': row.get('Email', '').strip(),
                        'city': row.get('City', '').strip(),
                        'state': row.get('State_Province', '').strip(),
                    }
                    
                    # Only add if we have a name
                    if firm['name']:
                        firms.append(firm)
            
            logger.info(f"Loaded {len(firms)} firms from {csv_path}")
            return firms
        
        except Exception as e:
            logger.error(f"Could not load CSV file {csv_path}: {e}")
            sys.exit(1)
    
    def generate_mission_and_keyword(self, company_name: str, website: str = "") -> Tuple[str, str]:
        """Use GPT to generate mission one-liner and keyword from company info"""
        
        prompt = f"""You are analyzing a financial services company for outreach purposes.

Company Name: {company_name}
Website: {website if website else "Not provided"}

Generate TWO things:
1. A mission one-liner: One short sentence (10-15 words maximum) in plain language describing what this company does. No jargon, no dashes, no complex words. Keep it simple and clear.
2. A keyword: 1-3 words that capture the core focus from the mission.

Examples:
- Mission: "helping families save for retirement through personalized investment strategies"
  Keyword: "retirement planning"
  
- Mission: "managing wealth for high net worth individuals with custom portfolios"
  Keyword: "wealth management"

- Mission: "providing simple investment tools for young professionals starting out"
  Keyword: "young investors"

Output ONLY as JSON:
{{"mission": "your mission here", "keyword": "your keyword here"}}"""

        try:
            # Use appropriate API based on version
            if self.use_new_api:
                response = self.client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are a business analyst who writes clear, simple descriptions. No jargon, no marketing speak, just plain language."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=150
                )
                content = response.choices[0].message.content.strip()
            else:
                response = openai.ChatCompletion.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are a business analyst who writes clear, simple descriptions. No jargon, no marketing speak, just plain language."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=150
                )
                content = response.choices[0].message.content.strip()
            
            # Try to extract JSON from response (GPT sometimes adds markdown)
            # Look for JSON between ```json and ``` or just raw JSON
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            # Parse JSON response
            result = json.loads(content)
            mission = result.get('mission', '').strip()
            keyword = result.get('keyword', '').strip()
            
            # Fallback if parsing fails
            if not mission:
                mission = f"providing financial services and investment management"
                keyword = "financial services"
            
            logger.info(f"Generated for {company_name}: mission='{mission}', keyword='{keyword}'")
            return mission, keyword
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse GPT response for {company_name}. Response: {content[:200]}")
            # Fallback mission and keyword
            return "providing financial services and investment management", "financial services"
        except Exception as e:
            logger.warning(f"Failed to generate mission for {company_name}: {e}")
            # Fallback mission and keyword
            return "providing financial services and investment management", "financial services"
    
    def generate_email(self, company_name: str, mission_one_liner: str, keyword: str) -> str:
        """Generate complete email with fixed structure"""
        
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
        
        # Combine all parts with proper spacing
        email = (
            f"Subject: {subject}\n\n"
            f"{greeting}\n\n"
            f"{intro}\n\n"
            f"{variant}\n\n"
            f"{closing}\n\n"
            f"{signoff}"
        )
        
        return email
    
    def draft_email_for_firm(self, firm: Dict) -> Optional[str]:
        """Draft email for a single firm"""
        company_name = firm['name']
        website = firm.get('website', '')
        
        logger.info(f"Drafting email for: {company_name}")
        
        # Generate mission and keyword using GPT
        mission, keyword = self.generate_mission_and_keyword(company_name, website)
        
        # Generate the email
        email = self.generate_email(company_name, mission, keyword)
        
        return email
    
    def draft_emails(self, firms: List[Dict], output_dir: str = "drafts", save_individual: bool = True) -> List[str]:
        """Draft emails for all firms"""
        
        # Create output directory
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        all_emails = []
        
        for i, firm in enumerate(firms, 1):
            try:
                email = self.draft_email_for_firm(firm)
                
                if email:
                    all_emails.append(email)
                    
                    # Save individual email if requested
                    if save_individual:
                        # Create safe filename
                        safe_name = "".join(c if c.isalnum() else "_" for c in firm['name'][:50])
                        filename = output_path / f"{i:03d}_{safe_name}.txt"
                        
                        with open(filename, 'w', encoding='utf-8') as f:
                            f.write(email)
                        
                        logger.info(f"Saved email {i}/{len(firms)}: {filename}")
                
                # Small delay to avoid rate limiting
                if i % 5 == 0:
                    import time
                    time.sleep(1)
            
            except Exception as e:
                logger.error(f"Failed to draft email for {firm['name']}: {e}")
                continue
        
        # Save all emails in one file
        combined_file = output_path / f"all_emails_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(combined_file, 'w', encoding='utf-8') as f:
            f.write("\n\n" + "="*80 + "\n\n".join(all_emails))
        
        logger.info(f"Saved {len(all_emails)} emails to {combined_file}")
        
        return all_emails
    
    def preview_email(self, company_name: str, mission: str = None, keyword: str = None):
        """Preview a single email without saving"""
        
        if mission is None or keyword is None:
            # Generate using GPT
            mission, keyword = self.generate_mission_and_keyword(company_name)
        
        email = self.generate_email(company_name, mission, keyword)
        
        print("\n" + "="*80)
        print("EMAIL PREVIEW")
        print("="*80)
        print(email)
        print("="*80 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Tuffington Email Drafter - Generate personalized outreach emails"
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Preview command - test with a single company
    preview_parser = subparsers.add_parser('preview', help='Preview email for a single company')
    preview_parser.add_argument('--company', required=True, help='Company name')
    preview_parser.add_argument('--mission', help='Optional: provide mission one-liner')
    preview_parser.add_argument('--keyword', help='Optional: provide keyword')
    
    # Draft command - generate emails from CSV
    draft_parser = subparsers.add_parser('draft', help='Draft emails from CSV file')
    draft_parser.add_argument('--csv', required=True, help='Path to CSV file with firm data')
    draft_parser.add_argument('--limit', type=int, help='Limit number of emails to draft')
    draft_parser.add_argument('--output', default='drafts', help='Output directory for drafts')
    draft_parser.add_argument('--no-individual', action='store_true', 
                            help='Do not save individual files (only combined file)')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Initialize drafter
    drafter = TuffingtonEmailDrafter()
    
    try:
        if args.command == 'preview':
            drafter.preview_email(args.company, args.mission, args.keyword)
        
        elif args.command == 'draft':
            # Load firms from CSV
            firms = drafter.load_firms_from_csv(args.csv, args.limit)
            
            # Draft emails
            emails = drafter.draft_emails(
                firms, 
                output_dir=args.output,
                save_individual=not args.no_individual
            )
            
            print(f"\n✅ Successfully drafted {len(emails)} emails!")
            print(f"📁 Output saved to: {args.output}/")
    
    except KeyboardInterrupt:
        logger.info("Operation interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main() 