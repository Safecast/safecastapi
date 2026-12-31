# frozen_string_literal: true

RSpec.describe 'bGeigie log data' do
  let(:import) { Fabricate(:bgeigie_import, user: Fabricate(:user)) }
  let(:path) { "/en-US/bgeigie_imports/#{import.id}/bgeigie_logs" }

  before { Rails.application.reload_routes_unless_loaded }

  it 'answers 406, not 500, when no format is asked for' do
    get path, headers: { 'Accept' => 'text/html,*/*;q=0.8' }
    expect(response).to have_http_status(:not_acceptable)
    expect(response.body).to be_empty
  end

  it 'still serves JSON by parameter and by header' do
    get path, params: { format: :json }
    expect(response).to have_http_status(:ok)
    get path, headers: { 'Accept' => 'application/json' }
    expect(response).to have_http_status(:ok)
  end
end
