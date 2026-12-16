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

# Admin "Project types" tab: save type choices to loader/type_choices.json (this computer only).
# The next build uses them. In production this moves to the database with real sign-in.
require "json"
CHOICES = File.join(__dir__, "loader", "type_choices.json")
server.mount_proc("/api/type-choices") do |req, res|
  res["Cache-Control"] = "no-store"
  res.content_type = "application/json"
  local = ["127.0.0.1", "::1"].include?(req.peeraddr[3].to_s.sub("::ffff:", ""))
  if !local
    res.status = 403; res.body = '{"error":"only from this computer"}'
  elsif req.request_method == "GET"
    res.body = File.exist?(CHOICES) ? File.read(CHOICES) : '{"codes":{}}'
  elsif req.request_method == "POST"
    begin
      data = JSON.parse(req.body.to_s)
      codes = data["codes"]
      raise "codes must be an object" unless codes.is_a?(Hash)
      codes.each { |k, v| raise "bad entry" unless k.is_a?(String) && v.is_a?(String) && k.size < 80 && v =~ /\A[A-Z_]{1,40}\z/ }
      # keep every earlier version next to it, never overwrite without a copy
      if File.exist?(CHOICES)
        dir = File.join(__dir__, "data", "archive"); Dir.mkdir(dir) unless Dir.exist?(dir)
        File.write(File.join(dir, "type_choices-#{Time.now.strftime('%Y-%m-%d_%H%M%S')}.json"), File.read(CHOICES))
      end
      kinds = data["kinds"] || {}
      raise "kinds must be an object" unless kinds.is_a?(Hash)
      kinds.each { |k, v| raise "bad type" unless k =~ /\A[A-Z0-9_]{1,40}\z/ && v.is_a?(Array) && v.size == 2 && v.all? { |x| x.is_a?(String) && x.strip.size.between?(1, 60) } }
      out = { "updated" => Time.now.strftime("%Y-%m-%d %H:%M"), "by" => data["by"].to_s[0, 120], "kinds" => kinds.sort.to_h, "codes" => codes.sort.to_h, "log" => data["log"].is_a?(Array) ? data["log"].last(500) : [] }
      File.write(CHOICES, JSON.pretty_generate(out) + "\n")
      res.body = JSON.generate({ "ok" => true, "saved" => codes.size })
    rescue => e
      res.status = 400; res.body = JSON.generate({ "error" => e.message })
    end
  else
    res.status = 405; res.body = '{"error":"GET or POST"}'
  end
end

trap("INT") { server.shutdown }
trap("TERM") { server.shutdown }
puts "VE Leads running at http://localhost:#{port}"
server.start
