# frozen_string_literal: true

RSpec.describe 'database connection settings' do
  it 'plans prepared statements with their actual values' do
    mode = ActiveRecord::Base.connection.select_value('SHOW plan_cache_mode')
    expect(mode).to eq('force_custom_plan')
  end
end
