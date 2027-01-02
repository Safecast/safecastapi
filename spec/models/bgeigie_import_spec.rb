# frozen_string_literal: true

RSpec.describe BgeigieImport do
  let(:user) { Fabricate(:user) }

  describe '.filter_by_text_fields' do
    context 'with ActiveRecord::Relation' do
      let(:relation) { described_class.order(:created_at) }

      it 'should not raise error' do
        expect { relation.filter_by_text_fields('_text_') }
          .not_to raise_error
      end
    end
  end

  describe '#initialize' do
    it 'should set subtype to "None" by default' do
      expect(described_class.new.subtype).to eq('None')
    end

    it 'should use provided subtype' do
      expect(described_class.new(subtype: 'Drive').subtype)
        .to eq('Drive')
    end
  end

  describe '#recover!' do
    let(:bgeigie_import) { create_bgeigie_import('legacy_drive', user) }

    def old_measurement(captured_at, value, import_id)
      Fabricate(:measurement, captured_at: captured_at, value: value, unit: 'cpm',
                              measurement_import_id: import_id,
                              latitude: 35.640965, longitude: 139.720706666667)
    end

    before do
      old_measurement('2011-04-23 21:51:38 UTC', 5, nil)
      old_measurement('2011-04-23 21:51:43 UTC', 7, 0) # drive record which does not exist
      bgeigie_import.process
    end

    it 'should read the legacy log format' do
      expect(bgeigie_import.bgeigie_logs.count).to eq(3)
    end

    it 'should link existing measurements without creating new ones' do
      expect { expect(bgeigie_import.recover!('Moderator')).to eq(2) }
        .not_to change(Measurement, :count)
      expect(Measurement.where(measurement_import_id: bgeigie_import.id).count).to eq(2)
      expect(bgeigie_import).to be_approved
    end

    it 'should not take measurements from an existing drive' do
      other = create_bgeigie_import('bgeigie', user)
      Measurement.update_all(measurement_import_id: other.id) # rubocop:disable Rails/SkipsModelValidations

      expect(bgeigie_import.recover!('Moderator')).to eq(0)
      expect(bgeigie_import).not_to be_approved
    end

    it 'should never create measurements from legacy logs' do
      expect { bgeigie_import.finalize! }.not_to change(Measurement, :count)
    end
  end

  describe 'approving a log which is already stored' do
    let(:bgeigie_import) { create_bgeigie_import('bgeigie', user) }

    before do
      bgeigie_import.process
      bgeigie_import.finalize!
    end

    it 'should not store readings twice with Fix Drive' do
      expect { bgeigie_import.fixdrive! }.not_to change(Measurement, :count)
    end

    it 'should ask for recovery when the drive record is gone' do
      Measurement.update_all(measurement_import_id: nil, md5sum: nil) # rubocop:disable Rails/SkipsModelValidations

      expect(bgeigie_import.needs_recovery?).to be(true)
      expect { bgeigie_import.finalize! }.not_to change(Measurement, :count)
    end
  end

  describe '#process' do
    let(:bgeigie_import) do
      create_bgeigie_import(log_name, user)
    end

    before do
      bgeigie_import.process
      bgeigie_import.finalize!
    end

    context 'valid log file' do
      let(:log_name) { 'bgeigie' }

      it 'should create 23 Bgeigie Logs' do
        expect(BgeigieLog.count).to eq(23)
      end

      it 'should count the number of lines in the file' do
        expect(bgeigie_import.lines_count).to eq(23)
      end

      it 'should set the id' do
        expect(BgeigieLog.all.collect(&:bgeigie_import_id).uniq).to eq([bgeigie_import.id])
      end

      it 'should create measurements' do
        expect(Measurement.count).to eq(23)
      end

      it 'should not load them twice' do
        bgeigie_import.process
        expect(Measurement.count).to eq(23)
      end

      it 'should set measurement attributes' do
        measurement = Measurement.find_by_md5sum('6750a7cf2a630c2dde416dc7d138fa74')
        expect(measurement.location).to be_present
        expect(measurement.captured_at).to be_present
      end
    end

    context 'valid log file that is measured in N.Y.C.' do
      let(:log_name) { 'bgeigie_nyc' }

      it 'should calculate measurements to the correct hemisphere' do
        measurement = Measurement.find_by_md5sum('c435ff4da6a7a16e92282bd10381b6d7')

        expect(measurement.location.x).to eq(-73.92277166666666)
        expect(measurement.location.y).to eq(41.698078333333335)
      end
    end

    context 'invalid log file that contains GPS bug' do
      let(:log_name) { 'bgeigie_with_tinygps_bug' }

      it 'should calculate measurements to the correct hemisphere' do
        measurement = Measurement.find_by_md5sum('97badba59dda4a56958fc40b16277db4')

        expect(measurement.location.x).to eq(-73.92259666666666)
        expect(measurement.location.y).to eq(41.69836166666666)
      end
    end

    context 'invalid log file with data corruptions' do
      let(:log_name) { 'bgeigie_with_corruption' }

      it 'should import upto corrupted line' do
        expect(Measurement.count).to eq(7)
      end
    end

    context 'corrupted log file that cannot be imported' do
      let(:log_name) { 'malformed_bgeigie' }

      it 'should reject' do
        expect(bgeigie_import).to be_rejected
        expect(bgeigie_import.rejected_by).to be_present
      end

      it 'should not import any measurements' do
        expect(Measurement.count).to be_zero
      end
    end
  end

  def create_bgeigie_import(log_name, user)
    Fabricate(:bgeigie_import, source: fixture_log(log_name), user: user)
  end

  def fixture_log(name)
    Rails.root.join("spec/fixtures/#{name}.log").open
  end
end
