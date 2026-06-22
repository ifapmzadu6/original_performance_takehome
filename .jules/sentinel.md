## 2026-06-22 - SSRF via Path Concatenation
**Vulnerability:** watch_trace.py proxied requests dynamically by appending user input `self.path[len("/perfetto") :]` to `https://ui.perfetto.dev`. The check `self.path.startswith("/perfetto")` allowed bypassing the intended domain using `watch_trace.py/perfetto@malicious.com`, making `https://ui.perfetto.dev@malicious.com` (SSRF).
**Learning:** Checking for prefixes like `/perfetto` without ensuring a trailing slash or exact match allows attackers to append characters like `@` or `.`, changing the destination host when the path is appended to a base URL.
**Prevention:** Always enforce an exact match or a trailing slash (e.g. `path == "/perfetto" or path.startswith("/perfetto/")`) when proxying or routing requests based on a path prefix.
