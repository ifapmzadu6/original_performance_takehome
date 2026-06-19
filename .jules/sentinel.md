## 2026-06-19 - Proxy Path Validation and SSRF Vulnerabilities
**Vulnerability:** The proxy logic in `watch_trace.py` checked if `self.path.startswith("/perfetto")`, which allowed arbitrary domains matching the prefix (e.g., `/perfetto.evil.com`) to be appended to `ui.perfetto.dev`.
**Learning:** `startswith` on path components can easily lead to SSRF vulnerabilities when proxying requests and dynamically constructing URLs if not bound to explicit path separators (`/`).
**Prevention:** When matching URL paths for proxies, always check for an exact match or enforce a trailing slash (`/`) for directory-based prefix matching.
