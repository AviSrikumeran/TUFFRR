#!/usr/bin/env python3
"""
Outlook (.edu) Outreach Sender
A comprehensive email outreach system for RIA firms with compliance and throttling.
"""

import argparse
import csv
import json
import logging
import os
import random
import re
import smtplib
import time
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
import hashlib
import sys
from dataclasses import dataclass, asdict
from email.utils import parseaddr
import tempfile
import shutil

# Optional Microsoft Graph API support
try:
    import msal
    import requests
    HAS_GRAPH = True
except ImportError:
    HAS_GRAPH = False

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('outreach_sender.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Status constants
class Status:
    PENDING = "PENDING"
    DRAFTED = "DRAFTED"
    SENT = "SENT"
    BOUNCED = "BOUNCED"
    REPLIED = "REPLIED"
    UNSUB = "UNSUB"
    SKIPPED_DUP = "SKIPPED_DUP"
    SKIPPED_INVALID = "SKIPPED_INVALID"
    ERROR = "ERROR"

@dataclass
class OutreachRecord:
    """Represents a single outreach record"""
    FirmName: str = ""
    ContactName: str = ""
    Email: str = ""
    City: str = ""
    State: str = ""
    Website: str = ""
    Notes: str = ""
    Status: str = Status.PENDING
    DraftedAt: str = ""
    SentAt: str = ""
    FollowUpDueAt: str = ""
    LastEventAt: str = ""
    Attempts: str = "0"
    MessageId: str = ""
    LastError: str = ""

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> 'OutreachRecord':
        # Handle missing columns gracefully
        defaults = cls()
        for key, value in data.items():
            if hasattr(defaults, key):
                setattr(defaults, key, str(value) if value is not None else "")
        return defaults

class EmailValidator:
    """Validates email addresses"""
    
    EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    
    @classmethod
    def is_valid(cls, email: str) -> bool:
        if not email or not email.strip():
            return False
        return bool(cls.EMAIL_REGEX.match(email.strip()))

class ComplianceManager:
    """Manages compliance features like do-not-contact lists and footers"""
    
    def __init__(self, do_not_contact_file: str = "do_not_contact.csv"):
        self.do_not_contact_file = do_not_contact_file
        self.do_not_contact_set = self._load_do_not_contact()
    
    def _load_do_not_contact(self) -> Set[str]:
        """Load do-not-contact emails from file"""
        emails = set()
        if os.path.exists(self.do_not_contact_file):
            try:
                with open(self.do_not_contact_file, 'r', newline='') as f:
                    reader = csv.reader(f)
                    next(reader, None)  # Skip header
                    for row in reader:
                        if row:
                            emails.add(row[0].strip().lower())
            except Exception as e:
                logger.warning(f"Could not load do-not-contact file: {e}")
        return emails
    
    def add_to_do_not_contact(self, email: str, reason: str = ""):
        """Add email to do-not-contact list"""
        email = email.strip().lower()
        if email not in self.do_not_contact_set:
            self.do_not_contact_set.add(email)
            # Append to file
            file_exists = os.path.exists(self.do_not_contact_file)
            try:
                with open(self.do_not_contact_file, 'a', newline='') as f:
                    writer = csv.writer(f)
                    if not file_exists:
                        writer.writerow(['Email', 'Reason', 'AddedAt'])
                    writer.writerow([email, reason, datetime.now().isoformat()])
                logger.info(f"Added {email} to do-not-contact list: {reason}")
            except Exception as e:
                logger.error(f"Could not update do-not-contact file: {e}")
    
    def is_do_not_contact(self, email: str) -> bool:
        """Check if email is in do-not-contact list"""
        return email.strip().lower() in self.do_not_contact_set
    
    def get_compliance_footer(self, sender_name: str, sender_address: str) -> str:
        """Generate compliance footer"""
        return f"""

---
This message was sent by {sender_name}
{sender_address}

To opt out of future communications, reply with "STOP" in the subject line.
This is a one-time outreach regarding potential business opportunities.
"""

class ThrottleManager:
    """Manages email sending throttling for .edu compliance"""
    
    def __init__(self, daily_limit: int = 40, batch_size: int = 5):
        self.daily_limit = daily_limit
        self.batch_size = batch_size
        self.sends_today = 0
        self.batch_count = 0
        self.last_send_time = 0
        self.bounces_last_50 = []
        self.consecutive_errors = 0
    
    def can_send(self) -> Tuple[bool, str]:
        """Check if we can send another email"""
        if self.sends_today >= self.daily_limit:
            return False, f"Daily limit reached ({self.daily_limit})"
        
        # Check bounce rate
        if len(self.bounces_last_50) >= 50:
            bounce_rate = sum(self.bounces_last_50) / len(self.bounces_last_50)
            if bounce_rate > 0.05:  # 5%
                return False, f"Bounce rate too high: {bounce_rate:.1%}"
        
        return True, ""
    
    def record_send(self, success: bool, bounced: bool = False):
        """Record a send attempt"""
        self.sends_today += 1
        self.batch_count += 1
        
        # Track bounces for rate limiting
        self.bounces_last_50.append(1 if bounced else 0)
        if len(self.bounces_last_50) > 50:
            self.bounces_last_50.pop(0)
        
        # Track consecutive errors
        if success:
            self.consecutive_errors = 0
        else:
            self.consecutive_errors += 1
    
    def get_delay(self) -> float:
        """Get delay before next send"""
        # Base delay: 30-90 seconds per email
        base_delay = random.uniform(30, 90)
        
        # Batch delay: 5-10 minutes between batches
        if self.batch_count >= self.batch_size:
            self.batch_count = 0
            batch_delay = random.uniform(300, 600)  # 5-10 minutes
            return base_delay + batch_delay
        
        # Exponential backoff on consecutive errors
        if self.consecutive_errors > 0:
            backoff = min(300, 30 * (2 ** self.consecutive_errors))  # Max 5 minutes
            return base_delay + backoff
        
        return base_delay

class OutboxLogger:
    """Manages append-only outbox logging"""
    
    def __init__(self, log_file: str = "outbox_log.csv"):
        self.log_file = log_file
        self._ensure_log_file()
    
    def _ensure_log_file(self):
        """Ensure log file exists with headers"""
        if not os.path.exists(self.log_file):
            with open(self.log_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'Timestamp', 'Email', 'FirmName', 'Status', 'MessageId', 
                    'Error', 'Attempts', 'Mode'
                ])
    
    def log_attempt(self, record: OutreachRecord, status: str, message_id: str = "", 
                   error: str = "", mode: str = ""):
        """Log an outreach attempt"""
        try:
            with open(self.log_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    datetime.now().isoformat(),
                    record.Email,
                    record.FirmName,
                    status,
                    message_id,
                    error,
                    record.Attempts,
                    mode
                ])
        except Exception as e:
            logger.error(f"Could not write to outbox log: {e}")

