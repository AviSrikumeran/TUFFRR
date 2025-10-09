#!/usr/bin/env python3
"""
Tuffington Enrichment Pipeline
Google Custom Search + Contact Extraction + Mission Generation
"""

import argparse
import hashlib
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
from urllib.parse import urljoin, urlparse, quote_plus
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests
from bs4 import BeautifulSoup

# OpenAI
try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',
    handlers=[
        logging.FileHandler('tuffington_enricher.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Status constants
class Status:
    READY = "READY"
    ENRICHED = "ENRICHED"
    NEEDS_MANUAL = "NEEDS_MANUAL_FORM"
    SKIPPED_NO_EMAIL = "SKIPPED_NO_EMAIL"
    FAILED_ENRICH = "FAILED_ENRICH"
    SENT = "SENT"

# Aggregator domains to exclude
AGGREGATOR_DOMAINS = {
    'zoominfo.com', 'rocketreach.co', 'yelp.com', 'facebook.com', 
    'linkedin.com', 'twitter.com', 'x.com', 'instagram.com',
    'bloomberg.com', 'crunchbase.com', 'glassdoor.com'
}

class KeyRotator:
    """Manages Google Custom Search API key rotation with daily limits"""
    
    def __init__(self, keys_file: str = "gsearch_keys.json", 
                 state_file: str = "key_usage_state.json", daily_limit: int = 90):
        self.keys_file = keys_file
        self.state_file = state_file
        self.daily_limit = daily_limit
        self.keys = self._load_keys()
        self.state = self._load_state()
        self.current_index = 0
        
    def _load_keys(self) -> List[Dict]:
        """Load API keys from JSON"""
        try:
            with open(self.keys_file, 'r') as f:
                keys = json.load(f)
            logger.info(f"Loaded {len(keys)} Google API keys")
            return keys
        except Exception as e:
            logger.error(f"Failed to load keys: {e}")
            sys.exit(1)
    
    def _load_state(self) -> Dict:
        """Load key usage state"""
        today = datetime.now().strftime('%Y-%m-%d')
        
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, 'r') as f:
                    state = json.load(f)
                
                # Reset if different date
                if state.get('date') != today:
                    state = {'date': today, 'usage': {}}
                    self._save_state(state)
                
                return state
            except:
                pass
        
        # Default state
        state = {'date': today, 'usage': {}}
        self._save_state(state)
        return state
    
    def _save_state(self, state: Dict = None):
        """Save key usage state"""
        if state is None:
            state = self.state
        
        try:
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            logger.debug(f"Failed to save state: {e}")
    
    def get_available_key(self) -> Optional[Dict]:
        """Get next available key under daily limit"""
        attempts = 0
        
        while attempts < len(self.keys):
            key = self.keys[self.current_index]
            key_name = key['name']
            used = self.state['usage'].get(key_name, 0)
            
            if used < self.daily_limit:
                return key
            
            # Try next key
            self.current_index = (self.current_index + 1) % len(self.keys)
            attempts += 1
        
        # All keys exhausted
        return None
    
    def record_usage(self, key_name: str):
        """Record a search query for this key"""
        self.state['usage'][key_name] = self.state['usage'].get(key_name, 0) + 1
        self._save_state()
    
    def mark_exhausted(self, key_name: str):
        """Mark key as exhausted for today"""
        self.state['usage'][key_name] = self.daily_limit
        self._save_state()
    
    def get_usage_summary(self) -> str:
        """Get usage summary for all keys"""
        summary = []
        for key in self.keys:
            used = self.state['usage'].get(key['name'], 0)
            summary.append(f"{key['name']}: {used}/{self.daily_limit}")
        return " | ".join(summary)


class SearchCache:
    """Caches Google Search results"""
    
    def __init__(self, cache_dir: str = "cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
    
    def _slugify(self, text: str) -> str:
        """Create safe filename from firm name"""
        text = text.lower()
        text = re.sub(r'[^\w\s-]', '', text)
        text = re.sub(r'[-\s]+', '-', text)
        return text[:100]
    
    def get(self, firm_name: str) -> Optional[Dict]:
        """Get cached search result"""
        slug = self._slugify(firm_name)
        cache_file = self.cache_dir / f"{slug}.json"
        
        if cache_file.exists():
            try:
                with open(cache_file, 'r') as f:
                    return json.load(f)
            except:
                pass
        return None
    
    def set(self, firm_name: str, data: Dict):
        """Cache search result"""
        slug = self._slugify(firm_name)
        cache_file = self.cache_dir / f"{slug}.json"
        
        try:
            with open(cache_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.debug(f"Cache write failed: {e}")


class GoogleSearcher:
    """Google Custom Search API client"""
    
    def __init__(self, key_rotator: KeyRotator, cache: SearchCache):
        self.key_rotator = key_rotator
        self.cache = cache
        self.session = requests.Session()
    
    def search(self, firm_name: str) -> Optional[str]:
        """Search for firm's official website"""
        
        # Check cache first
        cached = self.cache.get(firm_name)
        if cached:
            logger.debug(f"Cache hit for {firm_name}")
            return cached.get('website')
        
        # Try multiple queries
        queries = [
            f"{firm_name} about us",
            f"{firm_name} investment advisor contact",
            f"{firm_name} ria"
        ]
        
        for query in queries:
            key = self.key_rotator.get_available_key()
            if not key:
                logger.warning("All API keys exhausted")
                return None
            
            try:
                url = (
                    f"https://www.googleapis.com/customsearch/v1"
                    f"?q={quote_plus(query)}"
                    f"&cx={key['cx']}"
                    f"&key={key['api_key']}"
                )
                
                response = self.session.get(url, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    self.key_rotator.record_usage(key['name'])
                    
                    # Extract official website
                    website = self._extract_official_site(data, firm_name)
                    
                    if website:
                        # Cache result
                        self.cache.set(firm_name, {
                            'website': website,
                            'query': query,
                            'timestamp': datetime.now().isoformat()
                        })
                        return website
                
                elif response.status_code in [403, 429]:
                    # Quota exceeded
                    self.key_rotator.mark_exhausted(key['name'])
                    logger.debug(f"Key {key['name']} exhausted")
                    continue
                
            except Exception as e:
                logger.debug(f"Search error: {e}")
                continue
            
            time.sleep(0.5)  # Be nice to API
        
        return None
    
    def _extract_official_site(self, data: Dict, firm_name: str) -> Optional[str]:
        """Extract official website from search results"""
        items = data.get('items', [])
        
        for item in items:
            link = item.get('link', '')
            domain = urlparse(link).netloc.lower()
            
            # Skip aggregators
            if any(agg in domain for agg in AGGREGATOR_DOMAINS):
                continue
            
            # Looks official
            if link:
                return link
        
        # Fallback: use first result even if aggregator
        if items:
            return items[0].get('link')
        
        return None


class ContactExtractor:
    """Extracts contact information from websites with three-pass email extraction"""
    
    PRIORITY_PAGES = ['/contact', '/about', '/team', '/people', '/leadership', '']
    
    # Strict email regex (visible text only)
    EMAIL_REGEX = re.compile(
        r'(?i)\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b'
    )
    
    # Phone regex
    PHONE_REGEX = re.compile(
        r'(?i)\b(?:\+?1[\s\-\.]?)?(?:\(?\d{3}\)?[\s\-\.]?)\d{3}[\s\-\.]?\d{4}\b'
    )
    
    # Email provider whitelist (external emails accepted if from these providers)
    WHITELISTED_PROVIDERS = {
        'gmail.com', 'googlemail.com', 'outlook.com', 'hotmail.com',
        'live.com', 'proton.me', 'protonmail.com', 'yahoo.com',
        'icloud.com', 'me.com', 'aol.com'
    }
    
    # Vendor/aggregator domains to penalize
    VENDOR_DOMAINS = {
        'facebook.com', 'linkedin.com', 'twitter.com', 'x.com',
        'zoominfo.com', 'rocketreach.co', 'salesforce.com',
        'hubspot.com', 'mailchimp.com', 'constantcontact.com'
    }
    
    # Excluded role prefixes (not valid contact points)
    EXCLUDED_ROLES = {
        'bd', 'careers', 'jobs', 'hr', 'unsubscribe', 'noreply',
        'no-reply', 'donotreply', 'mailer-daemon', 'postmaster'
    }
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (compatible; TuffingtonBot/1.0)'
        })
        self.robots_cache = {}
        self.max_pages = 6
        self.max_redirects = 3
    
    def extract_from_site(self, base_url: str) -> Dict:
        """Extract contacts from priority pages with early stopping"""
        domain = urlparse(base_url).netloc
        
        result = {
            'emails_found': [],  # List of (email, page, method, score) tuples
            'phone': None,
            'contact_form_url': None,
            'about_text': '',
            'extraction_log': []
        }
        
        pages_visited = 0
        
        for path in self.PRIORITY_PAGES:
            if pages_visited >= self.max_pages:
                break
            
            # Stop early if we found usable emails
            if len(result['emails_found']) > 0:
                logger.debug(f"Early stop: found {len(result['emails_found'])} emails")
                break
            
            if not self._can_fetch(base_url, path):
                continue
            
            url = urljoin(base_url, path)
            
            try:
                response = self.session.get(
                    url,
                    timeout=10,
                    allow_redirects=True,
                    max_redirects=self.max_redirects
                )
                
                if response.status_code == 200:
                    pages_visited += 1
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # THREE-PASS EMAIL EXTRACTION
                    page_type = self._get_page_type(path)
                    
                    # Pass 1: mailto links
                    mailto_emails = self._extract_mailto(soup, url, page_type)
                    if mailto_emails:
                        result['emails_found'].extend(mailto_emails)
                        result['extraction_log'].append(f"FOUND_MAILTO:{len(mailto_emails)}:{path}")
                    
                    # Pass 2: plain text regex
                    regex_emails = self._extract_regex(soup, url, page_type)
                    if regex_emails:
                        result['emails_found'].extend(regex_emails)
                        result['extraction_log'].append(f"FOUND_REGEX:{len(regex_emails)}:{path}")
                    
                    # Pass 3: de-obfuscation
                    deobf_emails = self._extract_deobfuscated(soup, url, page_type)
                    if deobf_emails:
                        result['emails_found'].extend(deobf_emails)
                        result['extraction_log'].append(f"DEOBFUSCATED:{len(deobf_emails)}:{path}")
                    
                    # Extract phone
                    if not result['phone']:
                        result['phone'] = self._extract_phone(soup)
                    
                    # Extract form
                    if not result['contact_form_url']:
                        form_url = self._extract_form(soup, url)
                        if form_url:
                            result['contact_form_url'] = form_url
                            result['extraction_log'].append(f"FORM_FOUND:{path}")
                    
                    # Get about text (for mission generation)
                    if path in ['/about', '/contact', '']:
                        text = self._extract_clean_text(soup)
                        if len(text) > len(result['about_text']):
                            result['about_text'] = text[:1500]
                
            except Exception as e:
                logger.debug(f"Extract error {url}: {e}")
            
            # Delay between requests (1-3s jitter)
            time.sleep(random.uniform(1.0, 3.0))
        
        if not result['emails_found'] and not result['contact_form_url']:
            result['extraction_log'].append("NONE")
        
        return result
    
    def _get_page_type(self, path: str) -> str:
        """Determine page type for scoring"""
        path = path.lower()
        if 'contact' in path:
            return 'contact'
        elif 'team' in path or 'people' in path or 'leadership' in path:
            return 'team'
        elif 'about' in path:
            return 'about'
        else:
            return 'homepage'
    
    def _extract_mailto(self, soup: BeautifulSoup, page_url: str, page_type: str) -> List[Tuple]:
        """Pass 1: Extract emails from mailto: links"""
        emails = []
        
        for link in soup.find_all('a', href=re.compile(r'^mailto:', re.I)):
            try:
                href = link['href']
                
                # Remove mailto: prefix
                email = href[7:] if href.lower().startswith('mailto:') else href
                
                # Strip query parameters (?subject=, ?body=)
                email = email.split('?')[0].split('&')[0]
                
                # Decode percent-encoding
                from urllib.parse import unquote
                email = unquote(email)
                
                # Normalize
                email = email.strip().lower()
                
                # Validate
                if self._is_valid_email(email):
                    score = self._calculate_score(email, page_type)
                    emails.append((email, page_url, 'mailto', score))
            except Exception as e:
                logger.debug(f"mailto parse error: {e}")
        
        return emails
    
    def _extract_regex(self, soup: BeautifulSoup, page_url: str, page_type: str) -> List[Tuple]:
        """Pass 2: Extract emails from visible text with strict regex"""
        emails = []
        
        # Get only visible text (no script, style, etc.)
        visible_text = self._get_visible_text(soup)
        
        # Apply regex
        for match in self.EMAIL_REGEX.finditer(visible_text):
            email = match.group(0).strip().lower()
            
            if self._is_valid_email(email):
                score = self._calculate_score(email, page_type)
                emails.append((email, page_url, 'regex', score))
        
        return emails
    
    def _extract_deobfuscated(self, soup: BeautifulSoup, page_url: str, page_type: str) -> List[Tuple]:
        """Pass 3: De-obfuscate and extract emails"""
        emails = []
        
        # Get visible text
        visible_text = self._get_visible_text(soup)
        
        # De-obfuscation patterns
        # Replace [at], (at), {at}, " at " with @
        deobf_text = re.sub(
            r'\s*\[?\s*at\s*\]?\s*|\s*\(\s*at\s*\)\s*|\s*\{\s*at\s*\}\s*|\s+at\s+',
            '@',
            visible_text,
            flags=re.IGNORECASE
        )
        
        # Replace [dot], (dot), {dot}, " dot " with .
        deobf_text = re.sub(
            r'\s*\[?\s*dot\s*\]?\s*|\s*\(\s*dot\s*\)\s*|\s*\{\s*dot\s*\}\s*|\s+dot\s+',
            '.',
            deobf_text,
            flags=re.IGNORECASE
        )
        
        # Now apply email regex on de-obfuscated text
        for match in self.EMAIL_REGEX.finditer(deobf_text):
            email = match.group(0).strip().lower()
            
            if self._is_valid_email(email):
                score = self._calculate_score(email, page_type)
                emails.append((email, page_url, 'deobfuscated', score))
        
        return emails
    
    def _get_visible_text(self, soup: BeautifulSoup) -> str:
        """Get only visible text (exclude script, style, nav, etc.)"""
        # Remove non-visible elements
        for element in soup(['script', 'style', 'nav', 'header', 'footer', 'aside', 'menu', 'noscript']):
            element.decompose()
        
        return soup.get_text(separator=' ', strip=True)
    
    def _calculate_score(self, email: str, page_type: str) -> int:
        """Calculate email score based on page location and email type"""
        score = 0
        
        local_part = email.split('@')[0].lower()
        domain_part = email.split('@')[1].lower()
        
        # Page location scoring
        if page_type == 'contact':
            score += 4
        elif page_type == 'team':
            score += 3
        elif page_type == 'about':
            score += 2
        elif page_type == 'homepage':
            score += 1
        
        # Email type scoring
        # Person name indicators (john, j.smith, jsmith, firstname.lastname)
        if re.match(r'^[a-z]+\.[a-z]+$', local_part) or \
           re.match(r'^[a-z]\.[a-z]+$', local_part) or \
           (len(local_part) > 2 and local_part.isalpha() and '.' not in local_part):
            score += 5  # Likely person name
        
        # Role emails (but not excluded ones)
        elif any(role in local_part for role in ['advisor', 'advisors', 'team', 'contact']):
            if not any(excl in local_part for excl in self.EXCLUDED_ROLES):
                score += 3
        
        # Generic emails
        elif local_part in ['info', 'hello', 'contact', 'mail', 'admin']:
            score += 1
        
        # Vendor/social domain penalty
        if any(vendor in domain_part for vendor in self.VENDOR_DOMAINS):
            score -= 3
        
        return score
    
    def _is_valid_email(self, email: str) -> bool:
        """Validate email address"""
        # Basic structure
        if not email or '@' not in email or '.' not in email:
            return False
        
        # Must have exactly one @
        if email.count('@') != 1:
            return False
        
        # Split and check
        parts = email.split('@')
        local, domain = parts[0], parts[1]
        
        # Validate local part
        if len(local) < 1 or len(domain) < 3:
            return False
        
        # Reject test/example domains
        if domain.lower() in ['example.com', 'example.org', 'localhost', 'test.com', 'domain.com']:
            return False
        
        # Reject excluded roles
        if any(excl in local.lower() for excl in self.EXCLUDED_ROLES):
            return False
        
        # Reject obvious garbage patterns
        if local.lower() in ['someone', 'user', 'name', 'email', 'address']:
            return False
        
        return True
    
    def validate_and_rank(self, emails_found: List[Tuple], site_domain: str) -> Tuple[Optional[str], List[str]]:
        """Validate, deduplicate, rank emails and select primary"""
        
        if not emails_found:
            return None, []
        
        # Deduplicate (keep highest score for each email)
        email_map = {}
        for email, page_url, method, score in emails_found:
            if email not in email_map or score > email_map[email]['score']:
                email_map[email] = {
                    'email': email,
                    'score': score,
                    'page_url': page_url,
                    'method': method
                }
        
        # Get registrable domain from site
        site_registrable = self._get_registrable_domain(site_domain)
        
        # Filter and validate
        valid_emails = []
        for data in email_map.values():
            email = data['email']
            email_domain = email.split('@')[1].lower()
            email_registrable = self._get_registrable_domain(email_domain)
            
            # Check domain matching
            if email_registrable == site_registrable:
                # Matches site domain - keep
                valid_emails.append(data)
            elif email_domain in self.WHITELISTED_PROVIDERS:
                # Whitelisted provider - keep
                valid_emails.append(data)
            else:
                # External domain not on whitelist - skip
                logger.debug(f"Rejected {email}: domain mismatch")
                continue
        
        if not valid_emails:
            return None, []
        
        # Sort by score (descending)
        valid_emails.sort(key=lambda x: x['score'], reverse=True)
        
        # Select primary (highest score)
        primary = valid_emails[0]['email']
        
        # Alternates (rest)
        alternates = [e['email'] for e in valid_emails[1:]]
        
        return primary, alternates
    
    def _get_registrable_domain(self, domain: str) -> str:
        """Get registrable domain (e.g., example.com from www.example.com)"""
        parts = domain.lower().split('.')
        if len(parts) >= 2:
            return '.'.join(parts[-2:])
        return domain.lower()
    
    def _extract_phone(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract first phone number"""
        text = self._get_visible_text(soup)
        match = self.PHONE_REGEX.search(text)
        if match:
            return match.group(0).strip()
        return None
    
    def _extract_form(self, soup: BeautifulSoup, page_url: str) -> Optional[str]:
        """Extract contact form URL"""
        # Look for forms with email/contact fields
        for form in soup.find_all('form'):
            inputs = form.find_all('input')
            for inp in inputs:
                input_type = inp.get('type', '').lower()
                input_name = inp.get('name', '').lower()
                if input_type == 'email' or 'email' in input_name or 'contact' in input_name:
                    return page_url
        
        # Look for buttons/links with contact-related text
        for link in soup.find_all(['a', 'button']):
            text = link.get_text().lower()
            if any(kw in text for kw in ['contact', 'inquiry', 'message', 'reach us', 'get in touch']):
                href = link.get('href', '')
                if href and not href.startswith('#'):
                    return urljoin(page_url, href)
        
        return None
    
    def _extract_clean_text(self, soup: BeautifulSoup) -> str:
        """Extract clean body text for mission generation"""
        # Remove unwanted elements
        for element in soup(['script', 'style', 'nav', 'header', 'footer', 'aside', 'menu', 'noscript']):
            element.decompose()
        
        text = soup.get_text(separator=' ', strip=True)
        text = re.sub(r'\s+', ' ', text).strip()
        return text
    
    def _can_fetch(self, base_url: str, path: str) -> bool:
        """Check robots.txt"""
        domain = urlparse(base_url).netloc
        
        if domain not in self.robots_cache:
            robots_url = urljoin(base_url, '/robots.txt')
            try:
                rp = RobotFileParser()
                rp.set_url(robots_url)
                rp.read()
                self.robots_cache[domain] = rp
            except:
                self.robots_cache[domain] = None
        
        rp = self.robots_cache[domain]
        if rp:
            full_url = urljoin(base_url, path)
            return rp.can_fetch('*', full_url)
        
        return True


class MissionGenerator:
    """GPT-powered mission generator"""
    
    def __init__(self, api_key: str):
        self.client = OpenAI(api_key=api_key)
    
    def generate(self, firm_name: str, website_text: str) -> Tuple[str, str]:
        """Generate mission from website text"""
        
        if not website_text or len(website_text) < 50:
            return f"{firm_name} is a registered investment adviser. Public details are limited.", "low"
        
        prompt = f"""Summarize the mission of {firm_name} from this website text in 15 words or fewer. Be specific; avoid generic phrases like 'guiding individuals,' 'tailored planning,' 'comprehensive solutions,' or 'financial goals.' If details are thin, return 'Public details are limited.' Use simple words. No dashes.

Text:
{website_text}

Output ONLY the mission (15 words max)."""

        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You write ultra-concise, specific summaries. Max 15 words. No generic phrases."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=40
            )
            
            mission = response.choices[0].message.content.strip().strip('"').strip("'")
            
            # Determine confidence
            if "public details are limited" in mission.lower():
                confidence = "low"
            elif len(mission.split()) > 15:
                confidence = "medium"
            else:
                confidence = "high"
            
            return mission, confidence
            
        except Exception as e:
            logger.debug(f"GPT error: {e}")
            return f"{firm_name} is a registered investment adviser. Public details are limited.", "low"


class RIAEnricher:
    """Main enrichment pipeline"""
    
    def __init__(self, config_path: str = "tuffington_config.json"):
        self.config = self._load_config(config_path)
        self.key_rotator = KeyRotator()
        self.cache = SearchCache()
        self.searcher = GoogleSearcher(self.key_rotator, self.cache)
        self.contact_extractor = ContactExtractor()
        
        if HAS_OPENAI and self.config.get('openai_api_key'):
            self.mission_gen = MissionGenerator(self.config['openai_api_key'])
        else:
            self.mission_gen = None
        
        self.stats = {
            'processed': 0,
            'enriched': 0,
            'needs_manual': 0,
            'skipped': 0,
            'failed': 0,
            'quota_exhausted': False
        }
    
    def _load_config(self, config_path: str) -> Dict:
        """Load config"""
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {}
    
    def load_csv(self, csv_path: str) -> pd.DataFrame:
        """Load and prepare CSV"""
        df = pd.read_csv(csv_path)
        
        # Normalize column names
        if 'Name' in df.columns:
            df = df.rename(columns={'Name': 'firm_name', 'Website': 'website', 'Email': 'email'})
        
        # Add tracking columns
        for col in ['email_primary', 'emails_alt', 'contact_form_url', 'phone',
                   'mission_one_liner', 'mission_source', 'mission_confidence',
                   'status', 'last_checked', 'error_message', 'extraction_log']:
            if col not in df.columns:
                df[col] = ''
        
        # Set default status (empty = needs processing)
        df['status'] = df['status'].fillna('')
        df.loc[df['status'].isna(), 'status'] = ''
        
        logger.info(f"Loaded {len(df)} firms from {csv_path}")
        return df
    
    def save_csv(self, df: pd.DataFrame, csv_path: str):
        """Save CSV"""
        df.to_csv(csv_path, index=False)
        logger.info(f"Saved to {csv_path}")
    
    def enrich_firm(self, row: pd.Series, dry_run: bool = False) -> Dict:
        """Enrich a single firm"""
        firm_name = row['firm_name']
        existing_website = row.get('website', '')
        
        # Handle NaN/None values
        if pd.isna(existing_website):
            existing_website = ''
        else:
            existing_website = str(existing_website).strip()
        
        result = {
            'website': existing_website,
            'email_primary': '',
            'emails_alt': '',
            'contact_form_url': '',
            'phone': '',
            'mission_one_liner': '',
            'mission_source': '',
            'mission_confidence': '',
            'status': Status.READY,
            'last_checked': datetime.now().isoformat(),
            'error_message': '',
            'extraction_log': ''
        }
        
        try:
            # Search for website if missing
            if not existing_website or existing_website == '':
                website = self.searcher.search(firm_name)
                if not website:
                    result['status'] = Status.FAILED_ENRICH
                    result['error_message'] = 'Website not found'
                    return result
                result['website'] = website
            else:
                result['website'] = existing_website
            
            if dry_run:
                return result
            
            # Extract contacts
            contacts = self.contact_extractor.extract_from_site(result['website'])
            
            # Validate and rank emails
            primary, alternates = self.contact_extractor.validate_and_rank(
                contacts['emails_found'], 
                urlparse(result['website']).netloc
            )
            result['email_primary'] = primary or ''
            result['emails_alt'] = ';'.join(alternates)
            result['contact_form_url'] = contacts.get('contact_form_url', '')
            result['phone'] = contacts.get('phone', '')
            result['extraction_log'] = ' | '.join(contacts.get('extraction_log', []))
            
            # Generate mission (always, even if no email found)
            if self.mission_gen and contacts.get('about_text'):
                mission, confidence = self.mission_gen.generate(firm_name, contacts['about_text'])
                result['mission_one_liner'] = mission
                result['mission_source'] = 'website'
                result['mission_confidence'] = confidence
            
            # Set status based on contacts found
            if result['email_primary']:
                result['status'] = Status.READY  # Ready to send emails
            elif result['contact_form_url']:
                result['status'] = Status.NEEDS_MANUAL  # Has form, needs manual follow-up
            else:
                result['status'] = Status.SKIPPED_NO_EMAIL  # No contact method found
            
        except Exception as e:
            result['status'] = Status.FAILED_ENRICH
            result['error_message'] = str(e)[:200]
        
        return result
    
    def process(self, df: pd.DataFrame, limit: Optional[int] = None,
               only_missing: bool = False, recheck: bool = False,
               randomize: bool = False, dry_run: bool = False) -> pd.DataFrame:
        """Process firms"""
        
        # Filter firms to process
        if not recheck:
            skip_statuses = {Status.READY, Status.NEEDS_MANUAL, Status.SKIPPED_NO_EMAIL, Status.FAILED_ENRICH, Status.SENT}
            to_process = df[~df['status'].isin(skip_statuses)]
        else:
            to_process = df
        
        if only_missing:
            to_process = to_process[
                (to_process['website'].isna()) | (to_process['website'] == '')
            ]
        
        if randomize:
            to_process = to_process.sample(frac=1).reset_index(drop=True)
        
        if limit:
            to_process = to_process.head(limit)
        
        total = len(to_process)
        
        if total == 0:
            logger.info("No firms to process")
            return df
        
        logger.info(f"Processing {total} firms{' (DRY RUN)' if dry_run else ''}")
        logger.info(f"API Keys: {self.key_rotator.get_usage_summary()}")
        
        for idx, (i, row) in enumerate(to_process.iterrows(), 1):
            # Check quota
            if self.key_rotator.get_available_key() is None:
                logger.warning(f"QUOTA_EXHAUSTED after {idx-1} firms • Try tomorrow")
                self.stats['quota_exhausted'] = True
                break
            
            self.stats['processed'] += 1
            firm_name = row['firm_name']
            
            # Enrich
            result = self.enrich_firm(row, dry_run=dry_run)
            
            # Update dataframe
            for key, value in result.items():
                df.at[i, key] = value
            
            # Update stats and log
            if result['status'] == Status.READY:
                self.stats['enriched'] += 1
                extraction_log = result.get('extraction_log', 'N/A')
                logger.info(
                    f"✅ {idx}/{total} • {firm_name} • "
                    f"email={result['email_primary']} • "
                    f"extraction={extraction_log} • "
                    f"mission_conf={result.get('mission_confidence', 'N/A')}"
                )
            elif result['status'] == Status.NEEDS_MANUAL:
                self.stats['needs_manual'] += 1
                logger.info(
                    f"📝 {idx}/{total} • {firm_name} • "
                    f"NEEDS_MANUAL_FORM • form={result['contact_form_url']}"
                )
            elif result['status'] == Status.SKIPPED_NO_EMAIL:
                self.stats['skipped'] += 1
                logger.info(f"⏭️  {idx}/{total} • {firm_name} • SKIPPED_NO_EMAIL • {result.get('extraction_log', 'NONE')}")
            else:
                self.stats['failed'] += 1
                logger.info(f"❌ {idx}/{total} • {firm_name} • FAILED • {result['error_message'][:50]}")
        
        return df
    
    def print_summary(self):
        """Print summary"""
        print("\n" + "="*70)
        print("ENRICHMENT SUMMARY")
        print("="*70)
        print(f"📊 Processed: {self.stats['processed']}")
        print(f"✅ Enriched: {self.stats['enriched']}")
        print(f"📝 Needs Manual: {self.stats['needs_manual']}")
        print(f"⏭️  Skipped: {self.stats['skipped']}")
        print(f"❌ Failed: {self.stats['failed']}")
        
        if self.stats['quota_exhausted']:
            print("\n⚠️  API QUOTA EXHAUSTED - Try again tomorrow")
        
        print(f"\n🔑 API Usage: {self.key_rotator.get_usage_summary()}")
        print("="*70 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Tuffington Enrichment Pipeline")
    parser.add_argument('--csv', required=True, help='CSV file')
    parser.add_argument('--output', help='Output file')
    parser.add_argument('--limit', type=int, help='Limit firms')
    parser.add_argument('--only-missing', action='store_true', help='Only process missing websites')
    parser.add_argument('--dry-run', action='store_true', help='Dry run')
    parser.add_argument('--recheck', action='store_true', help='Recheck all firms')
    parser.add_argument('--randomize', action='store_true', help='Random order')
    
    args = parser.parse_args()
    output_path = args.output or args.csv
    
    enricher = RIAEnricher()
    
    try:
        df = enricher.load_csv(args.csv)
        df = enricher.process(df, args.limit, args.only_missing, args.recheck, args.randomize, args.dry_run)
        enricher.save_csv(df, output_path)
        enricher.print_summary()
        
    except KeyboardInterrupt:
        logger.info("\n⚠️  Interrupted - Progress saved")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
