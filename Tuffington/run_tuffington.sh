#!/bin/bash
# Tuffington Auto-Run Script
# Just run this and walk away - it handles everything automatically!

set -e  # Exit on any error

# Configuration
CSV_PATH="/Users/avinashsri/Desktop/TUFFRR/RIA/FIRMS/ria_firms_complete.csv"
OUTPUT_PATH="/Users/avinashsri/Desktop/TUFFRR/Tuffington/ria_processed.csv"
LIMIT=500  # Process up to 500 firms per run
LOG_FILE="tuffington_run_$(date +%Y%m%d_%H%M%S).log"

echo "=========================================="
echo "🚀 TUFFINGTON AUTO-PROCESSOR"
echo "=========================================="
echo "Started: $(date)"
echo "CSV: $CSV_PATH"
echo "Output: $OUTPUT_PATH"
echo "Limit: $LIMIT firms"
echo "Log: $LOG_FILE"
echo "=========================================="
echo ""

# Run the processor
python tuffington_ria_processor.py \
    --csv "$CSV_PATH" \
    --output "$OUTPUT_PATH" \
    --randomize \
    --limit "$LIMIT" \
    2>&1 | tee "$LOG_FILE"

echo ""
echo "=========================================="
echo "✅ COMPLETE!"
echo "Finished: $(date)"
echo "Check results in: $OUTPUT_PATH"
echo "Full log saved to: $LOG_FILE"
echo "==========================================" 