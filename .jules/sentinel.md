## 2024-05-15 - SSRF Vulnerability via Incomplete Path Validation
**Vulnerability:** Server-Side Request Forgery (SSRF) risk in proxy server route matching. `watch_trace.py` used `self.path.startswith("/perfetto")`, which matches `/perfetto.evil.com` and proxies it to `ui.perfetto.dev.evil.com`.
**Learning:** String prefix matching on URL paths without validating trailing slashes or exact matches allows attackers to append domains and bypass proxy restrictions.
**Prevention:** Always validate path prefixes strictly. Check for exact path matches or ensure the prefix includes a trailing slash (e.g., `/perfetto/`) before proxying requests.
