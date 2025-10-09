#!/bin/bash
# 🧹 Automated Cleanup Script for v0MT5test
# This script will clean up old files and save ~30MB of space

echo "🧹 Starting cleanup of v0MT5test folder..."
echo ""

# Change to script directory
cd "$(dirname "$0")"

# Count files before
FILES_BEFORE=$(find . -type f | wc -l | tr -d ' ')
SIZE_BEFORE=$(du -sh . | awk '{print $1}')

echo "📊 BEFORE:"
echo "   Files: $FILES_BEFORE"
echo "   Size: $SIZE_BEFORE"
echo ""

# Ask for confirmation
read -p "🚨 This will delete old files. Create backup first? (y/n): " -n 1 -r
echo ""
if [[ $REPLY =~ ^[Yy]$ ]]
then
    echo "💾 Creating backup..."
    cd ..
    tar -czf "v0MT5test_BACKUP_$(date +%Y%m%d_%H%M%S).tar.gz" v0MT5test/
    echo "✅ Backup created: v0MT5test_BACKUP_$(date +%Y%m%d_%H%M%S).tar.gz"
    cd v0MT5test
    echo ""
fi

read -p "📝 Proceed with cleanup? (y/n): " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Yy]$ ]]
then
    echo "❌ Cleanup cancelled."
    exit 0
fi

echo ""
echo "🗑️ Deleting old EA versions..."
rm -f NY_London_FVG_EA.mq5 2>/dev/null && echo "   ✓ Deleted NY_London_FVG_EA.mq5"
rm -f NY_London_FVG_EA_RELAXED.mq5 2>/dev/null && echo "   ✓ Deleted NY_London_FVG_EA_RELAXED.mq5"
rm -f FVG_Visual_Indicator.mq5 2>/dev/null && echo "   ✓ Deleted FVG_Visual_Indicator.mq5"
rm -f SWING_FALLBACK_IMPROVED.mq5 2>/dev/null && echo "   ✓ Deleted SWING_FALLBACK_IMPROVED.mq5"

echo ""
echo "🌐 Removing website project files..."
rm -rf tuffrr-web/ 2>/dev/null && echo "   ✓ Deleted tuffrr-web/ folder"
rm -f WEBSITE_MOCKUPS.md 2>/dev/null && echo "   ✓ Deleted WEBSITE_MOCKUPS.md"
rm -f 🌐_WEBSITE_PLAN.md 2>/dev/null && echo "   ✓ Deleted 🌐_WEBSITE_PLAN.md"
rm -f 🎉_WEBSITE_PROJECT_COMPLETE.md 2>/dev/null && echo "   ✓ Deleted 🎉_WEBSITE_PROJECT_COMPLETE.md"

echo ""
echo "📚 Removing outdated documentation..."
rm -f COMPLETE_STRATEGY_SUMMARY.md 2>/dev/null && echo "   ✓ Deleted COMPLETE_STRATEGY_SUMMARY.md"
rm -f STRATEGY_IMPLEMENTATION_SUMMARY.md 2>/dev/null && echo "   ✓ Deleted STRATEGY_IMPLEMENTATION_SUMMARY.md"
rm -f SWING_FALLBACK_ADDED_SUMMARY.txt 2>/dev/null && echo "   ✓ Deleted SWING_FALLBACK_ADDED_SUMMARY.txt"
rm -f SWING_FALLBACK_USAGE_GUIDE.md 2>/dev/null && echo "   ✓ Deleted SWING_FALLBACK_USAGE_GUIDE.md"
rm -f FVG_EA_Simple_Guide.md 2>/dev/null && echo "   ✓ Deleted FVG_EA_Simple_Guide.md"
rm -f FVG_vs_SWING_FALLBACK_ANALYSIS.md 2>/dev/null && echo "   ✓ Deleted FVG_vs_SWING_FALLBACK_ANALYSIS.md"
rm -f FILE_LOCATIONS_GUIDE.md 2>/dev/null && echo "   ✓ Deleted FILE_LOCATIONS_GUIDE.md"
rm -f EXPECTED_RESULTS_EXAMPLE.txt 2>/dev/null && echo "   ✓ Deleted EXPECTED_RESULTS_EXAMPLE.txt"
rm -f WHATS_NEW.md 2>/dev/null && echo "   ✓ Deleted WHATS_NEW.md"
rm -f ZERO_TRADES_DEBUG_GUIDE.md 2>/dev/null && echo "   ✓ Deleted ZERO_TRADES_DEBUG_GUIDE.md"
rm -f DEBUG_MODE_GUIDE.md 2>/dev/null && echo "   ✓ Deleted DEBUG_MODE_GUIDE.md"
rm -f INSTALLATION_GUIDE.md 2>/dev/null && echo "   ✓ Deleted INSTALLATION_GUIDE.md"
rm -f RUN_CHECKLIST.md 2>/dev/null && echo "   ✓ Deleted RUN_CHECKLIST.md"
rm -f QUICK_FIX_INSTRUCTIONS.md 2>/dev/null && echo "   ✓ Deleted QUICK_FIX_INSTRUCTIONS.md"
rm -f QUICK_START_INSTRUCTIONS.txt 2>/dev/null && echo "   ✓ Deleted QUICK_START_INSTRUCTIONS.txt"
rm -f 📊_VISUAL_FILE_SUMMARY.txt 2>/dev/null && echo "   ✓ Deleted 📊_VISUAL_FILE_SUMMARY.txt"
rm -f 📋_MASTER_FILE_LIST.md 2>/dev/null && echo "   ✓ Deleted 📋_MASTER_FILE_LIST.md"
rm -f 📚_COMPLETE_FOLDER_GUIDE.md 2>/dev/null && echo "   ✓ Deleted 📚_COMPLETE_FOLDER_GUIDE.md"
rm -f 📖_START_HERE.md 2>/dev/null && echo "   ✓ Deleted 📖_START_HERE.md"

echo ""
echo "🗜️ Compressing log files (BIGGEST SPACE SAVER!)..."
if [ -f "testLogs/10.8.25.t1.txt" ]; then
    LOG_SIZE_BEFORE=$(du -sh testLogs/10.8.25.t1.txt | awk '{print $1}')
    gzip testLogs/10.8.25.t1.txt
    LOG_SIZE_AFTER=$(du -sh testLogs/10.8.25.t1.txt.gz | awk '{print $1}')
    echo "   ✓ Compressed 10.8.25.t1.txt: $LOG_SIZE_BEFORE → $LOG_SIZE_AFTER"
else
    echo "   ⚠️ Log file not found (may already be compressed)"
fi

echo ""
echo "✨ Cleanup complete!"
echo ""

# Count files after
FILES_AFTER=$(find . -type f | wc -l | tr -d ' ')
SIZE_AFTER=$(du -sh . | awk '{print $1}')
FILES_DELETED=$((FILES_BEFORE - FILES_AFTER))

echo "📊 AFTER:"
echo "   Files: $FILES_AFTER (deleted $FILES_DELETED files)"
echo "   Size: $SIZE_AFTER"
echo ""
echo "📁 Remaining files:"
echo "   ✅ NY_London_FVG_EA_Visual.mq5 (your main EA)"
echo "   ✅ DEBUG_FEATURES_ADDED.md"
echo "   ✅ DEBUG_OUTPUT_GUIDE.md"
echo "   ✅ HOW_TO_RUN_NEW_TEST.md"
echo "   ✅ CLEANUP_GUIDE.md"
echo "   ✅ testLogs/ (compressed)"
echo ""
echo "🎉 Your workspace is now clean and organized!"

