# frozen_string_literal: true

RSpec.describe 'Measurement CSV export' do
  let!(:measurement) { Fabricate(:measurement, user: Fabricate(:user), value: 42) }

  before { Rails.application.reload_routes_unless_loaded }

  it 'exports the measurements' do
    get '/measurements.csv'
    expect(response).to have_http_status(:ok)
    expect(response.media_type).to eq('text/csv')
    expect(response.body.lines.size).to eq(2)
    expect(response.body).to include('42')
  end
end

RSpec.describe 'Measurement CSV export limits' do
  let(:user) { Fabricate(:user) }

  before do
    Rails.application.reload_routes_unless_loaded
    stub_const('MeasurementsController::CSV_MAX_ROWS', 2)
    (1..3).each { |n| Fabricate(:measurement, user: user, value: n, location_name: '東京') }
  end

  def rows(params)
    get '/measurements.csv', params: params
    CSV.parse(response.body.force_encoding('UTF-8'), headers: true)
  end

  it 'caps the rows, whatever is asked for, and pages through the rest' do
    expect(rows({}).size).to eq(2)
    expect(rows(limit: 100).size).to eq(2)
    expect(rows(per_page: 100).size).to eq(2)
    expect(rows(page: 2).size).to eq(1)
  end

  it 'honours a smaller limit and keeps non-Latin names' do
    result = rows(limit: 1)
    expect(result.size).to eq(1)
    expect(result.first['Location Name']).to eq('東京')
  end
end
