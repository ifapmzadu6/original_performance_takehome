## 2026-06-20 - SSRF Vulnerability in Trace Proxy
**Vulnerability:** Server-Side Request Forgery (SSRF) vulnerability due to improper URL prefix checking in `watch_trace.py`. Using `path.startswith("/perfetto")` allowed arbitrary domain proxies by appending a domain after the prefix (e.g. `/perfetto.evil.com/`).
**Learning:** Proxy endpoint paths should always validate strict boundaries to avoid exposing internal networks or creating open proxies. Relying on simple string matching prefixes (e.g. `.startswith`) without strict structural checks (like trailing slashes) is inherently dangerous when constructing URLs.
**Prevention:** Use stricter prefix validation such as `self.path == "/perfetto" or self.path.startswith("/perfetto/")` when creating proxies or verifying URL prefixes.
