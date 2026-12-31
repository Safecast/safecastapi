# frozen_string_literal: true

class BgeigieLogsController < ApplicationController
  def index
    # Only JSON exists. Crawlers asking for this without a format used to get a 500.
    return head(:not_acceptable) unless request.format.json?

    @bgeigie_import = BgeigieImport.find(params[:bgeigie_import_id])
    respond_with @bgeigie_import.bgeigie_logs
  end
end
