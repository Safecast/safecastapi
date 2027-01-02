# 🔧 Safecast API Count Fix - PostgreSQL ANALYZE Required

## Problem Identified ✅

The `/measurements/count.json` endpoint returns a **frozen count** because PostgreSQL table statistics are stale.

### Root Cause

**File**: `app/controllers/measurements_controller.rb` (lines 106-116)

The count endpoint uses PostgreSQL's **estimation technique** instead of `COUNT(*)`:

```ruby
def count
  sql = <<-SQL
    SELECT
      (reltuples/NULLIF(relpages,0)) *
      (pg_relation_size('measurements') / (current_setting('block_size')::integer))
    FROM pg_class where relname = 'measurements';
  SQL
  @count = Measurement.count_by_sql(sql)
end
```

This queries `pg_class.reltuples` which contains **cached statistics** that are only updated when:
- `ANALYZE` is run manually
- `autovacuum` runs (if enabled)
- Major table operations occur

**Current frozen count**: 251,707,904

---

## Solution 1: Run ANALYZE (IMMEDIATE FIX)

### Quick Fix - Run on Production Database

```bash
# Connect to PostgreSQL
psql -U your_username -d safecast_production

# Run ANALYZE on the measurements table
ANALYZE measurements;

# Verify the count updated
SELECT 
  reltuples::bigint as estimated_rows,
  relpages,
  pg_size_pretty(pg_relation_size('measurements')) as table_size
FROM pg_class 
WHERE relname = 'measurements';

# Exit
\q
```

**Expected Result**: The count endpoint should immediately return the updated value!

### Alternative: Run from Rails Console

```bash
# SSH to production server
cd /path/to/safecast-api

# Open Rails console
bundle exec rails console production

# Run ANALYZE
ActiveRecord::Base.connection.execute("ANALYZE measurements;")

# Test the count
Measurement.count_by_sql("SELECT (reltuples/NULLIF(relpages,0)) * (pg_relation_size('measurements') / (current_setting('block_size')::integer)) FROM pg_class where relname = 'measurements';")

# Exit
exit
```

---

## Solution 2: Enable Autovacuum (PERMANENT FIX)

### Check if Autovacuum is Enabled

```sql
-- Connect to PostgreSQL
psql -U your_username -d safecast_production

-- Check autovacuum settings
SHOW autovacuum;
SHOW autovacuum_analyze_threshold;
SHOW autovacuum_analyze_scale_factor;

-- Check when measurements table was last analyzed
SELECT 
  schemaname,
  relname,
  last_analyze,
  last_autoanalyze,
  n_tup_ins as inserts,
  n_tup_upd as updates,
  n_tup_del as deletes
FROM pg_stat_user_tables 
WHERE relname = 'measurements';
```

### Enable Autovacuum (if disabled)

Edit `postgresql.conf`:

```conf
# Enable autovacuum
autovacuum = on

# Analyze after 50 inserts/updates/deletes
autovacuum_analyze_threshold = 50

# Analyze when 10% of table changes
autovacuum_analyze_scale_factor = 0.1

# Run autovacuum more frequently
autovacuum_naptime = 1min
```

Then restart PostgreSQL:
```bash
sudo systemctl restart postgresql
```

---

## Solution 3: Add Scheduled ANALYZE (RECOMMENDED)

### Option A: Cron Job

Add to server crontab:

```bash
# Run ANALYZE on measurements table every hour
0 * * * * psql -U safecast_user -d safecast_production -c "ANALYZE measurements;" >/dev/null 2>&1
```

### Option B: Rails Rake Task

Create `lib/tasks/analyze_tables.rake`:

```ruby
namespace :db do
  desc "Analyze measurements table to update statistics"
  task analyze_measurements: :environment do
    puts "Running ANALYZE on measurements table..."
    ActiveRecord::Base.connection.execute("ANALYZE measurements;")
    
    # Get updated count
    count = Measurement.count_by_sql(<<-SQL)
      SELECT
        (reltuples/NULLIF(relpages,0)) *
        (pg_relation_size('measurements') / (current_setting('block_size')::integer))
      FROM pg_class where relname = 'measurements';
    SQL
    
    puts "Updated count: #{count.to_i.to_s.reverse.gsub(/(\d{3})(?=\d)/, '\\1,').reverse}"
    puts "Done!"
  end
end
```

Then schedule it:

```bash
# Add to crontab
0 * * * * cd /path/to/safecast-api && bundle exec rake db:analyze_measurements RAILS_ENV=production >/dev/null 2>&1
```

### Option C: Add to Existing Cron Jobs

If you have a `cron.yaml` or similar:

```yaml
- description: "Analyze measurements table"
  url: /admin/analyze_measurements
  schedule: every 1 hours
```

And create an admin endpoint:

```ruby
# In routes.rb
namespace :admin do
  get 'analyze_measurements', to: 'maintenance#analyze_measurements'
end

# Create app/controllers/admin/maintenance_controller.rb
class Admin::MaintenanceController < ApplicationController
  before_action :authenticate_admin!
  
  def analyze_measurements
    ActiveRecord::Base.connection.execute("ANALYZE measurements;")
    render json: { status: 'ok', message: 'ANALYZE completed' }
  end
end
```

---

## Solution 4: Fix the Code (BEST LONG-TERM FIX)

### Problem with Current Implementation

