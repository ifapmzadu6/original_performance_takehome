## 2024-06-25 - Prevent SSRF in perf trace watch proxy
**Vulnerability:** A proxy endpoint in `watch_trace.py` matching against `self.path.startswith("/perfetto")` allowed an attacker to request unexpected domains ending in `perfetto`, causing Server-Side Request Forgery via simple string concatenation (e.g. `/perfetto.com`).
**Learning:** Checking for path prefixes without confirming directory boundaries (like trailing slashes) leaves applications vulnerable to bypassing intended routing checks, especially when string concatenation follows.
**Prevention:** Always validate path boundaries exactly, using condition checks like `path == "/perfetto" or path.startswith("/perfetto/")` before proxying requests.
