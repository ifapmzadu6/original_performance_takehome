## 2024-05-18 - SSRF via Path Prefix Matching
**Vulnerability:** Server-Side Request Forgery (SSRF) allowed bypassing the intended proxy destination due to a loose `.startswith("/perfetto")` check.
**Learning:** Using `startswith` for path validation without trailing slash checks allows an attacker to append arbitrary strings (e.g., `/perfetto.evil.com`) and hijack the proxy destination if the string is concatenated directly.
**Prevention:** Always validate path prefixes strictly by ensuring exact matches, or ensuring that subpaths start with a `/` or `?`.
