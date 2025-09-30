#!/bin/bash

echo "🚀 Setting up Tuffington Contact Intelligence System"
echo "=================================================="

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not installed."
    exit 1
fi

echo "✅ Python 3 found: $(python3 --version)"

# Install Python dependencies
echo ""
echo "📦 Installing Python dependencies..."
pip3 install -r tuffington_requirements.txt

# Download spaCy model
echo ""
echo "🧠 Downloading spaCy English model..."
python3 -m spacy download en_core_web_sm

# Make scripts executable
echo ""
echo "🔧 Making scripts executable..."
chmod +x tuffington.py
chmod +x convert_ria_to_outreach.py
chmod +x tuffington_outreach.py

# Create necessary directories
echo ""
echo "📁 Creating directories..."
mkdir -p logs
mkdir -p exports
mkdir -p cache

# Initialize database
echo ""
echo "🗄️ Initializing database..."
python3 -c "
from tuffington import TuffingtonDB
db = TuffingtonDB()
print('✅ Database initialized successfully')
"

# Test configuration
echo ""
echo "⚙️ Testing configuration..."
if [ -f "tuffington_config.json" ]; then
    echo "✅ Configuration file found"
else
    echo "⚠️  Configuration file not found - using defaults"
fi

echo ""
echo "✅ Tuffington setup complete!"
echo "=================================================="
echo ""
echo "📋 Next steps:"
echo "1. Edit tuffington_config.json with your OpenAI API key"
echo "2. Review seeds.csv and add your target URLs"
echo "3. Run: python3 tuffington.py crawl --seeds seeds.csv --depth 1"
echo "4. Run: python3 tuffington.py classify --gpt on"
echo "5. Run: python3 tuffington.py export --format xlsx"
echo ""
echo "📚 Read README_tuffington.md for full documentation"
echo "📊 Run: python3 tuffington.py report (for status)"
echo "==================================================" 