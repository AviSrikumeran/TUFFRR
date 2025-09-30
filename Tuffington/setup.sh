#!/bin/bash

echo "🚀 Setting up Outlook Outreach Sender"
echo "======================================"

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not installed."
    exit 1
fi

echo "✅ Python 3 found: $(python3 --version)"

# Install dependencies
echo ""
echo "📦 Installing Python dependencies..."
pip3 install -r requirements.txt

# Make scripts executable
echo ""
echo "🔧 Making scripts executable..."
chmod +x outreach_sender.py
chmod +x convert_ria_to_outreach.py
chmod +x demo.py

# Create necessary directories
echo ""
echo "📁 Creating directories..."
mkdir -p previews
mkdir -p logs

echo ""
echo "✅ Setup complete!"
echo "======================================"
echo ""
echo "📋 Next steps:"
echo "1. Edit outreach_config.json with your details"
echo "2. Run: python3 demo.py (for a guided demo)"
echo "3. Or start with: python3 convert_ria_to_outreach.py --help"
echo ""
echo "📚 Read README_outreach.md for full documentation"
echo "======================================" 