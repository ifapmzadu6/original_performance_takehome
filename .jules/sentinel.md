## 2024-05-23 - Prevent SSRF in proxy routing
**Vulnerability:** The proxy in `watch_trace.py` used `self.path.startswith("/perfetto")` and appended the remainder to `https://ui.perfetto.dev`. A path like `/perfetto.evil.com/` would result in a proxy request to `https://ui.perfetto.dev.evil.com/`.
**Learning:** Checking prefixes with `startswith` without verifying a trailing slash (or exact match) can lead to Server-Side Request Forgery (SSRF) when the remainder is appended to a hostname or path.
**Prevention:** Always ensure path prefixes are strictly validated by requiring a trailing slash (`startswith("/perfetto/")`) or exact match (`== "/perfetto"`) before substring extraction and concatenation.