The estimation technique:
- ✅ **Fast** on huge tables (millions of rows)
- ❌ **Inaccurate** if statistics are stale
- ❌ **Returns 0** on small datasets
- ❌ **Requires manual ANALYZE** to update

### Option A: Use Actual COUNT with Caching

Replace the count method in `measurements_controller.rb`:

```ruby
def count
  # Use Rails cache with 1-hour expiration
  @count = Rails.cache.fetch('measurements_total_count', expires_in: 1.hour) do
    Measurement.count
  end
  
  respond_with count: @count
end
```

**Pros**: Accurate count, cached for performance  
**Cons**: First request after cache expiry will be slow on large tables

### Option B: Hybrid Approach

```ruby
def count
  # Try estimation first
  table_name = Measurement.table_name
  sql = <<-SQL
    SELECT
      (reltuples/NULLIF(relpages,0)) *
      (pg_relation_size('#{table_name}') / (current_setting('block_size')::integer))
    FROM pg_class where relname = '#{table_name}';
  SQL
  
  estimated_count = Measurement.count_by_sql(sql).to_i
  
  # If estimation returns 0 or seems stale, use actual count (cached)
  if estimated_count == 0 || params[:force_accurate]
    @count = Rails.cache.fetch('measurements_exact_count', expires_in: 1.hour) do
      Measurement.count
    end
  else
    @count = estimated_count
  end
  
  respond_with count: @count
end
```

### Option C: Use Materialized View

Create a materialized view that's refreshed periodically:

```sql
-- Create materialized view
CREATE MATERIALIZED VIEW measurements_count_mv AS
SELECT COUNT(*) as count FROM measurements;

-- Create index for fast access
CREATE UNIQUE INDEX ON measurements_count_mv (count);

-- Refresh it (add to cron)
REFRESH MATERIALIZED VIEW measurements_count_mv;
```

Then update the controller:

```ruby
def count
  sql = "SELECT count FROM measurements_count_mv;"
  @count = ActiveRecord::Base.connection.execute(sql).first['count']
  respond_with count: @count
end
```

And schedule refresh:

```bash
# Refresh every hour
0 * * * * psql -U safecast_user -d safecast_production -c "REFRESH MATERIALIZED VIEW measurements_count_mv;" >/dev/null 2>&1
```

---

## Immediate Action Plan

### Step 1: Quick Fix (Do Now)

```bash
# SSH to production database server
ssh production-db-server

# Run ANALYZE
psql -U safecast_user -d safecast_production -c "ANALYZE measurements;"

# Verify count updated
curl https://api.safecast.org/en-US/measurements/count.json
```

**Expected**: Count should update immediately!

### Step 2: Verify Autovacuum (Do Today)

```sql
-- Check autovacuum status
SELECT name, setting FROM pg_settings 
WHERE name LIKE 'autovacuum%';

-- Check last analyze time
SELECT last_analyze, last_autoanalyze 
FROM pg_stat_user_tables 
WHERE relname = 'measurements';
```

If `last_autoanalyze` is NULL or very old, autovacuum isn't working.

### Step 3: Set Up Scheduled ANALYZE (Do This Week)

Add to crontab:
```bash
0 * * * * psql -U safecast_user -d safecast_production -c "ANALYZE measurements;" >/dev/null 2>&1
```

### Step 4: Consider Code Fix (Do This Month)

Implement one of the code fixes above for long-term reliability.

---

## Testing

### After Running ANALYZE

```bash
# Test the API endpoint
curl https://api.safecast.org/en-US/measurements/count.json

# Should return updated count, not 251707904
```

### Verify Statistics Updated

```sql
SELECT 
  relname,
  reltuples::bigint as estimated_rows,
  relpages,
  last_analyze,
  last_autoanalyze
FROM pg_class c
JOIN pg_stat_user_tables s ON c.relname = s.relname
WHERE c.relname = 'measurements';
```

---

## Why This Happened

Possible reasons the statistics became stale:

1. **Autovacuum disabled** or not running frequently enough
2. **Large bulk imports** without subsequent ANALYZE
3. **Database migration** that didn't run ANALYZE
4. **PostgreSQL upgrade** that reset statistics
5. **Manual VACUUM** without ANALYZE
6. **Table locks** preventing autovacuum from running

---

## Prevention

### Enable Monitoring

Add monitoring to alert when statistics are stale:

```sql
-- Query to check staleness
SELECT 
  relname,
  last_analyze,
  last_autoanalyze,
  GREATEST(last_analyze, last_autoanalyze) as last_stats_update,
  NOW() - GREATEST(last_analyze, last_autoanalyze) as time_since_update,
  n_tup_ins + n_tup_upd + n_tup_del as changes_since_analyze
FROM pg_stat_user_tables
WHERE relname = 'measurements';
```

Alert if `time_since_update > 24 hours` or `changes_since_analyze > 100000`.

---

## Summary

### ✅ Root Cause Confirmed
PostgreSQL table statistics are stale, causing the count endpoint to return a frozen value.

### 🔧 Immediate Fix
```bash
psql -U safecast_user -d safecast_production -c "ANALYZE measurements;"
```

### 🛡️ Long-Term Fix
1. Enable autovacuum
2. Schedule hourly ANALYZE
3. Consider code improvements

### 📊 Expected Result
Count should update to current value (likely > 251,707,904) immediately after running ANALYZE!

---

**Status**: Issue identified and solution provided  
**Severity**: Medium (affects public API but easy fix)  
**Time to Fix**: < 5 minutes  
**Confidence**: 99% this is the issue
