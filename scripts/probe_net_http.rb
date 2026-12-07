# Run with the Ruby installation whose net-http and OpenSSL gems you want to check.
require "json"
require "net/http"
require "openssl"
require "socket"
require "timeout"

unless OpenSSL::SSL::SSLContext.method_defined?(:groups=) && OpenSSL::SSL::SSLSocket.method_defined?(:group)
  abort "This probe requires ruby/openssl with SSLContext#groups= and SSLSocket#group (installed: #{OpenSSL::VERSION})."
end

key = OpenSSL::PKey::EC.generate("prime256v1")
cert = OpenSSL::X509::Certificate.new
cert.version = 2
cert.serial = 1
cert.subject = cert.issuer = OpenSSL::X509::Name.parse("/CN=localhost")
cert.not_before = Time.now - 60
cert.not_after = Time.now + 3600
cert.public_key = key
extensions = OpenSSL::X509::ExtensionFactory.new(cert, cert)
cert.add_extension(extensions.create_extension("basicConstraints", "CA:TRUE", true))
cert.add_extension(extensions.create_extension("subjectKeyIdentifier", "hash"))
cert.add_extension(extensions.create_extension("subjectAltName", "IP:127.0.0.1"))
cert.sign(key, "SHA256")
store = OpenSSL::X509::Store.new
store.add_cert(cert)

def exchange(groups, key, cert, store)
  context = OpenSSL::SSL::SSLContext.new
  context.cert = cert
  context.key = key
  context.min_version = OpenSSL::SSL::TLS1_3_VERSION
  context.groups = groups
  TCPServer.open("127.0.0.1", 0) do |listener|
    server = OpenSSL::SSL::SSLServer.new(listener, context)
    worker = Thread.new do
      socket = server.accept
      begin
        socket.each_line { |line| break if line == "\r\n" }
        socket.write("HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok")
        socket.group
      ensure
        socket.close
      end
    end
    begin
      client = Net::HTTP.new("127.0.0.1", listener.addr[1], nil)
      client.use_ssl = true
      client.cert_store = store
      client.verify_mode = OpenSSL::SSL::VERIFY_PEER
      response = client.get("/")
      raise "unexpected HTTP response" unless response.code == "200" && response.body == "ok"
      worker.value
    ensure
      worker.kill
      worker.join
    end
  end
end

hybrid = "X25519MLKEM768"
results = [hybrid, "X25519", "#{hybrid}:X25519"].map do |groups|
  selected = Timeout.timeout(10) { exchange(groups, key, cert, store) }
  raise "unexpected group #{selected}" unless groups.downcase.split(":").include?(selected.downcase)
  { peer_groups: groups, selected: selected }
end
puts JSON.pretty_generate(ruby: RUBY_VERSION, net_http: Net::HTTP::VERSION,
                          openssl_gem: OpenSSL::VERSION, libssl: OpenSSL::OPENSSL_LIBRARY_VERSION,
                          connections: results)