class EmailTemplate:
    """Manages email templates"""
    
    @staticmethod
    def generate_subject(firm_name: str, contact_name: str = "") -> str:
        """Generate email subject"""
        if contact_name:
            return f"Partnership Opportunity - {firm_name}"
        else:
            return f"Business Partnership Inquiry - {firm_name}"
    
    @staticmethod
    def generate_body(record: OutreachRecord, sender_name: str, sender_title: str = "") -> str:
        """Generate email body"""
        contact_greeting = f"Dear {record.ContactName}," if record.ContactName else "Dear Team,"
        
        location_info = ""
        if record.City and record.State:
            location_info = f" in {record.City}, {record.State}"
        
        website_mention = ""
        if record.Website:
            website_mention = f" I came across your website ({record.Website}) and was impressed by your approach."
        
        body = f"""{contact_greeting}

I hope this message finds you well. I'm {sender_name}{f', {sender_title}' if sender_title else ''}, and I'm reaching out regarding potential partnership opportunities with {record.FirmName}{location_info}.

{website_mention}

I believe there may be synergies between our organizations that could be mutually beneficial. I'd welcome the opportunity to discuss how we might collaborate or support each other's growth.

Would you be open to a brief conversation in the coming weeks? I'm happy to work around your schedule.

Thank you for your time and consideration.

Best regards,
{sender_name}"""
        
        return body

