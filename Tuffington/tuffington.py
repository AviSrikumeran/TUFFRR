#!/usr/bin/env python3
"""
Tuffington - High-Precision Contact Intelligence System
Crawls public pages to discover academic and industry contacts for networking.
"""

import argparse
import csv
import hashlib
import json
import logging
import os
import re
import sqlite3
import sys
import time
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Union
from urllib.parse import urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser
import hashlib
import tempfile

# Core dependencies
import requests
import spacy
from bs4 import BeautifulSoup
import dns.resolver
from email_validator import validate_email, EmailNotValidError

# Optional GPT API
try:
    import openai
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

# Configure logging
def setup_logging(log_dir: Path = Path("logs")):
    log_dir.mkdir(exist_ok=True)
    
    # Create rotating log files
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Main log
    main_handler = logging.FileHandler(log_dir / "tuffington.log")
    main_handler.setFormatter(logging.Formatter(log_format))
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter('%(levelname)s - %(message)s'))
    
    # Setup root logger
    logger = logging.getLogger('tuffington')
    logger.setLevel(logging.INFO)
    logger.addHandler(main_handler)
    logger.addHandler(console_handler)
    
    return logger

logger = setup_logging()

@dataclass
class PersonRecord:
    """Represents a single person/contact record"""
    FirstName: str = ""
    LastName: str = ""
    Email: str = ""
    RoleTitle: str = ""
    Org: str = ""
    Dept: str = ""
    Category: str = ""  # Professor|LabMember|IndustryResearcher|Entrepreneur|VC|FinanceExec|Broker|OrgInbox
    Subcategory: str = ""  # IE|CS|Stats|Finance|Fintech|Quant|Risk|ML|Optimization
    Location: str = ""
    SourceURL: str = ""
    DirectoryURL: str = ""
    Topics: List[str] = field(default_factory=list)
    Affiliations: List[str] = field(default_factory=list)
    RelevanceToMe: str = ""
    RelevanceScore: int = 0
    Confidence: int = 0
    LastSeen: str = ""
    ContactStatus: str = "PENDING"
    Notes: str = ""
    
    # Internal fields
    person_id: str = ""
    snippet_hash: str = ""
    
    def __post_init__(self):
        if not self.person_id:
            self.person_id = self._generate_id()
        if not self.LastSeen:
            self.LastSeen = datetime.now().isoformat()
    
    def _generate_id(self) -> str:
        """Generate unique ID for person"""
        if self.Email:
            return hashlib.md5(self.Email.lower().encode()).hexdigest()[:12]
        else:
            key = f"{self.FirstName}|{self.LastName}|{urlparse(self.SourceURL).netloc}"
            return hashlib.md5(key.lower().encode()).hexdigest()[:12]

class EmailExtractor:
    """Extracts and validates email addresses"""
    
    # Common email patterns
    EMAIL_PATTERNS = [
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        r'\b[A-Za-z0-9._%+-]+\s*\[at\]\s*[A-Za-z0-9.-]+\s*\[dot\]\s*[A-Z|a-z]{2,}\b',
        r'\b[A-Za-z0-9._%+-]+\s*@\s*[A-Za-z0-9.-]+\s*\.\s*[A-Z|a-z]{2,}\b',
    ]
    
    @classmethod
    def extract_emails(cls, text: str, domain_hint: str = "") -> List[str]:
        """Extract and validate email addresses from text"""
        emails = []
        
        for pattern in cls.EMAIL_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                # De-obfuscate common patterns
                email = match.replace('[at]', '@').replace('[dot]', '.').replace(' ', '')
                
                # Basic validation
                if cls.is_valid_email(email):
                    emails.append(email.lower())
        
        # Remove duplicates while preserving order
        return list(dict.fromkeys(emails))
    
    @classmethod
    def is_valid_email(cls, email: str) -> bool:
        """Validate email format and MX record"""
        try:
            # Format validation
            validated = validate_email(email)
            email = validated.email
            
            # MX record check (optional, can be slow)
            domain = email.split('@')[1]
            try:
                mx_records = dns.resolver.resolve(domain, 'MX')
                return len(mx_records) > 0
            except:
                # If MX check fails, still accept if format is valid
                return True
                
        except EmailNotValidError:
            return False

