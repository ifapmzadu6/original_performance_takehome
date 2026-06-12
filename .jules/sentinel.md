## 2025-01-28 - SSRF via URL Concatenation in Proxy
**Vulnerability:** Server-Side Request Forgery (SSRF) due to unsafe string concatenation of user-controlled path input (`self.path`) to a base URL without validating the delimiter. This allowed fetching requests to arbitrary hostnames (e.g., `/perfetto@attacker.com` yielding `https://ui.perfetto.dev@attacker.com`).
**Learning:** URL prefix matching or base URL concatenation using `startswith` and raw string slicing fails to properly parse or restrict the authority/hostname of the resulting URL.
**Prevention:** Ensure that URL path parameters always begin with expected path delimiters (`/`, `?`, `#`) before appending them to the base URL, or use a proper URL parsing and joining library.
