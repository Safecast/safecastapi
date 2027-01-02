#!/bin/bash
#
# Quick Fix: Run ANALYZE on measurements table
#

DB_USER="${DB_USER:-safecast}"
DB_NAME="${DB_NAME:-safecast_production}"
DB_HOST="${DB_HOST:-localhost}"

echo "Running ANALYZE on measurements table..."
echo "Database: $DB_NAME @ $DB_HOST"
echo ""

psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -c "ANALYZE measurements;"

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ ANALYZE completed successfully!"
    echo ""
    echo "Testing count endpoint..."
    
    # Get the updated count
    COUNT=$(psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -t -c "SELECT (reltuples/NULLIF(relpages,0)) * (pg_relation_size('measurements') / (current_setting('block_size')::integer)) FROM pg_class WHERE relname = 'measurements';" | tr -d ' ')
    
    echo "Updated count: $COUNT"
    echo ""
    echo "Test the API:"
    echo "curl https://api.safecast.org/en-US/measurements/count.json"
    echo ""
else
    echo ""
    echo "❌ ANALYZE failed!"
    echo "Check your database connection and credentials"
    exit 1
fi
