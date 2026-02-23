#!/bin/bash
# Load Mental Health FAQ data into the database

set -e

echo "🔄 Loading Mental Health FAQ data..."

# Check if CSV file exists
CSV_PATH="${1:-/app/Mental_Health_FAQ.csv}"

if [ ! -f "$CSV_PATH" ]; then
    echo "❌ Error: CSV file not found at $CSV_PATH"
    echo "Usage: bash /app/scripts/load_mental_health_faq.sh [path_to_csv]"
    exit 1
fi

# Run the Python script
python /app/scripts/load_faq.py "$CSV_PATH"

echo "✅ FAQ data loaded successfully!"
