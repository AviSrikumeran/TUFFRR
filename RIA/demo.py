#!/usr/bin/env python3
"""
Demo script for the Outlook Outreach Sender
Shows the complete workflow step by step
"""

import subprocess
import os
import time

def run_command(cmd, description):
    """Run a command and show the output"""
    print(f"\n{'='*60}")
    print(f"🔄 {description}")
    print(f"💻 Command: {cmd}")
    print('='*60)
    
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print("STDERR:", result.stderr)
    
    print(f"✅ Exit code: {result.returncode}")
    return result.returncode == 0

def main():
    print("🚀 OUTLOOK OUTREACH SENDER DEMO")
    print("="*60)
    print("This demo shows the complete outreach workflow:")
    print("1. Convert RIA data to outreach format")
    print("2. Create email previews (dry run)")
    print("3. Create drafts")
    print("4. Show status tracking")
    print("="*60)
    
    input("Press Enter to start the demo...")
    
    # Step 1: Convert RIA data
    success = run_command(
        "python convert_ria_to_outreach.py FIRMS/ria_firms_complete.csv demo_firms.csv --limit 20",
        "Converting RIA data to outreach format (20 firms)"
    )
    
    if not success:
        print("❌ Conversion failed!")
        return
    
    input("\nPress Enter to continue...")
    
    # Step 2: Dry run to create previews
    run_command(
        "python outreach_sender.py --csv demo_firms.csv --mode draft --limit 5 --dry-run --config outreach_config.json",
        "Creating email previews (dry run mode)"
    )
    
    input("\nPress Enter to view a sample email...")
    
    # Show a sample email
    preview_files = [f for f in os.listdir("previews") if f.startswith("draft_")]
    if preview_files:
        sample_file = f"previews/{preview_files[0]}"
        print(f"\n📧 SAMPLE EMAIL PREVIEW ({sample_file}):")
        print("-" * 60)
        with open(sample_file, 'r') as f:
            print(f.read())
        print("-" * 60)
    
    input("\nPress Enter to continue with draft creation...")
    
    # Step 3: Create actual drafts
    run_command(
        "python outreach_sender.py --csv demo_firms.csv --mode draft --limit 10 --config outreach_config.json",
        "Creating email drafts (10 firms)"
    )
    
    input("\nPress Enter to view the updated CSV status...")
    
    # Step 4: Show updated CSV
    print("\n📊 UPDATED CSV STATUS:")
    print("-" * 60)
    result = subprocess.run("head -5 demo_firms.csv", shell=True, capture_output=True, text=True)
    print(result.stdout)
    print("-" * 60)
    
    # Step 5: Show logs
    input("\nPress Enter to view the outbox log...")
    
    if os.path.exists("outbox_log.csv"):
        print("\n📝 OUTBOX LOG:")
        print("-" * 60)
        result = subprocess.run("cat outbox_log.csv", shell=True, capture_output=True, text=True)
        print(result.stdout)
        print("-" * 60)
    
    print("\n🎉 DEMO COMPLETE!")
    print("="*60)
    print("Key files created:")
    print("• demo_firms.csv - Your outreach checklist")
    print("• previews/ - Email previews")
    print("• outbox_log.csv - Complete activity log")
    print("• outreach_sender.log - System logs")
    print("• do_not_contact.csv - Compliance list (if any bounces/unsubscribes)")
    print("="*60)
    print("\n💡 Next steps:")
    print("1. Update outreach_config.json with your details")
    print("2. Test with --mode send --limit 5 for actual sending")
    print("3. Use --resume to continue where you left off")
    print("4. Monitor bounce rates and follow-ups")
    print("="*60)

if __name__ == "__main__":
    main() 