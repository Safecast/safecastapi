#!/usr/bin/env ruby
# Verify the Safecast API Count discrepancy
# This script compares the estimated count (what the API currently returns)
# with the actual SELECT COUNT(*) count.

require 'json'
require 'net/http'

# 1. Check the Public API
print "Checking Public API (api.safecast.org)... "
begin
  api_resp = Net::HTTP.get(URI("https://api.safecast.org/en-US/measurements/count.json"))
  api_count = JSON.parse(api_resp)["count"]
  puts "Result: #{api_count}"
rescue => e
  puts "Error: #{e.message}"
end

# 2. Check the Database (Internal Access Required)
puts "\n--- INTERNAL STATISTICS CHECK ---"
puts "Run these commands on the Safecast production DB server:\n\n"

puts "A. Get Estimated Count (API Method):"
puts "   SELECT (reltuples/NULLIF(relpages,0)) * (pg_relation_size('measurements') / (current_setting('block_size')::integer)) FROM pg_class WHERE relname = 'measurements';"

puts "\nB. Get Actual Count (Slow but Accurate):"
puts "   SELECT COUNT(*) FROM measurements;"

puts "\nC. Check Statistics Age:"
puts "   SELECT last_analyze, last_autoanalyze FROM pg_stat_user_tables WHERE relname = 'measurements';"

puts "\n--- ANALYSIS ---"
puts "If (A) matches #{api_count} but (B) is significantly higher, then the API is stale."
puts "The fix is simply to run: ANALYZE measurements;"
