## 2024-05-24 - Fix SSRF in watch_trace.py Proxy Endpoint
**Vulnerability:** Server-Side Request Forgery (SSRF) allowed via arbitrary string concatenation on the `/perfetto` proxy endpoint path prefix, enabling an attacker to manipulate the host requested.
**Learning:** Checking path prefixes with simple string prefixes like `.startswith("/perfetto")` can allow requests like `/perfetto@malicious.com` to resolve to `https://ui.perfetto.dev@malicious.com` due to lack of a strict boundary check.
**Prevention:** Strictly validate path prefixes by matching exactly or verifying they start with a trailing slash (e.g., `.startswith("/perfetto/")`) before appending to upstream URLs.
