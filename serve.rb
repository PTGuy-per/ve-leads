# Local server for the VE Leads prototype: http://localhost:8765
# Same as `ruby -run -e httpd ve-leads -p 8765`, but tells the browser not to keep old copies
# of the pages, so every reload shows the latest version of the files.
require "webrick"

root = File.join(__dir__, "ve-leads")
port = (ENV["PORT"] || 8765).to_i
server = WEBrick::HTTPServer.new(Port: port, DocumentRoot: root, AccessLog: [])

class WEBrick::HTTPServlet::FileHandler
  alias_method :ve_orig_do_GET, :do_GET
  def do_GET(req, res)
    ve_orig_do_GET(req, res)
    res["Cache-Control"] = "no-store"
  end
end

trap("INT") { server.shutdown }
trap("TERM") { server.shutdown }
puts "VE Leads running at http://localhost:#{port}"
server.start
