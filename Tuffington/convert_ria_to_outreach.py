#!/usr/bin/env python3
"""
Convert RIA CSV data to outreach format
"""

import argparse
import csv
import re
from pathlib import Path

def extract_contact_info(name, website, all_urls):
    """Extract potential contact information from RIA data"""
    contact_name = ""
    email = ""
    
    # Try to extract email from URLs
    if all_urls:
        # Look for email patterns in URLs or text
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        emails = re.findall(email_pattern, all_urls)
        if emails:
            email = emails[0]  # Take first email found
    
    # If no email found, construct a generic one from website
    if not email and website:
        domain = website.replace('http://', '').replace('https://', '').replace('www.', '').split('/')[0]
        if domain and '.' in domain:
            # Common generic email patterns
            generic_emails = [
                f"info@{domain}",
                f"contact@{domain}",
                f"hello@{domain}"
            ]
            email = generic_emails[0]  # Default to info@
    
    return contact_name, email

def convert_ria_to_outreach(input_file, output_file, limit=None):
    """Convert RIA CSV to outreach format"""
    
    # Output columns for outreach
    outreach_columns = [
        'FirmName', 'ContactName', 'Email', 'City', 'State_Province', 
        'Website', 'Notes', 'Status', 'DraftedAt', 'SentAt', 
        'FollowUpDueAt', 'LastEventAt', 'Attempts', 'MessageId', 'LastError'
    ]
    
    converted_count = 0
    
    with open(input_file, 'r', newline='', encoding='utf-8') as infile, \
         open(output_file, 'w', newline='', encoding='utf-8') as outfile:
        
        reader = csv.DictReader(infile)
        writer = csv.DictWriter(outfile, fieldnames=outreach_columns)
        writer.writeheader()
        
        for row in reader:
            if limit and converted_count >= limit:
                break
                
            # Skip if no name or if name is too generic
            name = (row.get('Name', '') or '').strip()
            if not name or len(name) < 3:
                continue
            
            # Extract contact info
            website = (row.get('Website', '') or '').strip()
            all_urls = (row.get('AllURLs', '') or '').strip()
            
            contact_name, email = extract_contact_info(name, website, all_urls)
            
            # Skip if we couldn't generate an email
            if not email:
                continue
            
            # Build notes from available data
            notes_parts = []
            if row.get('Phone'):
                notes_parts.append(f"Phone: {row['Phone']}")
            if row.get('Address'):
                notes_parts.append(f"Address: {row['Address']}")
            if len(all_urls.split(';')) > 1:
                notes_parts.append("Multiple online presence")
            
            notes = "; ".join(notes_parts)
            
            # Create outreach record
            outreach_record = {
                'FirmName': name,
                'ContactName': contact_name,
                'Email': email,
                'City': (row.get('City', '') or '').strip(),
                'State_Province': (row.get('State_Province', '') or '').strip(),
                'Website': website,
                'Notes': notes,
                'Status': 'PENDING',
                'DraftedAt': '',
                'SentAt': '',
                'FollowUpDueAt': '',
                'LastEventAt': '',
                'Attempts': '0',
                'MessageId': '',
                'LastError': ''
            }
            
            writer.writerow(outreach_record)
            converted_count += 1
    
    print(f"✅ Converted {converted_count} RIA firms to outreach format")
    print(f"📄 Output saved to: {output_file}")
    return converted_count

def main():
    parser = argparse.ArgumentParser(description="Convert RIA CSV to outreach format")
    parser.add_argument("input", help="Input RIA CSV file")
    parser.add_argument("output", help="Output outreach CSV file")
    parser.add_argument("--limit", type=int, help="Limit number of records to convert")
    
    args = parser.parse_args()
    
    # Check input file exists
    if not Path(args.input).exists():
        print(f"❌ Input file not found: {args.input}")
        return 1
    
    try:
        convert_ria_to_outreach(args.input, args.output, args.limit)
        return 0
    except Exception as e:
        print(f"❌ Error converting file: {e}")
        return 1

if __name__ == "__main__":
    exit(main()) 