class OutlookSender:
    """Main outreach sender class"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.compliance = ComplianceManager()
        self.throttle = ThrottleManager(
            daily_limit=config.get('daily_limit', 40),
            batch_size=config.get('batch_size', 5)
        )
        self.outbox_logger = OutboxLogger()
        self.stats = {
            'processed': 0,
            'drafted': 0,
            'sent': 0,
            'skipped_dup': 0,
            'skipped_invalid': 0,
            'skipped_dnc': 0,
            'bounced': 0,
            'errors': 0
        }
        self.processed_emails = set()
        
    def load_csv(self, csv_path: str) -> List[OutreachRecord]:
        """Load records from CSV file"""
        records = []
        try:
            with open(csv_path, 'r', newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    record = OutreachRecord.from_dict(row)
                    records.append(record)
            logger.info(f"Loaded {len(records)} records from {csv_path}")
        except Exception as e:
            logger.error(f"Could not load CSV file {csv_path}: {e}")
            raise
        return records
    
    def save_csv(self, records: List[OutreachRecord], csv_path: str):
        """Save records to CSV file atomically"""
        temp_path = csv_path + '.tmp'
        try:
            with open(temp_path, 'w', newline='', encoding='utf-8') as f:
                if records:
                    writer = csv.DictWriter(f, fieldnames=records[0].to_dict().keys())
                    writer.writeheader()
                    for record in records:
                        writer.writerow(record.to_dict())
            
            # Atomic replace
            shutil.move(temp_path, csv_path)
            logger.info(f"Saved {len(records)} records to {csv_path}")
        except Exception as e:
            logger.error(f"Could not save CSV file {csv_path}: {e}")
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise
    
    def validate_record(self, record: OutreachRecord) -> Tuple[bool, str]:
        """Validate a single record"""
        # Check required fields
        if not record.FirmName.strip():
            return False, "Missing firm name"
        
        if not record.Email.strip():
            return False, "Missing email"
        
        # Validate email format
        if not EmailValidator.is_valid(record.Email):
            return False, "Invalid email format"
        
        # Check do-not-contact list
        if self.compliance.is_do_not_contact(record.Email):
            return False, "Email in do-not-contact list"
        
        return True, ""
    
    def create_draft(self, record: OutreachRecord, mode: str = "draft") -> Tuple[bool, str, str]:
        """Create email draft or send email"""
        try:
            subject = EmailTemplate.generate_subject(record.FirmName, record.ContactName)
            body = EmailTemplate.generate_body(
                record, 
                self.config.get('sender_name', 'Student Researcher'),
                self.config.get('sender_title', '')
            )
            
            # Add compliance footer
            footer = self.compliance.get_compliance_footer(
                self.config.get('sender_name', 'Student Researcher'),
                self.config.get('sender_address', 'University Address')
            )
            body += footer
            
            if mode == "draft":
                # Create draft (implementation depends on email provider)
                message_id = self._create_outlook_draft(record.Email, subject, body)
                return True, message_id, ""
            else:
                # Send email
                message_id = self._send_email(record.Email, subject, body)
                return True, message_id, ""
                
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Failed to create draft/send for {record.Email}: {error_msg}")
            return False, "", error_msg
    
    def _create_outlook_draft(self, to_email: str, subject: str, body: str) -> str:
        """Create Outlook draft (placeholder - implement based on your setup)"""
        # This would integrate with Microsoft Graph API or SMTP
        # For now, save to previews folder in dry-run mode
        if self.config.get('dry_run', False):
            previews_dir = Path("previews")
            previews_dir.mkdir(exist_ok=True)
            
            # Create a safe filename
            safe_email = re.sub(r'[^\w\-_.]', '_', to_email)
            filename = previews_dir / f"draft_{safe_email}_{int(time.time())}.txt"
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"To: {to_email}\n")
                f.write(f"Subject: {subject}\n\n")
                f.write(body)
            
            return f"draft_{int(time.time())}"
        
        # Implement actual Outlook integration here
        return f"draft_{int(time.time())}"
    
    def _send_email(self, to_email: str, subject: str, body: str) -> str:
        """Send email via SMTP or Graph API"""
        # Placeholder implementation
        # In real implementation, integrate with your email provider
        return f"msg_{int(time.time())}"
    
    def process_records(self, records: List[OutreachRecord], mode: str = "draft", 
                       limit: Optional[int] = None, resume: bool = False) -> List[OutreachRecord]:
        """Process all records"""
        if resume:
            # Skip already processed records
            records = [r for r in records if r.Status == Status.PENDING]
        
        if limit:
            records = records[:limit]
        
        logger.info(f"Processing {len(records)} records in {mode} mode")
        
        for i, record in enumerate(records):
            if not self.throttle.can_send()[0] and mode == "send":
                logger.warning("Throttle limit reached, stopping")
                break
            
            self.stats['processed'] += 1
            
            # Check for duplicates in this session
            email_key = record.Email.lower().strip()
            if email_key in self.processed_emails:
                record.Status = Status.SKIPPED_DUP
                record.LastError = "Duplicate in current session"
                record.LastEventAt = datetime.now().isoformat()
                self.stats['skipped_dup'] += 1
                continue
            
            # Validate record
            is_valid, error_msg = self.validate_record(record)
            if not is_valid:
                if "do-not-contact" in error_msg:
                    record.Status = Status.SKIPPED_DUP  # Treat as duplicate
                    self.stats['skipped_dnc'] += 1
                else:
                    record.Status = Status.SKIPPED_INVALID
                    self.stats['skipped_invalid'] += 1
                
                record.LastError = error_msg
                record.LastEventAt = datetime.now().isoformat()
                continue
            
            # Process the record
            try:
                success, message_id, error = self.create_draft(record, mode)
                
                if success:
                    if mode == "draft":
                        record.Status = Status.DRAFTED
                        record.DraftedAt = datetime.now().isoformat()
                        self.stats['drafted'] += 1
                    else:
                        record.Status = Status.SENT
                        record.SentAt = datetime.now().isoformat()
                        # Schedule follow-up in 7 days
                        follow_up_date = datetime.now() + timedelta(days=7)
                        record.FollowUpDueAt = follow_up_date.isoformat()
                        self.stats['sent'] += 1
                        self.throttle.record_send(True)
                    
                    record.MessageId = message_id
                    record.Attempts = str(int(record.Attempts or "0") + 1)
                    record.LastEventAt = datetime.now().isoformat()
                    record.LastError = ""
                    
                    self.processed_emails.add(email_key)
                    
                    # Log the attempt
                    self.outbox_logger.log_attempt(record, record.Status, message_id, "", mode)
                    
                else:
                    record.Status = Status.ERROR
                    record.LastError = error
                    record.LastEventAt = datetime.now().isoformat()
                    record.Attempts = str(int(record.Attempts or "0") + 1)
                    self.stats['errors'] += 1
                    
                    if mode == "send":
                        self.throttle.record_send(False)
                    
                    # Log the error
                    self.outbox_logger.log_attempt(record, record.Status, "", error, mode)
                
            except Exception as e:
                record.Status = Status.ERROR
                record.LastError = str(e)
                record.LastEventAt = datetime.now().isoformat()
                record.Attempts = str(int(record.Attempts or "0") + 1)
                self.stats['errors'] += 1
                
                logger.error(f"Unexpected error processing {record.Email}: {e}")
                
                # Log the error
                self.outbox_logger.log_attempt(record, record.Status, "", str(e), mode)
            
            # Apply throttling delay
            if mode == "send" and i < len(records) - 1:
                delay = self.throttle.get_delay()
                logger.info(f"Throttling: waiting {delay:.1f} seconds...")
                time.sleep(delay)
        
        return records
    
    def print_summary(self, records: List[OutreachRecord]):
        """Print run summary"""
        print("\n" + "="*60)
        print("OUTREACH SUMMARY")
        print("="*60)
        
        # Status counts
        print(f"📊 Processed: {self.stats['processed']}")
        print(f"📝 Drafted: {self.stats['drafted']}")
        print(f"📧 Sent: {self.stats['sent']}")
        print(f"⏭️  Skipped (Duplicate): {self.stats['skipped_dup']}")
        print(f"❌ Skipped (Invalid): {self.stats['skipped_invalid']}")
        print(f"🚫 Skipped (Do Not Contact): {self.stats['skipped_dnc']}")
        print(f"💥 Errors: {self.stats['errors']}")
        
        # Sample errors
        error_records = [r for r in records if r.Status == Status.ERROR]
        if error_records:
            print(f"\n🔍 Sample Errors:")
            for record in error_records[:3]:
                print(f"   • {record.Email}: {record.LastError}")
        
        # Next follow-ups
        follow_up_records = [r for r in records if r.FollowUpDueAt and r.Status == Status.SENT]
        follow_up_records.sort(key=lambda x: x.FollowUpDueAt)
        
        if follow_up_records:
            print(f"\n📅 Next 10 Follow-ups Due:")
            for record in follow_up_records[:10]:
                due_date = datetime.fromisoformat(record.FollowUpDueAt).strftime('%Y-%m-%d')
                print(f"   • {due_date}: {record.FirmName} ({record.Email})")
        
        print("="*60)

def main():
    parser = argparse.ArgumentParser(description="Outlook (.edu) Outreach Sender")
    parser.add_argument("--csv", required=True, help="Path to CSV file with firm data")
    parser.add_argument("--mode", choices=["draft", "send"], default="draft", 
                       help="Mode: create drafts or send emails")
    parser.add_argument("--limit", type=int, help="Limit number of records to process")
    parser.add_argument("--resume", action="store_true", 
                       help="Resume processing (skip already processed records)")
    parser.add_argument("--tags", help="Additional tags for categorization")
    parser.add_argument("--dry-run", action="store_true", 
                       help="Dry run mode (save drafts to previews folder)")
    parser.add_argument("--config", help="Path to configuration file")
    
    args = parser.parse_args()
    
    # Load configuration
    config = {
        'sender_name': 'Your Name',
        'sender_title': 'Student Researcher',
        'sender_address': 'Your University\nYour Address\nCity, State ZIP',
        'daily_limit': 40,
        'batch_size': 5,
        'dry_run': args.dry_run
    }
    
    if args.config and os.path.exists(args.config):
        try:
            with open(args.config, 'r') as f:
                config.update(json.load(f))
        except Exception as e:
            logger.warning(f"Could not load config file: {e}")
    
    # Initialize sender
    sender = OutlookSender(config)
    
    try:
        # Load records
        records = sender.load_csv(args.csv)
        
        # Process records
        processed_records = sender.process_records(
            records, 
            mode=args.mode, 
            limit=args.limit, 
            resume=args.resume
        )
        
        # Save updated records
        sender.save_csv(processed_records, args.csv)
        
        # Print summary
        sender.print_summary(processed_records)
        
    except KeyboardInterrupt:
        logger.info("Process interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 