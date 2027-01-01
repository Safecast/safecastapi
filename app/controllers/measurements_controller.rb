# frozen_string_literal: true

class MeasurementsController < ApplicationController
  include SwaggerBlocks::Controllers::Measurements

  # The whole response is built in memory, so one CSV request must not be able to select the entire table.
  CSV_MAX_ROWS = 10_000

  CSV_COLUMNS = {
    'Captured Time' => :captured_at, 'Latitude' => :latitude, 'Longitude' => :longitude, 'Value' => :value,
    'Unit' => :unit, 'Location Name' => :location_name, 'Device ID' => :device_id, 'MD5Sum' => :md5sum,
    'Height' => :height, 'Surface' => :surface, 'Radiation' => :radiation, 'Uploaded Time' => :created_at,
    'Loader ID' => :measurement_import_id
  }.freeze

  # Parameters that reorder or narrow a list, and so multiply the pages a crawler can walk.
  CRAWLABLE_LIST_PARAMS = %i(order sort since until captured_after captured_before).freeze

  class << self
    def attribute_names_to_be_wrapped
      names = Measurement.attribute_names
      names -= %w(id created_at updated_at)
      names += %w(latitude longitude)
      names
    end
  end

  # Need this to wrap longitude and latitude even we enable in
  # config/initializers/wrap_parameters.rb
  wrap_parameters include: attribute_names_to_be_wrapped, format: %i(json)

  before_action :authenticate_user!, only: %i(new create update destroy)
  # Anonymous HTML crawling of individual measurement pages is the bulk of
  # outbound traffic; JSON/CSV API access stays public.
  before_action :forbid_anonymous_html, only: :show
  # The same applies to lists: anonymous visitors get the plain first page only.
  before_action :forbid_anonymous_list_crawl, only: :index

  has_scope :captured_after
  has_scope :unit do |_controller, scope, value|
    scope.by_unit(value)
  end
  has_scope :captured_before
  has_scope :distance do |controller, scope, _value|
    scope.nearby_to(controller.params[:latitude], controller.params[:longitude], controller.params[:distance])
  end
  # XXX: Adding "NULLS LAST" slows database query.
  #has_scope :order
  has_scope :order do |controller, scope, value|
    sort_column = controller.params[:sort]
    direction = value.to_s.downcase == 'desc' ? :desc : :asc
    if sort_column.present? && Measurement.column_names.include?(sort_column)
      scope.order(sort_column => direction)
    else
      scope
    end
  end
  has_scope :original_id do |_controller, scope, value|
    scope.where('original_id = :value OR id = :value', value: value)
  end
  has_scope :until

  has_scope :device_id do |_controller, scope, value|
    scope.where(device_id: value)
  end
  has_scope :user_id do |_controller, scope, value|
    scope.where(user_id: value)
  end
  has_scope :measurement_import_id do |_controller, scope, value|
    scope.where(measurement_import_id: value)
  end
  has_scope :since
  has_scope :limit

  respond_to :html, :json, :csv

  def index
    return send_measurements_csv if request.format.csv?

    @measurements = apply_scopes(Measurement).includes(:measurement_import, :user)

    # In Kaminari page an per_page cannot be overriden
    @measurements = @measurements.page(params[:page]).per(params[:per_page]).without_count

    respond_with @measurements
  end

  def show
    @measurement = Measurement.find(params[:id])
    respond_with @measurement
  end

  def new
    @measurement = Measurement.default
  end

  def create
    @measurement = current_user.measurements.build(measurement_params)
    ActiveRecord::Base.transaction do
      @measurement.save!
      @measurement.update!(original_id: @measurement.id)
    end
    respond_with @measurement
  rescue ActiveRecord::RecordNotSaved, ActiveRecord::RecordInvalid
    respond_with @measurement
  end

  def update
    @measurement = Measurement.find(params[:id])
    @new_measurement = @measurement.revise(measurement_params)

    # respond_with typically doesn't pass the resource for PUT, but since we're being non-destructive, our PUT actually returns a new resource
    # see: https://rails.lighthouseapp.com/projects/8994-ruby-on-rails/tickets/5199-respond_with-returns-on-put-and-delete-verb#ticket-5199-14
    respond_with(@new_measurement) do |format|
      format.json { render json: @new_measurement.to_json, status: :accepted }
    end
  end

  def destroy
    @measurement = Measurement.find(params[:id])
    authorize! :delete, @measurement
    @measurement.destroy
    respond_with @measurement
  end

  # Counts all measurements using an estimation technique to handle production sized data sets.
  # This will tend to return 0 on the small data sets found in test/development.
  def count
    table_name = Measurement.table_name
    sql = <<-SQL
      SELECT
        (reltuples/NULLIF(relpages,0)) *
        (pg_relation_size('#{table_name}') / (current_setting('block_size')::integer))
      FROM pg_class where relname = '#{table_name}';
    SQL
    @count = Measurement.count_by_sql(sql)
    respond_with count: @count
  end

  private

  def send_measurements_csv
    rows = (params[:limit].presence || params[:per_page].presence || CSV_MAX_ROWS).to_i.clamp(1, CSV_MAX_ROWS)
    measurements = apply_scopes(Measurement).page(params[:page]).per(rows).without_count

    csv = CSV.generate do |out|
      out << CSV_COLUMNS.keys
      measurements.each { |measurement| out << CSV_COLUMNS.values.map { |name| measurement.public_send(name) } }
    end

    send_data csv, type: 'text/csv; charset=utf-8', filename: 'measurements.csv'
  end

  # Only explicit JSON is public (csv on #show is not supported). Anything else (html, or Accept: */* which
  # Rails maps to Mime::ALL and renders as html) is forbidden when anonymous. The body is a tiny
  # sign-in prompt without the layout, so that crawlers cost little bandwidth.
  def forbid_anonymous_html
    return if request.format.json?
    return if user_signed_in?

    store_location_for(:user, request.fullpath) if request.format.html?
    render 'sign_in_required', formats: :html, layout: false, content_type: 'text/html', status: :forbidden
  end

  def forbid_anonymous_list_crawl
    return if request.format.csv?
    return unless params[:page].to_i > 1 || CRAWLABLE_LIST_PARAMS.any? { |name| params[name].present? }

    forbid_anonymous_html
  end

  def measurement_params
    params.fetch(:measurement, {}).permit(
      :value, :unit, :location, :location_name, :device_id, :height, :surface,
      :radiation, :latitude, :longitude, :captured_at, :devicetype_id, :sensor_id,
      :channel_id, :station_id
    )
  end
end
