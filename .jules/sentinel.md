## 2024-06-21 - Prevent SSRF in path routing
**Vulnerability:** Server-Side Request Forgery (SSRF) due to weak path prefix validation in `watch_trace.py`. Using `startswith("/perfetto")` allows paths like `/perfetto.evil.com/` which concatenates to `https://ui.perfetto.dev.evil.com/`.
**Learning:** String concatenation in URL proxying without strict boundary checks (like trailing slashes) can lead to unintended domain resolution and SSRF attacks.
**Prevention:** Always validate path prefixes strictly by checking for exact matches or ensuring the prefix is followed by a trailing slash (e.g., `path == "/prefix" or path.startswith("/prefix/")`).
