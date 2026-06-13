## 2024-05-24 - SSRF Vulnerability in Perfetto Proxy
**Vulnerability:** Server-Side Request Forgery (SSRF) risk in `watch_trace.py` when proxying requests to Perfetto. The path parsing allows appending `@example.com` or `.attacker.com` directly to `https://ui.perfetto.dev` if the requested path starts with `@` or `.`, bypassing the intended target.
**Learning:** Simple string concatenation for proxy URLs (`"https://ui.perfetto.dev" + path`) can be exploited if the path prefix isn't validated to start with `/`. It can change the host component of the target URL.
**Prevention:** Ensure any path concatenated to a base URL for a proxy starts with a `/` to enforce that it resolves as a path on the intended host, not as part of the domain or userinfo.
