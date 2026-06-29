## 2026-06-29 - SSRF via Path String Concatenation in Proxy Server
**Vulnerability:** Server-Side Request Forgery (SSRF) was possible because `self.path.startswith("/perfetto")` would incorrectly match paths like `/perfetto-malicious.com` or `/perfettomalicious`, appending arbitrary strings to the proxied host `https://ui.perfetto.dev`.
**Learning:** Checking path prefixes with `startswith` without verifying boundary characters (like a trailing slash) can allow attackers to manipulate the destination URL in proxy applications.
**Prevention:** Always strictly validate path prefixes when proxying requests by checking for an exact match or ensuring the prefix is immediately followed by a path separator (e.g., `path == "/prefix" or path.startswith("/prefix/")`).
