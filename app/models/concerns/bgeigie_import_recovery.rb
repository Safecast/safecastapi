# frozen_string_literal: true

# Recovery of historical drives (issue #796): their measurements are in the
# database, but no drive record exists for them.
module BgeigieImportRecovery
  # Marks bgeigie_logs rows read from the pre-$BMRDD log format
  LEGACY_DEVICE_TAG = 'LEGACY'

  # date,time,cpm,lat,N/S,lon,E/W,fix,satellites,hdop,altitude,gps device,type
  LEGACY_LINE = /\A(\d{4})-(\d\d?)-(\d\d?),(\d\d?):(\d\d?):(\d\d?), *(\d+),([\d.]+),([NS]),([\d.]+),([EW]),(\d),\d+,([\d.]+),(-?[\d.]+),/.freeze

  # Links existing measurements without a drive record to this import.
  # Never creates measurements. Returns the number of measurements linked.
  def recover!(moderator_name)
    transaction do
      claim_orphaned_bgeigie_logs
      linked = link_orphaned_measurements
      mark_as_recovered(moderator_name) if linked.positive?
      linked
    end
  end

  # True when most of this log is already stored without a drive record, so it
  # has to be recovered instead of approved.
  def needs_recovery?
    matches = self.class.connection.select_value(%[
      SELECT count(*) FROM bgeigie_logs
      WHERE bgeigie_import_id = #{id.to_i} AND EXISTS (
        SELECT 1 FROM measurements m
        WHERE #{same_reading_sql} AND #{without_drive_sql})])
    matches.to_i * 2 > bgeigie_logs.count
  end

  private

  # Condition on bgeigie_logs rows which may be inserted as new measurements.
  # Keeps Approve and Fix Drive from storing a reading twice.
  def not_yet_stored_sql
    %[device_tag IS DISTINCT FROM '#{LEGACY_DEVICE_TAG}'
      AND NOT EXISTS (SELECT 1 FROM measurements m WHERE m.md5sum = bgeigie_logs.md5sum)
      AND NOT EXISTS (
        SELECT 1 FROM measurements m
        WHERE #{same_reading_sql}
          AND (m.measurement_import_id = #{id.to_i} OR #{without_drive_sql}))]
  end

  # Measurement m holds the same reading as the bgeigie_logs row
  def same_reading_sql
    %[m.captured_at = bgeigie_logs.captured_at
      AND m.value = bgeigie_logs.cpm
      AND m.unit = 'cpm'
      AND ST_DWithin(m.location, bgeigie_logs.computed_location, 2)]
  end

  # Measurement m belongs to no drive, or to one which no longer exists
  def without_drive_sql
    %[NOT EXISTS (
      SELECT 1 FROM measurement_imports i
      WHERE i.id = m.measurement_import_id AND i.type = 'BgeigieImport')]
  end

  def to_csv_row(line)
    return line.strip if is_sane?(line)

    legacy_csv_row(line)
  end

  # Converts a legacy line to the column order expected by psql_command
  def legacy_csv_row(line)
    match = LEGACY_LINE.match(line.strip)
    return unless match

    *date_and_time, cpm, lat, north_south, lng, east_west, quality, hdop, altitude = match.captures
    captured_at = legacy_captured_at(date_and_time.map(&:to_i))
    return unless captured_at

    [LEGACY_DEVICE_TAG, nil, captured_at, cpm, nil, nil, 'A', lat, north_south, lng, east_west,
     altitude, 'A', hdop, quality].join(',')
  end

  # nil when the numbers are not a real date and time
  def legacy_captured_at(parts)
    return unless Date.valid_date?(*parts.first(3))

    Time.utc(*parts).strftime('%F %T')
  rescue ArgumentError
    nil
  end

  # Logs of an old drive can still exist without their drive record, in which
  # case processing this upload skipped them as duplicates.
  def claim_orphaned_bgeigie_logs
    # rubocop:disable Rails/SkipsModelValidations
    orphaned_bgeigie_logs.update_all(bgeigie_import_id: id)
    update_column(:measurements_count, bgeigie_logs.count)
    # rubocop:enable Rails/SkipsModelValidations
  end

  # Logs of lines in this file which belong to no drive
  def orphaned_bgeigie_logs
    logs = BgeigieLog.where(md5sum: source.read.each_line.map { |line| Digest::MD5.hexdigest(line.strip) })
    logs.where.not(bgeigie_import_id: BgeigieImport.select(:id)).or(logs.where(bgeigie_import_id: nil))
  end

  # Old measurements have no usable md5sum, so match on time, value and place.
  # Their measurement_import_id is empty or points to a drive that is gone.
  def link_orphaned_measurements
    self.class.connection.update(%[
      UPDATE measurements m SET measurement_import_id = #{id.to_i}, updated_at = now()
      FROM bgeigie_logs
      WHERE bgeigie_logs.bgeigie_import_id = #{id.to_i}
        AND #{same_reading_sql}
        AND #{without_drive_sql}])
  end

  def mark_as_recovered(moderator_name)
    # Cities and credits, which validations require, are added afterwards
    # rubocop:disable Rails/SkipsModelValidations
    update_columns(status: 'done', approved: true, approved_by: moderator_name,
                   rejected: false, rejected_by: nil)
    # rubocop:enable Rails/SkipsModelValidations
    confirm_status(:measurements_added)
  end
end
