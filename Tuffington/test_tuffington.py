#!/usr/bin/env python3
"""
Simple Tuffington Test - Shows exactly what the system does
"""

import os
import sys
from pathlib import Path

def show_file_locations():
    """Show where all files will be saved"""
    current_dir = Path.cwd()
    print("🗂️  FILE LOCATIONS ON YOUR PC:")
    print("="*50)
    print(f"📁 Main folder: {current_dir}")
    print(f"📊 Database will be: {current_dir}/tuffington.db")
    print(f"📋 Contacts export: {current_dir}/tuffington_contacts_YYYYMMDD_HHMMSS.xlsx")
    print(f"📝 Logs folder: {current_dir}/logs/")
    print(f"💾 Cache folder: {current_dir}/cache/")
    print("="*50)

def test_basic_functionality():
    """Test that core components work"""
    print("\n🧪 TESTING CORE COMPONENTS:")
    print("="*50)
    
    # Test 1: Can we import the modules?
    try:
        import requests
        print("✅ Web crawling library (requests) - OK")
    except ImportError:
        print("❌ Missing: pip install requests")
        return False
    
    try:
        from bs4 import BeautifulSoup
        print("✅ HTML parsing library (beautifulsoup4) - OK") 
    except ImportError:
        print("❌ Missing: pip install beautifulsoup4")
        return False
    
    try:
        import spacy
        print("✅ Natural language processing (spacy) - OK")
    except ImportError:
        print("❌ Missing: pip install spacy")
        return False
    
    try:
        nlp = spacy.load("en_core_web_sm")
        print("✅ English language model - OK")
    except OSError:
        print("❌ Missing: python -m spacy download en_core_web_sm")
        return False
    
    try:
        import pandas
        print("✅ Data processing (pandas) - OK")
    except ImportError:
        print("❌ Missing: pip install pandas")
        return False
    
    return True

def test_email_extraction():
    """Test email extraction on sample text"""
    print("\n📧 TESTING EMAIL EXTRACTION:")
    print("="*50)
    
    # Sample HTML content (like what we'd find on a university page)
    sample_html = """
    <div class="faculty-member">
        <h3>Dr. John Smith</h3>
        <p>Professor of Computer Science</p>
        <p>Email: john.smith@mit.edu</p>
        <p>Research: Machine Learning, Optimization</p>
    </div>
    
    <div class="faculty-member">
        <h3>Sarah Johnson</h3>
        <p>Associate Professor</p>
        <p>Contact: s.johnson [at] stanford [dot] edu</p>
        <p>Focus: Quantitative Finance</p>
    </div>
    """
    
    try:
        from bs4 import BeautifulSoup
        import re
        
        soup = BeautifulSoup(sample_html, 'html.parser')
        text = soup.get_text()
        
        # Email patterns
        email_patterns = [
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            r'\b[A-Za-z0-9._%+-]+\s*\[at\]\s*[A-Za-z0-9.-]+\s*\[dot\]\s*[A-Z|a-z]{2,}\b',
        ]
        
        emails_found = []
        for pattern in email_patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                # De-obfuscate
                email = match.replace('[at]', '@').replace('[dot]', '.').replace(' ', '')
                emails_found.append(email)
        
        print(f"📝 Sample text processed:")
        print(f"   Found {len(emails_found)} emails:")
        for email in emails_found:
            print(f"   ✅ {email}")
        
        return len(emails_found) > 0
        
    except Exception as e:
        print(f"❌ Email extraction test failed: {e}")
        return False

def test_name_extraction():
    """Test name extraction"""
    print("\n👤 TESTING NAME EXTRACTION:")
    print("="*50)
    
    try:
        import spacy
        nlp = spacy.load("en_core_web_sm")
        
        sample_text = "Dr. John Smith is a Professor of Computer Science. Sarah Johnson works in quantitative finance."
        
        doc = nlp(sample_text)
        names_found = []
        
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                names_found.append(ent.text)
        
        print(f"📝 Sample text: '{sample_text}'")
        print(f"   Found {len(names_found)} names:")
        for name in names_found:
            print(f"   ✅ {name}")
        
        return len(names_found) > 0
        
    except Exception as e:
        print(f"❌ Name extraction test failed: {e}")
        return False

def show_sample_output():
    """Show what the final output looks like"""
    print("\n📊 SAMPLE OUTPUT FORMAT:")
    print("="*50)
    
    sample_data = [
        {
            "FirstName": "John",
            "LastName": "Smith", 
            "Email": "john.smith@mit.edu",
            "RoleTitle": "Professor",
            "Org": "MIT",
            "Dept": "Computer Science",
            "Category": "Professor",
            "Subcategory": "CS",
            "Topics": "machine learning; optimization",
            "RelevanceToMe": "Leading ML researcher with finance applications, strong industry connections.",
            "RelevanceScore": 85,
            "Confidence": 95,
            "SourceURL": "https://www.mit.edu/people/"
        },
        {
            "FirstName": "Sarah",
            "LastName": "Johnson",
            "Email": "s.johnson@stanford.edu", 
            "RoleTitle": "Associate Professor",
            "Org": "Stanford",
            "Dept": "Management Science",
            "Category": "Professor",
            "Subcategory": "Finance",
            "Topics": "quantitative finance; risk management",
            "RelevanceToMe": "Expert in quantitative finance methods, valuable for networking in academia.",
            "RelevanceScore": 78,
            "Confidence": 92,
            "SourceURL": "https://www.stanford.edu/faculty/"
        }
    ]
    
    print("📋 Excel file will contain these columns:")
    print("-" * 80)
    print(f"{'FirstName':<12} {'LastName':<12} {'Email':<25} {'RoleTitle':<15} {'Org':<10} {'RelevanceScore':<8}")
    print("-" * 80)
    
    for person in sample_data:
        print(f"{person['FirstName']:<12} {person['LastName']:<12} {person['Email']:<25} {person['RoleTitle']:<15} {person['Org']:<10} {person['RelevanceScore']:<8}")
    
    print("-" * 80)
    print(f"📊 Total contacts: {len(sample_data)}")
    print(f"✅ Ready for outreach: {len([p for p in sample_data if p['RelevanceScore'] >= 70])}")

def main():
    print("🚀 TUFFINGTON SYSTEM TEST")
    print("="*50)
    print("This test shows you exactly what Tuffington does and where files are saved.")
    print()
    
    # Show file locations
    show_file_locations()
    
    # Test core functionality
    if not test_basic_functionality():
        print("\n❌ SETUP INCOMPLETE - Install missing dependencies first")
        print("Run these commands:")
        print("pip install requests beautifulsoup4 spacy pandas openpyxl")
        print("python -m spacy download en_core_web_sm")
        return
    
    # Test extraction capabilities
    test_email_extraction()
    test_name_extraction()
    
    # Show sample output
    show_sample_output()
    
    print("\n🎯 NEXT STEPS:")
    print("="*50)
    print("1. Add your OpenAI API key to tuffington_config.json")
    print("2. Run: python tuffington.py crawl --seeds seeds.csv --depth 1")
    print("3. Run: python tuffington.py classify --gpt on --budget 10.0")
    print("4. Run: python tuffington.py export --format xlsx")
    print("5. Check your folder for: tuffington_contacts_YYYYMMDD_HHMMSS.xlsx")
    print()
    print("💡 The Excel file will be saved in the same folder as this script!")

if __name__ == "__main__":
    main() 