class PersonExtractor:
    """Extracts person information from web pages"""
    
    def __init__(self):
        # Load spaCy model for NER
        try:
            self.nlp = spacy.load("en_core_web_sm")
        except OSError:
            logger.warning("spaCy model 'en_core_web_sm' not found. Install with: python -m spacy download en_core_web_sm")
            self.nlp = None
    
    def extract_people(self, html: str, source_url: str) -> List[PersonRecord]:
        """Extract people from HTML content"""
        soup = BeautifulSoup(html, 'html.parser')
        people = []
        
        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()
        
        # Look for common people section patterns
        people_sections = self._find_people_sections(soup)
        
        for section in people_sections:
            section_people = self._extract_from_section(section, source_url)
            people.extend(section_people)
        
        # Also try general page extraction
        if not people:
            general_people = self._extract_general(soup, source_url)
            people.extend(general_people)
        
        return people
    
    def _find_people_sections(self, soup: BeautifulSoup) -> List:
        """Find sections likely to contain people information"""
        sections = []
        
        # Common section indicators
        people_indicators = [
            'people', 'team', 'faculty', 'staff', 'members', 'researchers', 
            'leadership', 'advisors', 'committee', 'authors', 'directory'
        ]
        
        for indicator in people_indicators:
            # Look for divs, sections with class/id containing indicator
            elements = soup.find_all(['div', 'section', 'ul', 'ol'], 
                                   class_=re.compile(indicator, re.I))
            sections.extend(elements)
            
            elements = soup.find_all(['div', 'section', 'ul', 'ol'], 
                                   id=re.compile(indicator, re.I))
            sections.extend(elements)
        
        return sections
    
    def _extract_from_section(self, section, source_url: str) -> List[PersonRecord]:
        """Extract people from a specific section"""
        people = []
        
        # Look for individual person containers
        person_containers = section.find_all(['div', 'li', 'tr'], 
                                           class_=re.compile(r'person|member|faculty|staff', re.I))
        
        if not person_containers:
            # Try to find by structure (e.g., each div with name and email)
            person_containers = section.find_all(['div', 'li'])
        
        for container in person_containers:
            person = self._extract_person_from_container(container, source_url)
            if person and (person.Email or (person.FirstName and person.LastName)):
                people.append(person)
        
        return people
    
    def _extract_general(self, soup: BeautifulSoup, source_url: str) -> List[PersonRecord]:
        """General extraction when no specific sections found"""
        people = []
        
        # Look for email addresses and try to find associated names
        text = soup.get_text()
        emails = EmailExtractor.extract_emails(text)
        
        for email in emails:
            # Try to find name near email
            person = self._find_person_by_email(soup, email, source_url)
            if person:
                people.append(person)
        
        return people
    
    def _extract_person_from_container(self, container, source_url: str) -> Optional[PersonRecord]:
        """Extract person info from a container element"""
        text = container.get_text(strip=True)
        if len(text) < 5:  # Too short to be meaningful
            return None
        
        person = PersonRecord(SourceURL=source_url)
        
        # Extract email
        emails = EmailExtractor.extract_emails(text)
        if emails:
            person.Email = emails[0]  # Take first email
        
        # Extract name using patterns and NLP
        name_info = self._extract_name(text, container)
        person.FirstName = name_info.get('first', '')
        person.LastName = name_info.get('last', '')
        
        # Extract title/role
        person.RoleTitle = self._extract_title(text, container)
        
        # Extract organization info
        org_info = self._extract_org_info(text, container, source_url)
        person.Org = org_info.get('org', '')
        person.Dept = org_info.get('dept', '')
        
        # Create snippet for GPT
        snippet = self._create_snippet(container, person)
        person.snippet_hash = hashlib.md5(snippet.encode()).hexdigest()
        
        # Set confidence based on extracted info quality
        person.Confidence = self._calculate_confidence(person)
        
        return person
    
    def _extract_name(self, text: str, container) -> Dict[str, str]:
        """Extract first and last name"""
        name_info = {'first': '', 'last': ''}
        
        # Try to find name in strong/bold tags first
        name_elements = container.find_all(['strong', 'b', 'h1', 'h2', 'h3', 'h4'])
        for elem in name_elements:
            elem_text = elem.get_text(strip=True)
            if self._looks_like_name(elem_text):
                parts = elem_text.split()
                if len(parts) >= 2:
                    name_info['first'] = parts[0]
                    name_info['last'] = ' '.join(parts[1:])
                    return name_info
        
        # Use spaCy NER if available
        if self.nlp:
            doc = self.nlp(text[:500])  # Limit text for performance
            for ent in doc.ents:
                if ent.label_ == "PERSON":
                    parts = ent.text.split()
                    if len(parts) >= 2:
                        name_info['first'] = parts[0]
                        name_info['last'] = ' '.join(parts[1:])
                        return name_info
        
        # Pattern-based extraction as fallback
        name_patterns = [
            r'^([A-Z][a-z]+)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            r'([A-Z][a-z]+)\s+([A-Z][a-z]+)(?:\s|,|$)',
        ]
        
        for pattern in name_patterns:
            match = re.search(pattern, text)
            if match:
                name_info['first'] = match.group(1)
                name_info['last'] = match.group(2)
                break
        
        return name_info
    
    def _looks_like_name(self, text: str) -> bool:
        """Check if text looks like a person's name"""
        if len(text.split()) < 2 or len(text.split()) > 4:
            return False
        
        # Should start with capital letters
        words = text.split()
        for word in words:
            if not word[0].isupper():
                return False
        
        # Shouldn't contain common non-name words
        exclude_words = {'Dr', 'Prof', 'Professor', 'Director', 'Manager', 'CEO', 'CTO', 'VP'}
        if any(word in exclude_words for word in words):
            return False
        
        return True
    
    def _extract_title(self, text: str, container) -> str:
        """Extract job title/role"""
        # Common title patterns
        title_patterns = [
            r'(Professor|Associate Professor|Assistant Professor)',
            r'(Director|Manager|CEO|CTO|VP|President)',
            r'(Research Scientist|Principal Scientist|Senior Scientist)',
            r'(PhD|Ph\.D\.)\s+(Student|Candidate)',
            r'(Postdoc|Post-doc|Postdoctoral)',
        ]
        
        for pattern in title_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0)
        
        return ""
    
    def _extract_org_info(self, text: str, container, source_url: str) -> Dict[str, str]:
        """Extract organization and department info"""
        org_info = {'org': '', 'dept': ''}
        
        # Extract from URL
        domain = urlparse(source_url).netloc
        if 'edu' in domain:
            # University domain
            parts = domain.split('.')
            if len(parts) >= 2:
                org_info['org'] = parts[-2].title()
        
        # Look for department indicators
        dept_patterns = [
            r'Department of ([A-Z][a-z\s]+)',
            r'School of ([A-Z][a-z\s]+)',
            r'College of ([A-Z][a-z\s]+)',
        ]
        
        for pattern in dept_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                org_info['dept'] = match.group(1)
                break
        
        return org_info
    
    def _create_snippet(self, container, person: PersonRecord) -> str:
        """Create a snippet for GPT analysis"""
        text = container.get_text(strip=True)
        
        # Truncate to reasonable length
        if len(text) > 1200:
            text = text[:1200] + "..."
        
        # Create structured snippet
        snippet = f"Name: {person.FirstName} {person.LastName}\n"
        if person.RoleTitle:
            snippet += f"Title: {person.RoleTitle}\n"
        if person.Org:
            snippet += f"Organization: {person.Org}\n"
        if person.Dept:
            snippet += f"Department: {person.Dept}\n"
        snippet += f"Bio/Context: {text}"
        
        return snippet
    
    def _calculate_confidence(self, person: PersonRecord) -> int:
        """Calculate confidence score based on extracted info"""
        score = 0
        
        if person.Email:
            score += 40
        if person.FirstName and person.LastName:
            score += 30
        if person.RoleTitle:
            score += 15
        if person.Org:
            score += 10
        if person.Dept:
            score += 5
        
        return min(score, 100)
    
    def _find_person_by_email(self, soup: BeautifulSoup, email: str, source_url: str) -> Optional[PersonRecord]:
        """Find person info associated with an email"""
        # Find the element containing the email
        email_element = soup.find(text=re.compile(re.escape(email)))
        if not email_element:
            return None
        
        # Get the parent container
        container = email_element.parent
        for _ in range(3):  # Go up a few levels
            if container and container.name:
                person = self._extract_person_from_container(container, source_url)
                if person:
                    person.Email = email
                    return person
                container = container.parent
            else:
                break
        
        # Fallback: create minimal record with just email
        person = PersonRecord(Email=email, SourceURL=source_url)
        person.Confidence = 20  # Low confidence
        return person

