#!/usr/bin/env python3
"""
Convert Tuffington contact data to outreach format
"""

import argparse
import csv
import sys
from pathlib import Path

def convert_tuffington_to_outreach(input_file, output_file, min_confidence=80, min_relevance=70):
    """Convert Tuffington CSV to outreach format"""
    
    # Output columns for outreach
    outreach_columns = [
        'FirmName', 'ContactName', 'Email', 'City', 'State_Province', 
        'Website', 'Notes', 'Status', 'DraftedAt', 'SentAt', 
        'FollowUpDueAt', 'LastEventAt', 'Attempts', 'MessageId', 'LastError'
    ]
    
    converted_count = 0
    skipped_count = 0
    
    with open(input_file, 'r', newline='', encoding='utf-8') as infile, \
         open(output_file, 'w', newline='', encoding='utf-8') as outfile:
        
        reader = csv.DictReader(infile)
        writer = csv.DictWriter(outfile, fieldnames=outreach_columns)
        writer.writeheader()
        
        for row in reader:
            # Apply quality filters
            confidence = int(row.get('Confidence', 0))
            relevance_score = int(row.get('RelevanceScore', 0))
            email = (row.get('Email', '') or '').strip()
            
            # Skip if doesn't meet quality thresholds
            if confidence < min_confidence or relevance_score < min_relevance or not email:
                skipped_count += 1
                continue
            
            # Build contact name
            first_name = (row.get('FirstName', '') or '').strip()
            last_name = (row.get('LastName', '') or '').strip()
            contact_name = f"{first_name} {last_name}".strip()
            
            # Use organization as firm name
            firm_name = (row.get('Org', '') or '').strip()
            if not firm_name:
                # Fallback to department or "Research Contact"
                firm_name = (row.get('Dept', '') or 'Research Contact').strip()
            
            # Build notes from Tuffington data
            notes_parts = []
            
            # Add role/title
            role_title = (row.get('RoleTitle', '') or '').strip()
            if role_title:
                notes_parts.append(f"Title: {role_title}")
            
            # Add category and subcategory
            category = (row.get('Category', '') or '').strip()
            subcategory = (row.get('Subcategory', '') or '').strip()
            if category:
                cat_note = category
                if subcategory:
                    cat_note += f" ({subcategory})"
                notes_parts.append(f"Category: {cat_note}")
            
            # Add topics
            topics = (row.get('Topics', '') or '').strip()
            if topics:
                notes_parts.append(f"Topics: {topics}")
            
            # Add affiliations
            affiliations = (row.get('Affiliations', '') or '').strip()
            if affiliations:
                notes_parts.append(f"Affiliations: {affiliations}")
            
            # Add relevance info
            relevance_to_me = (row.get('RelevanceToMe', '') or '').strip()
            if relevance_to_me:
                notes_parts.append(f"Relevance: {relevance_to_me}")
            
            # Add quality scores
            notes_parts.append(f"Confidence: {confidence}%, Relevance: {relevance_score}%")
            
            # Add source
            source_url = (row.get('SourceURL', '') or '').strip()
            if source_url:
                notes_parts.append(f"Source: {source_url}")
            
            notes = "; ".join(notes_parts)
            
            # Extract location info
            location = (row.get('Location', '') or '').strip()
            city = ""
            state = ""
            
            if location:
                # Try to parse "City, State" format
                if ',' in location:
                    parts = location.split(',')
                    city = parts[0].strip()
                    if len(parts) > 1:
                        state = parts[1].strip()
                else:
                    city = location
            
            # Use source URL as website if available
            website = source_url
            
            # Create outreach record
            outreach_record = {
                'FirmName': firm_name,
                'ContactName': contact_name,
                'Email': email,
                'City': city,
                'State_Province': state,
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
    
    print(f"✅ Converted {converted_count} Tuffington contacts to outreach format")
    print(f"⏭️  Skipped {skipped_count} contacts (below quality thresholds)")
    print(f"📄 Output saved to: {output_file}")
    
    return converted_count

def filter_by_category(input_file, output_file, categories):
    """Filter contacts by category"""
    categories = [cat.strip().lower() for cat in categories]
    
    filtered_count = 0
    
    with open(input_file, 'r', newline='', encoding='utf-8') as infile, \
         open(output_file, 'w', newline='', encoding='utf-8') as outfile:
        
        reader = csv.DictReader(infile)
        writer = csv.DictWriter(outfile, fieldnames=reader.fieldnames)
        writer.writeheader()
        
        for row in reader:
            category = (row.get('Category', '') or '').strip().lower()
            if category in categories:
                writer.writerow(row)
                filtered_count += 1
    
    print(f"✅ Filtered {filtered_count} contacts matching categories: {', '.join(categories)}")
    return filtered_count

def main():
    parser = argparse.ArgumentParser(description="Convert Tuffington contacts to outreach format")
    parser.add_argument("input", help="Input Tuffington CSV file")
    parser.add_argument("output", help="Output outreach CSV file")
    parser.add_argument("--min-confidence", type=int, default=80, 
                       help="Minimum confidence score (default: 80)")
    parser.add_argument("--min-relevance", type=int, default=70,
                       help="Minimum relevance score (default: 70)")
    parser.add_argument("--categories", nargs='+', 
                       help="Filter by categories (e.g., Professor IndustryResearcher)")
    parser.add_argument("--preview", action="store_true",
                       help="Show preview of first 5 conversions")
    
    args = parser.parse_args()
    
    # Check input file exists
    if not Path(args.input).exists():
        print(f"❌ Input file not found: {args.input}")
        return 1
    
    try:
        # Filter by categories if specified
        input_file = args.input
        if args.categories:
            temp_file = args.input.replace('.csv', '_filtered.csv')
            filter_by_category(args.input, temp_file, args.categories)
            input_file = temp_file
        
        # Convert to outreach format
        count = convert_tuffington_to_outreach(
            input_file, 
            args.output, 
            args.min_confidence, 
            args.min_relevance
        )
        
        # Show preview if requested
        if args.preview and count > 0:
            print(f"\n📋 Preview of {args.output}:")
            print("-" * 80)
            with open(args.output, 'r') as f:
                lines = f.readlines()
                for i, line in enumerate(lines[:6]):  # Header + 5 rows
                    print(f"{i:2d}: {line.strip()}")
            print("-" * 80)
        
        # Clean up temp file
        if args.categories and input_file != args.input:
            Path(input_file).unlink()
        
        print(f"\n💡 Next steps:")
        print(f"   python3 tuffington_outreach.py --csv {args.output} --mode draft --limit 5 --dry-run")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error converting file: {e}")
        return 1

if __name__ == "__main__":
    exit(main()) 