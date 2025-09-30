#!/usr/bin/env python3
import pandas as pd
import sys

def create_master_list():
    print("📊 Loading RIA data...")
    try:
        # Load the RIA data
        df = pd.read_csv('FIRMS/ria_firms_complete.csv')
        print(f"✅ Loaded {len(df)} firms")
        
        # Create quality scoring (simpler approach)
        print("🔍 Scoring contacts...")
        df = df.fillna('')  # Replace NaN with empty strings
        
        # Simple quality score
        df['QualityScore'] = (
            (df['Website'] != '').astype(int) * 3 +
            (df['Email'] != '').astype(int) * 2 +
            (df['Phone'] != '').astype(int) * 2 +
            (df['LinkedIn'] != '').astype(int) * 2 +
            (df['Address'] != '').astype(int) * 1 +
            (df['City'] != '').astype(int) * 1
        )
        
        # Filter for minimum quality (score >= 4)
        quality_firms = df[df['QualityScore'] >= 4].copy()
        print(f"✅ Found {len(quality_firms)} high-quality firms")
        
        # Sort by quality and take top 100
        top_100 = quality_firms.nlargest(100, 'QualityScore').copy()
        
        # Create clean master list
        master_data = []
        for idx, row in top_100.iterrows():
            contact = {
                'Rank': len(master_data) + 1,
                'Company': str(row['Name'])[:60] if row['Name'] else 'Unknown',
                'Website': str(row['Website']) if row['Website'] else '',
                'Email': str(row['Email']) if row['Email'] else '',
                'Phone': str(row['Phone']) if row['Phone'] else '',
                'LinkedIn': str(row['LinkedIn']) if row['LinkedIn'] else '',
                'Twitter': str(row['Twitter_X']) if row['Twitter_X'] else '',
                'City': str(row['City']) if row['City'] else '',
                'State': str(row['State_Province']) if row['State_Province'] else '',
                'Address': str(row['Address']) if row['Address'] else '',
                'QualityScore': int(row['QualityScore'])
            }
            master_data.append(contact)
        
        # Convert to DataFrame
        master_df = pd.DataFrame(master_data)
        
        # Save to Excel
        output_file = 'MASTER_CONTACT_LIST_100.xlsx'
        master_df.to_excel(output_file, index=False, engine='openpyxl')
        
        print("\n🎯 TOP 10 PREVIEW:")
        print("=" * 80)
        for i in range(min(10, len(master_data))):
            contact = master_data[i]
            print(f"{contact['Rank']:2d}. {contact['Company']}")
            if contact['Website']: 
                print(f"    🌐 {contact['Website']}")
            if contact['Email']: 
                print(f"    📧 {contact['Email']}")
            if contact['Phone']: 
                print(f"    📞 {contact['Phone']}")
            if contact['LinkedIn']: 
                print(f"    💼 LinkedIn")
            print(f"    📍 {contact['City']}, {contact['State']}")
            print(f"    📊 Quality Score: {contact['QualityScore']}")
            print()
        
        print(f"✅ SUCCESS: Created master list with {len(master_data)} contacts")
        print(f"📁 Saved to: {output_file}")
        print(f"📍 Location: /Users/avinashsri/Desktop/TUFFRR/RIA/{output_file}")
        
        return output_file
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

if __name__ == "__main__":
    create_master_list() 