class GPTClassifier:
    """Uses GPT API to classify and analyze person records"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.daily_budget = config.get('daily_budget', 50.0)  # $50 default
        self.daily_spent = 0.0
        self.cache = {}
        
        if HAS_OPENAI and config.get('openai_api_key'):
            openai.api_key = config['openai_api_key']
        else:
            logger.warning("OpenAI API not available or not configured")
    
    def classify_person(self, person: PersonRecord, snippet: str) -> Dict:
        """Classify person using GPT API"""
        if not HAS_OPENAI or not self.config.get('openai_api_key'):
            return self._fallback_classification(person)
        
        # Check cache first
        if person.snippet_hash in self.cache:
            logger.debug(f"Using cached classification for {person.FirstName} {person.LastName}")
            return self.cache[person.snippet_hash]
        
        # Check budget
        if self.daily_spent >= self.daily_budget:
            logger.warning("Daily GPT budget exceeded, using fallback classification")
            return self._fallback_classification(person)
        
        try:
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {
                        "role": "system",
                        "content": self._get_system_prompt()
                    },
                    {
                        "role": "user", 
                        "content": f"Classify this person:\n\n{snippet}"
                    }
                ],
                temperature=0,
                max_tokens=500
            )
            
            # Estimate cost (rough approximation)
            tokens_used = response.usage.total_tokens
            estimated_cost = (tokens_used / 1000) * 0.002  # $0.002 per 1K tokens
            self.daily_spent += estimated_cost
            
            # Parse response
            content = response.choices[0].message.content
            result = json.loads(content)
            
            # Cache result
            self.cache[person.snippet_hash] = result
            
            return result
            
        except Exception as e:
            logger.error(f"GPT classification failed: {e}")
            return self._fallback_classification(person)
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for GPT classification"""
        return """You are a contact intelligence system. Classify people for quant/finance/tech networking.

Categories: Professor, LabMember, IndustryResearcher, Entrepreneur, VC, FinanceExec, Broker, OrgInbox
Subcategories: IE, CS, Stats, Finance, Fintech, Quant, Risk, ML, Optimization

For each person, output ONLY valid JSON with these keys:
{
  "Category": "one of the categories above",
  "Subcategory": "one of the subcategories above", 
  "Topics": ["up to 3 relevant topics"],
  "Affiliations": ["known organizations like OpenAI, Google, Goldman, etc."],
  "RelevanceToMe": "1-2 sentences explaining networking value for quant/finance/tech",
  "RelevanceScore": integer 0-100
}

Base RelevanceToMe strictly on provided info. No invented facts. Focus on networking potential."""
    
    def _fallback_classification(self, person: PersonRecord) -> Dict:
        """Fallback classification without GPT"""
        category = "Professor"  # Default
        subcategory = "CS"  # Default
        
        # Basic rule-based classification
        title_lower = person.RoleTitle.lower()
        if "professor" in title_lower:
            category = "Professor"
        elif "student" in title_lower or "phd" in title_lower:
            category = "LabMember"
        elif "ceo" in title_lower or "founder" in title_lower:
            category = "Entrepreneur"
        elif "director" in title_lower or "vp" in title_lower:
            category = "FinanceExec"
        
        return {
            "Category": category,
            "Subcategory": subcategory,
            "Topics": [],
            "Affiliations": [],
            "RelevanceToMe": "Potential networking contact in academia/industry.",
            "RelevanceScore": 50
        }

