# Security & responsible lead handling

**Scope:** This is an open-source single-operator local CRM prototype, **not** a hosted production sales/marketing platform.

- Never commit `.env`, operator credentials, source emails, prospect contact information, private contracts, API keys or database files. Generate a unique 40-character random `RP_OPERATOR_KEY` before running.
- All CRM API endpoints use a constant-time operator-key comparison; the local browser holds the key only in JS memory (not in localStorage or cookies). The root HTML is public but contains **no lead data**. Do not expose the instance on the public internet without TLS, real identity/role-based access control, brute-force protection and audit/monitoring.
- `POST /webhook/lead` is **disabled by default**. It requires a distinct configured `RP_WEBHOOK_SECRET`, a timestamp within five minutes, an event id and an HMAC-SHA256 signature computed over `timestamp + '.' + exact request body`. Replayed valid event IDs are idempotent. Event IDs are not a complete distributed replay protection system.
- Contact permission is **off by default**. Manual draft generation is blocked without recorded permission; approving a draft does **not** send messages. This prototype does not create email campaigns, scrape prospects or track opens.
- Scores are transparent deterministic heuristics and can be biased or inaccurate. They are **not** calibrated conversion probabilities. Do not make protected-class or sensitive-personal-data inferences.
- CSV import is limited to 200 KB and 250 rows. Export escapes spreadsheet formulas to mitigate CSV injection. For real privacy-sensitive CSV use an independent review and encryption at rest.
- Local SQLite data is not encrypted. Implement a retention policy, lawful basis, DSAR deletion, staff access logs, backups, secret rotation, firewall and secure hosting before production use. No explicit lead delete/consent-withdrawal endpoint exists in this demo.
- No real HubSpot, Gmail, LinkedIn, n8n or paid AI credentials are wired into this version. Do not claim live integrations, automatic sending, production performance or revenue results.
- The included synthetic examples use the reserved `.test` domain and no real customers.

If you discover a vulnerability, use [NextGen Tech Solutions](https://nextgentechdev.com) privately without publishing sensitive data.
