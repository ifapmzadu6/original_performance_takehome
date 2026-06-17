## 2026-06-17 - Server-Side Request Forgery (SSRF) in Trace Proxy
**Vulnerability:** The proxy server in `watch_trace.py` allowed SSRF due to a loose path prefix check (`self.path.startswith("/perfetto")`). An attacker could supply a path like `/perfetto@evil.com`, which when appended to `https://ui.perfetto.dev`, could lead to arbitrary requests to other domains or internal services.
**Learning:** Checking path prefixes with `startswith` without verifying directory boundaries (e.g., a trailing slash) can lead to SSRF vulnerabilities when paths are used to construct URLs or file paths.
**Prevention:** Always validate path prefixes strictly by either matching the path exactly or ensuring it ends with a slash (e.g., `startswith("/perfetto/")`) before appending to base URLs or directories.
