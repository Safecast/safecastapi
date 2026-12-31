# frozen_string_literal: true

RSpec.describe 'Admin panel and uploads' do
  let(:admin) { Fabricate(:admin_user) }
  let(:user) { Fabricate(:user) }

  # Rails 8 loads routes lazily in tests; production loads them at boot
  before { Rails.application.reload_routes_unless_loaded }

  it 'renders the admin panel pages' do
    sign_in admin
    import = Fabricate(:bgeigie_import, user: user)
    ['/admin', '/admin/user', '/admin/measurement', '/admin/bgeigie_import',
     "/admin/bgeigie_import/#{import.id}/edit", "/admin/user/#{user.id}/edit"].each do |path|
      get path
      expect([path, response.status]).to eq([path, 200])
    end
  end

  it 'stores and reads back a log file uploaded with an API key' do
    post '/en-US/bgeigie_imports.json', params: { api_key: user.authentication_token,
                                                  bgeigie_import: { source: fixture_file_upload('bgeigie.log') } }
    expect(response).to have_http_status(:created)
    expect(BgeigieImport.last.source.file.read).to include('$BGRDD')
  end
end
