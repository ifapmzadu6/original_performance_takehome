## 2026-07-06 - SSRF in watch_trace.py via unanchored startswith
**Vulnerability:** The proxy logic in `watch_trace.py` used `self.path.startswith("/perfetto")`, allowing SSRF by requesting paths like `/perfetto@malicious.com`, which results in proxying to `https://ui.perfetto.dev@malicious.com`.
**Learning:** Checking for path prefixes must enforce exact matches or strict directory boundaries (e.g., matching exactly `/perfetto` or starting with `/perfetto/`) to avoid unintended domain or path resolution via arbitrary string concatenation.
**Prevention:** Always use strict path prefix validation (exact match or trailing slash) before concatenating user input to form target URLs in proxy endpoints.
