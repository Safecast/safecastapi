#!/bin/bash
#
# Safecast API - Diagnose Frozen Count Issue
# This script checks PostgreSQL statistics and autovacuum status
#

echo "========================================="
echo "Safecast API - Count Diagnostic"
echo "========================================="
echo ""

# Check if psql is available
if ! command -v psql &> /dev/null; then
    echo "❌ Error: psql command not found"
    echo "   Install PostgreSQL client tools first"
    exit 1
fi

# Database connection details (modify as needed)
DB_USER="${DB_USER:-safecast}"
DB_NAME="${DB_NAME:-safecast_production}"
DB_HOST="${DB_HOST:-localhost}"

echo "Database: $DB_NAME"
echo "User: $DB_USER"
echo "Host: $DB_HOST"
echo ""

# Test connection
echo "Testing database connection..."
if ! psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -c "SELECT 1;" >/dev/null 2>&1; then
    echo "❌ Cannot connect to database"
    echo "   Check your credentials and connection settings"
    exit 1
fi
echo "✅ Connected successfully"
echo ""

echo "========================================="
echo "1. Current Count from API Estimation"
echo "========================================="
psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -c "
SELECT
  (reltuples/NULLIF(relpages,0)) *
  (pg_relation_size('measurements') / (current_setting('block_size')::integer)) as estimated_count
FROM pg_class 
WHERE relname = 'measurements';
"
echo ""

echo "========================================="
echo "2. Actual Count (This may be slow!)"
echo "========================================="
echo "⚠️  This will do a full table scan..."
psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -c "
SELECT COUNT(*) as actual_count FROM measurements;
"
echo ""

echo "========================================="
echo "3. Table Statistics Status"
echo "========================================="
psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -c "
SELECT 
  relname as table_name,
  reltuples::bigint as estimated_rows,
  relpages as pages,
  pg_size_pretty(pg_relation_size('measurements')) as table_size,
  pg_size_pretty(pg_total_relation_size('measurements')) as total_size_with_indexes
FROM pg_class 
WHERE relname = 'measurements';
"
echo ""

echo "========================================="
echo "4. Last ANALYZE Time"
echo "========================================="
psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -c "
SELECT 
  schemaname,
  relname as table_name,
  last_analyze,
  last_autoanalyze,
  GREATEST(last_analyze, last_autoanalyze) as last_stats_update,
  NOW() - GREATEST(last_analyze, last_autoanalyze) as time_since_update,
  n_tup_ins as inserts,
  n_tup_upd as updates,
  n_tup_del as deletes,
  n_tup_ins + n_tup_upd + n_tup_del as total_changes
FROM pg_stat_user_tables 
WHERE relname = 'measurements';
"
echo ""

echo "========================================="
echo "5. Autovacuum Configuration"
echo "========================================="
psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -c "
SELECT 
  name, 
  setting, 
  unit,
  short_desc
FROM pg_settings 
WHERE name LIKE 'autovacuum%'
ORDER BY name;
"
echo ""

echo "========================================="
echo "6. Recent Autovacuum Activity"
echo "========================================="
psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -c "
SELECT 
  relname,
  last_vacuum,
  last_autovacuum,
  vacuum_count,
  autovacuum_count,
  analyze_count,
  autoanalyze_count
FROM pg_stat_user_tables 
WHERE relname = 'measurements';
"
echo ""

echo "========================================="
echo "DIAGNOSIS"
echo "========================================="
echo ""

# Get the values for comparison
ESTIMATED=$(psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -t -c "SELECT (reltuples/NULLIF(relpages,0)) * (pg_relation_size('measurements') / (current_setting('block_size')::integer)) FROM pg_class WHERE relname = 'measurements';" | tr -d ' ')
LAST_ANALYZE=$(psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -t -c "SELECT GREATEST(last_analyze, last_autoanalyze) FROM pg_stat_user_tables WHERE relname = 'measurements';" | tr -d ' ')
AUTOVACUUM=$(psql -U "$DB_USER" -h "$DB_HOST" -d "$DB_NAME" -t -c "SELECT setting FROM pg_settings WHERE name = 'autovacuum';" | tr -d ' ')

echo "Estimated count: $ESTIMATED"
echo "Last analyzed: $LAST_ANALYZE"
echo "Autovacuum enabled: $AUTOVACUUM"
echo ""

if [ "$ESTIMATED" == "251707904" ]; then
    echo "🔴 ISSUE CONFIRMED: Count is frozen at 251,707,904"
    echo ""
    echo "RECOMMENDED ACTIONS:"
    echo ""
    echo "1. Run ANALYZE immediately:"
    echo "   psql -U $DB_USER -h $DB_HOST -d $DB_NAME -c 'ANALYZE measurements;'"
    echo ""
    echo "2. Verify autovacuum is enabled (should be 'on'):"
    if [ "$AUTOVACUUM" != "on" ]; then
        echo "   ❌ Autovacuum is DISABLED! Enable it in postgresql.conf"
    else
        echo "   ✅ Autovacuum is enabled"
    fi
    echo ""
    echo "3. Set up scheduled ANALYZE (add to crontab):"
    echo "   0 * * * * psql -U $DB_USER -h $DB_HOST -d $DB_NAME -c 'ANALYZE measurements;'"
    echo ""
else
    echo "✅ Count appears to be updating"
    echo ""
    if [ -z "$LAST_ANALYZE" ] || [ "$LAST_ANALYZE" == "" ]; then
        echo "⚠️  Warning: Table has never been analyzed!"
        echo "   Run: psql -U $DB_USER -h $DB_HOST -d $DB_NAME -c 'ANALYZE measurements;'"
    fi
fi

echo ""
echo "========================================="
echo "For detailed fix instructions, see:"
echo "FIX_FROZEN_COUNT.md"
echo "========================================="
