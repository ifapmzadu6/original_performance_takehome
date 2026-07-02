## 2024-05-24 - SSRF via Prefix Matching
**Vulnerability:** A proxy endpoint checked paths using `.startswith('/perfetto')` without enforcing a trailing slash, allowing an attacker to request paths like `/perfetto.example.com` to perform Server-Side Request Forgery (SSRF) and bypass proxy destination limits.
**Learning:** Checking string prefixes for URL routing can be dangerous if the path separator isn't strictly enforced.
**Prevention:** When validating path prefixes for proxying or routing, either check for exact matches (e.g. `path == '/perfetto'`) or ensure the prefix includes a trailing slash (e.g. `path.startswith('/perfetto/')`) to prevent arbitrary string concatenation vulnerabilities.