class WebCrawler:
    """Crawls web pages respecting robots.txt"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Tuffington/1.0 (Contact Intelligence; +https://github.com/user/tuffington)'
        })
        self.robots_cache = {}
        self.rate_limits = {}  # domain -> (requests_per_min, last_request_time, request_count)
        
    def can_fetch(self, url: str) -> bool:
        """Check if URL can be fetched according to robots.txt"""
        parsed = urlparse(url)
        domain = parsed.netloc
        
        if domain not in self.robots_cache:
            robots_url = f"{parsed.scheme}://{domain}/robots.txt"
            try:
                rp = RobotFileParser()
                rp.set_url(robots_url)
                rp.read()
                self.robots_cache[domain] = rp
            except:
                # If robots.txt can't be fetched, assume we can crawl
                self.robots_cache[domain] = None
        
        rp = self.robots_cache[domain]
        if rp:
            return rp.can_fetch(self.session.headers['User-Agent'], url)
        return True
    
    def crawl_url(self, url: str) -> Optional[str]:
        """Crawl a single URL and return HTML content"""
        if not self.can_fetch(url):
            logger.info(f"Robots.txt disallows crawling: {url}")
            return None
        
        # Apply rate limiting
        self._apply_rate_limit(url)
        
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            # Check content type
            content_type = response.headers.get('content-type', '')
            if 'text/html' not in content_type:
                logger.debug(f"Skipping non-HTML content: {url}")
                return None
            
            return response.text
            
        except Exception as e:
            logger.error(f"Failed to crawl {url}: {e}")
            return None
    
    def _apply_rate_limit(self, url: str):
        """Apply rate limiting per domain"""
        domain = urlparse(url).netloc
        rate_limit = self.config.get('rate_limits', {}).get(domain, 60)  # Default 60/min
        
        if domain not in self.rate_limits:
            self.rate_limits[domain] = [rate_limit, 0, 0]
        
        limit, last_time, count = self.rate_limits[domain]
        current_time = time.time()
        
        # Reset counter every minute
        if current_time - last_time >= 60:
            self.rate_limits[domain] = [limit, current_time, 1]
            return
        
        # Check if we need to wait
        if count >= limit:
            sleep_time = 60 - (current_time - last_time)
            if sleep_time > 0:
                logger.info(f"Rate limiting: sleeping {sleep_time:.1f}s for {domain}")
                time.sleep(sleep_time)
            self.rate_limits[domain] = [limit, time.time(), 1]
        else:
            self.rate_limits[domain][2] += 1

class TuffingtonDB:
    """SQLite database for storing contacts and metadata"""
    
    def __init__(self, db_path: str = "tuffington.db"):
        self.db_path = db_path
        self.init_db()
    
    def init_db(self):
        """Initialize database tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # People table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS people (
            person_id TEXT PRIMARY KEY,
            first_name TEXT,
            last_name TEXT,
            email TEXT,
            role_title TEXT,
            org TEXT,
            dept TEXT,
            category TEXT,
            subcategory TEXT,
            location TEXT,
            source_url TEXT,
            directory_url TEXT,
            topics TEXT,  -- JSON array
            affiliations TEXT,  -- JSON array
            relevance_to_me TEXT,
            relevance_score INTEGER,
            confidence INTEGER,
            last_seen TEXT,
            contact_status TEXT,
            notes TEXT,
            snippet_hash TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Sources table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS sources (
            source_id TEXT PRIMARY KEY,
            url TEXT UNIQUE,
            domain TEXT,
            page_type TEXT,
            crawled_at TEXT,
            people_found INTEGER DEFAULT 0,
            status TEXT DEFAULT 'pending'
        )
        ''')
        
        # GPT cache table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS gpt_cache (
            snippet_hash TEXT PRIMARY KEY,
            classification TEXT,  -- JSON
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Runs table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            started_at TEXT,
            finished_at TEXT,
            people_processed INTEGER,
            gpt_calls INTEGER,
            gpt_cost REAL,
            status TEXT
        )
        ''')
        
        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_people_email ON people(email)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_people_org ON people(org)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_people_category ON people(category)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_sources_domain ON sources(domain)')
        
        conn.commit()
        conn.close()
    
    def save_person(self, person: PersonRecord) -> bool:
        """Save or update a person record"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
            INSERT OR REPLACE INTO people (
                person_id, first_name, last_name, email, role_title, org, dept,
                category, subcategory, location, source_url, directory_url,
                topics, affiliations, relevance_to_me, relevance_score,
                confidence, last_seen, contact_status, notes, snippet_hash,
                updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                person.person_id, person.FirstName, person.LastName, person.Email,
                person.RoleTitle, person.Org, person.Dept, person.Category,
                person.Subcategory, person.Location, person.SourceURL, person.DirectoryURL,
                json.dumps(person.Topics), json.dumps(person.Affiliations),
                person.RelevanceToMe, person.RelevanceScore, person.Confidence,
                person.LastSeen, person.ContactStatus, person.Notes, person.snippet_hash,
                datetime.now().isoformat()
            ))
            
            conn.commit()
            return True
            
        except Exception as e:
            logger.error(f"Failed to save person {person.person_id}: {e}")
            return False
        finally:
            conn.close()
    
    def get_people(self, filters: Dict = None) -> List[PersonRecord]:
        """Get people with optional filters"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        query = "SELECT * FROM people"
        params = []
        
        if filters:
            conditions = []
            for key, value in filters.items():
                if key == 'category':
                    conditions.append("category = ?")
                    params.append(value)
                elif key == 'min_confidence':
                    conditions.append("confidence >= ?")
                    params.append(value)
                elif key == 'has_email':
                    conditions.append("email != ''")
            
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        # Convert rows to PersonRecord objects
        people = []
        columns = [desc[0] for desc in cursor.description]
        for row in rows:
            data = dict(zip(columns, row))
            person = PersonRecord(
                FirstName=data['first_name'] or '',
                LastName=data['last_name'] or '',
                Email=data['email'] or '',
                RoleTitle=data['role_title'] or '',
                Org=data['org'] or '',
                Dept=data['dept'] or '',
                Category=data['category'] or '',
                Subcategory=data['subcategory'] or '',
                Location=data['location'] or '',
                SourceURL=data['source_url'] or '',
                DirectoryURL=data['directory_url'] or '',
                Topics=json.loads(data['topics'] or '[]'),
                Affiliations=json.loads(data['affiliations'] or '[]'),
                RelevanceToMe=data['relevance_to_me'] or '',
                RelevanceScore=data['relevance_score'] or 0,
                Confidence=data['confidence'] or 0,
                LastSeen=data['last_seen'] or '',
                ContactStatus=data['contact_status'] or 'PENDING',
                Notes=data['notes'] or '',
            )
            person.person_id = data['person_id']
            person.snippet_hash = data['snippet_hash'] or ''
            people.append(person)
        
        return people
    
    def save_gpt_cache(self, snippet_hash: str, classification: Dict):
        """Save GPT classification to cache"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
            INSERT OR REPLACE INTO gpt_cache (snippet_hash, classification)
            VALUES (?, ?)
            ''', (snippet_hash, json.dumps(classification)))
            conn.commit()
        except Exception as e:
            logger.error(f"Failed to save GPT cache: {e}")
        finally:
            conn.close()
    
    def get_gpt_cache(self, snippet_hash: str) -> Optional[Dict]:
        """Get cached GPT classification"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT classification FROM gpt_cache WHERE snippet_hash = ?', 
                      (snippet_hash,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return json.loads(row[0])
        return None

class TuffingtonCore:
    """Main Tuffington system coordinator"""
    
    def __init__(self, config_path: str = "tuffington_config.json"):
        self.config = self._load_config(config_path)
        self.db = TuffingtonDB(self.config.get('db_path', 'tuffington.db'))
        self.crawler = WebCrawler(self.config)
        self.extractor = PersonExtractor()
        self.classifier = GPTClassifier(self.config)
        
    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from JSON file"""
        default_config = {
            'db_path': 'tuffington.db',
            'daily_budget': 50.0,
            'rate_limits': {},
            'openai_api_key': '',
            'user_agent': 'Tuffington/1.0 Contact Intelligence',
        }
        
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    config = json.load(f)
                default_config.update(config)
            except Exception as e:
                logger.error(f"Failed to load config: {e}")
        
        return default_config
    
    def crawl_seeds(self, seeds_file: str, depth: int = 2, resume: bool = False, limit: int = None):
        """Crawl from seed URLs"""
        logger.info(f"Starting crawl with depth {depth}" + (f", limit {limit}" if limit else ""))
        
        # Load seeds
        seeds = self._load_seeds(seeds_file)
        logger.info(f"Loaded {len(seeds)} seed URLs")
        
        processed_urls = set()
        to_process = [(url, 0) for url in seeds]  # (url, current_depth)
        total_people_found = 0
        
        while to_process:
            url, current_depth = to_process.pop(0)
            
            if url in processed_urls or current_depth > depth:
                continue
            
            # Check if we've hit our limit
            if limit and total_people_found >= limit:
                logger.info(f"Reached limit of {limit} contacts. Stopping crawl.")
                break
            
            logger.info(f"Crawling: {url} (depth {current_depth})")
            
            # Crawl the page
            html = self.crawler.crawl_url(url)
            if not html:
                continue
            
            processed_urls.add(url)
            
            # Extract people
            people = self.extractor.extract_people(html, url)
            logger.info(f"Found {len(people)} people on {url}")
            
            # Save people to database (but respect limit)
            people_to_save = people
            if limit:
                remaining_slots = limit - total_people_found
                if remaining_slots < len(people):
                    people_to_save = people[:remaining_slots]
                    logger.info(f"Limiting to {len(people_to_save)} people to stay within limit")
            
            for person in people_to_save:
                self.db.save_person(person)
                total_people_found += 1
            
            # Check if we've hit our limit after saving
            if limit and total_people_found >= limit:
                logger.info(f"Reached limit of {limit} contacts. Stopping crawl.")
                break
            
            # Find more URLs to crawl (if not at max depth)
            if current_depth < depth:
                new_urls = self._find_people_pages(html, url)
                for new_url in new_urls:
                    if new_url not in processed_urls:
                        to_process.append((new_url, current_depth + 1))
    
    def _load_seeds(self, seeds_file: str) -> List[str]:
        """Load seed URLs from CSV file"""
        seeds = []
        try:
            with open(seeds_file, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if 'url' in row:
                        seeds.append(row['url'])
        except Exception as e:
            logger.error(f"Failed to load seeds: {e}")
        
        return seeds
    
    def _find_people_pages(self, html: str, base_url: str) -> List[str]:
        """Find links to other people/team pages"""
        soup = BeautifulSoup(html, 'html.parser')
        people_urls = []
        
        # Look for links with people-related keywords
        people_keywords = [
            'people', 'team', 'faculty', 'staff', 'members', 'researchers',
            'leadership', 'directory', 'about', 'committee'
        ]
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            link_text = link.get_text().lower()
            
            # Check if link text or href contains people keywords
            if any(keyword in link_text or keyword in href.lower() 
                   for keyword in people_keywords):
                full_url = urljoin(base_url, href)
                people_urls.append(full_url)
        
        return people_urls
    
    def classify_people(self, use_gpt: bool = True):
        """Classify all unclassified people"""
        logger.info("Starting people classification")
        
        # Get people without classification
        people = self.db.get_people({'category': ''})
        logger.info(f"Found {len(people)} people to classify")
        
        for person in people:
            if use_gpt:
                # Check cache first
                cached = self.db.get_gpt_cache(person.snippet_hash)
                if cached:
                    classification = cached
                else:
                    # Create snippet for GPT
                    snippet = self._create_classification_snippet(person)
                    classification = self.classifier.classify_person(person, snippet)
                    
                    # Save to cache
                    self.db.save_gpt_cache(person.snippet_hash, classification)
            else:
                classification = self.classifier._fallback_classification(person)
            
            # Apply classification to person
            person.Category = classification.get('Category', '')
            person.Subcategory = classification.get('Subcategory', '')
            person.Topics = classification.get('Topics', [])
            person.Affiliations = classification.get('Affiliations', [])
            person.RelevanceToMe = classification.get('RelevanceToMe', '')
            person.RelevanceScore = classification.get('RelevanceScore', 0)
            
            # Save updated person
            self.db.save_person(person)
    
    def _create_classification_snippet(self, person: PersonRecord) -> str:
        """Create snippet for GPT classification"""
        snippet = f"Name: {person.FirstName} {person.LastName}\n"
        if person.RoleTitle:
            snippet += f"Title: {person.RoleTitle}\n"
        if person.Org:
            snippet += f"Organization: {person.Org}\n"
        if person.Dept:
            snippet += f"Department: {person.Dept}\n"
        
        # Add some context from source URL
        domain = urlparse(person.SourceURL).netloc
        snippet += f"Source: {domain}\n"
        
        return snippet
    
    def export_data(self, format_type: str = 'xlsx', output_path: str = None):
        """Export data to spreadsheet"""
        if not output_path:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = f"tuffington_contacts_{timestamp}.{format_type}"
        
        logger.info(f"Exporting data to {output_path}")
        
        # Get all people
        people = self.db.get_people()
        
        if format_type == 'csv':
            self._export_csv(people, output_path)
        elif format_type == 'xlsx':
            self._export_xlsx(people, output_path)
        
        logger.info(f"Exported {len(people)} contacts to {output_path}")
    
    def _export_csv(self, people: List[PersonRecord], output_path: str):
        """Export to CSV format"""
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            fieldnames = [
                'FirstName', 'LastName', 'Email', 'RoleTitle', 'Org', 'Dept',
                'Category', 'Subcategory', 'Location', 'SourceURL', 'DirectoryURL',
                'Topics', 'Affiliations', 'RelevanceToMe', 'RelevanceScore',
                'Confidence', 'LastSeen', 'ContactStatus', 'Notes'
            ]
            
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for person in people:
                row = {
                    'FirstName': person.FirstName,
                    'LastName': person.LastName,
                    'Email': person.Email,
                    'RoleTitle': person.RoleTitle,
                    'Org': person.Org,
                    'Dept': person.Dept,
                    'Category': person.Category,
                    'Subcategory': person.Subcategory,
                    'Location': person.Location,
                    'SourceURL': person.SourceURL,
                    'DirectoryURL': person.DirectoryURL,
                    'Topics': '; '.join(person.Topics),
                    'Affiliations': '; '.join(person.Affiliations),
                    'RelevanceToMe': person.RelevanceToMe,
                    'RelevanceScore': person.RelevanceScore,
                    'Confidence': person.Confidence,
                    'LastSeen': person.LastSeen,
                    'ContactStatus': person.ContactStatus,
                    'Notes': person.Notes
                }
                writer.writerow(row)
    
    def _export_xlsx(self, people: List[PersonRecord], output_path: str):
        """Export to Excel format with multiple tabs"""
        try:
            import pandas as pd
            
            # Convert to DataFrame
            data = []
            for person in people:
                data.append({
                    'FirstName': person.FirstName,
                    'LastName': person.LastName,
                    'Email': person.Email,
                    'RoleTitle': person.RoleTitle,
                    'Org': person.Org,
                    'Dept': person.Dept,
                    'Category': person.Category,
                    'Subcategory': person.Subcategory,
                    'Location': person.Location,
                    'SourceURL': person.SourceURL,
                    'DirectoryURL': person.DirectoryURL,
                    'Topics': '; '.join(person.Topics),
                    'Affiliations': '; '.join(person.Affiliations),
                    'RelevanceToMe': person.RelevanceToMe,
                    'RelevanceScore': person.RelevanceScore,
                    'Confidence': person.Confidence,
                    'LastSeen': person.LastSeen,
                    'ContactStatus': person.ContactStatus,
                    'Notes': person.Notes
                })
            
            df = pd.DataFrame(data)
            
            with pd.ExcelWriter(output_path, engine='xlsxwriter') as writer:
                # All contacts
                df.to_excel(writer, sheet_name='AllContacts', index=False)
                
                # By category
                for category in df['Category'].unique():
                    if category:
                        category_df = df[df['Category'] == category]
                        sheet_name = category[:31]  # Excel sheet name limit
                        category_df.to_excel(writer, sheet_name=sheet_name, index=False)
                
                # Ready to email
                ready_df = df[
                    (df['Email'] != '') & 
                    (df['Confidence'] >= 80) & 
                    (df['RelevanceScore'] >= 70)
                ]
                ready_df.to_excel(writer, sheet_name='ReadyToEmail', index=False)
                
                # Needs review
                review_df = df[
                    (df['Confidence'] < 80) | 
                    (df['RelevanceScore'] < 70) |
                    (df['Email'] == '')
                ]
                review_df.to_excel(writer, sheet_name='NeedsReview', index=False)
                
        except ImportError:
            logger.error("pandas not available, falling back to CSV")
            self._export_csv(people, output_path.replace('.xlsx', '.csv'))
    
    def generate_report(self):
        """Generate summary report"""
        people = self.db.get_people()
        
        print("\n" + "="*60)
        print("TUFFINGTON CONTACT INTELLIGENCE REPORT")
        print("="*60)
        
        print(f"📊 Total Contacts: {len(people)}")
        
        # By category
        categories = {}
        for person in people:
            cat = person.Category or 'Uncategorized'
            categories[cat] = categories.get(cat, 0) + 1
        
        print("\n📋 By Category:")
        for cat, count in sorted(categories.items()):
            print(f"   {cat}: {count}")
        
        # Email coverage
        with_email = len([p for p in people if p.Email])
        print(f"\n📧 With Email: {with_email} ({with_email/len(people)*100:.1f}%)")
        
        # High confidence
        high_conf = len([p for p in people if p.Confidence >= 80])
        print(f"🎯 High Confidence (≥80): {high_conf} ({high_conf/len(people)*100:.1f}%)")
        
        # Ready to email
        ready = len([p for p in people if p.Email and p.Confidence >= 80 and p.RelevanceScore >= 70])
        print(f"✅ Ready to Email: {ready}")
        
        # Top organizations
        orgs = {}
        for person in people:
            org = person.Org or 'Unknown'
            orgs[org] = orgs.get(org, 0) + 1
        
        print(f"\n🏢 Top Organizations:")
        for org, count in sorted(orgs.items(), key=lambda x: x[1], reverse=True)[:10]:
            print(f"   {org}: {count}")
        
        print("="*60)

def main():
    parser = argparse.ArgumentParser(description="Tuffington Contact Intelligence System")
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Crawl command
    crawl_parser = subparsers.add_parser('crawl', help='Crawl websites for contacts')
    crawl_parser.add_argument('--seeds', required=True, help='CSV file with seed URLs')
    crawl_parser.add_argument('--depth', type=int, default=2, help='Crawl depth')
    crawl_parser.add_argument('--rate', help='Rate limit per domain (domain=N/min)')
    crawl_parser.add_argument('--resume', action='store_true', help='Resume previous crawl')
    crawl_parser.add_argument('--limit', type=int, help='Stop after finding N contacts')
    
    # Classify command
    classify_parser = subparsers.add_parser('classify', help='Classify contacts using GPT')
    classify_parser.add_argument('--gpt', choices=['on', 'off'], default='on', 
                                help='Use GPT for classification')
    classify_parser.add_argument('--budget', type=float, help='Daily budget for GPT calls')
    
    # Export command
    export_parser = subparsers.add_parser('export', help='Export contacts to spreadsheet')
    export_parser.add_argument('--format', choices=['csv', 'xlsx'], default='xlsx',
                              help='Export format')
    export_parser.add_argument('--output', help='Output file path')
    
    # Report command
    subparsers.add_parser('report', help='Generate summary report')
    
    # Recheck command
    recheck_parser = subparsers.add_parser('recheck', help='Recheck specific person')
    recheck_parser.add_argument('--person-id', required=True, help='Person ID to recheck')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Initialize Tuffington
    tuffington = TuffingtonCore()
    
    try:
        if args.command == 'crawl':
            tuffington.crawl_seeds(args.seeds, args.depth, args.resume, args.limit)
            
        elif args.command == 'classify':
            use_gpt = args.gpt == 'on'
            if args.budget:
                tuffington.classifier.daily_budget = args.budget
            tuffington.classify_people(use_gpt)
            
        elif args.command == 'export':
            tuffington.export_data(args.format, args.output)
            
        elif args.command == 'report':
            tuffington.generate_report()
            
        elif args.command == 'recheck':
            # Implementation for rechecking specific person
            logger.info(f"Rechecking person {args.person_id}")
            
    except KeyboardInterrupt:
        logger.info("Operation interrupted by user")
    except Exception as e:
        logger.error(f"Operation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 