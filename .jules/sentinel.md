## 2026-06-23 - SSRF Vulnerability in Trace Proxy Server
**Vulnerability:** The proxy server in `watch_trace.py` accepts any path starting with `/perfetto` and blindly concatenates it to `https://ui.perfetto.dev`. This allows an attacker to request `/perfetto@evil.com`, which urllib interprets as connecting to `evil.com` with username `ui.perfetto.dev`.
**Learning:** String concatenation for URL construction without strict boundary checking (like ensuring a trailing slash or exact match) is a common pattern for Server-Side Request Forgery (SSRF) bypasses.
**Prevention:** Always validate path prefixes strictly. Check for exact matches or enforce a trailing slash (e.g. `path == "/perfetto" or path.startswith("/perfetto/")`) before stripping the prefix and appending to a base URL.
