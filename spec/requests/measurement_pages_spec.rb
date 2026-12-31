# frozen_string_literal: true

RSpec.describe 'Measurement pages' do
  let(:user) { Fabricate(:user) }
  let!(:measurement) { Fabricate(:measurement, user: user) }
  let(:page_link) { %(href="/en-US/measurements/#{measurement.id}") }

  it 'does not link to single measurements for anonymous visitors' do
    get '/en-US/measurements'
    expect(response.body).not_to include(page_link)
    expect(response.body).not_to include('data-provides=rowlink')
  end

  it 'links to single measurements for signed-in users' do
    sign_in user
    get '/en-US/measurements'
    expect(response.body).to include(page_link)
    expect(response.body).to include('data-provides=rowlink')
  end

  it 'answers Accept */* with the small sign-in prompt' do
    get "/en-US/measurements/#{measurement.id}", headers: { 'Accept' => '*/*' }
    expect(response).to have_http_status(:forbidden)
    expect(response.media_type).to eq('text/html')
    expect(response.body.bytesize).to be < 1500
  end

  it 'shows the prompt in Japanese' do
    get "/ja/measurements/#{measurement.id}"
    expect(response.body).to include('サインイン')
  end

  it 'returns to the measurement after signing in' do
    get "/en-US/measurements/#{measurement.id}"
    post '/en-US/users/sign_in', params: { user: { email: user.email, password: user.password } }
    expect(response).to redirect_to("/en-US/measurements/#{measurement.id}")
  end
end
