# RevenuePilot Pro development roadmap

## v0.1 (implemented and testable)
- Single-operator FastAPI and SQLite API with guarded private routes.
- Lead intake, normalized email uniqueness, safe CSV import/export.
- Consent-aware explainable scoring, score reason trace, priority tiers.
- Sales pipeline with explicit allowed stage transitions and metadata-only audit trail.
- Rule-driven **outreach drafts** requiring recorded permission; explicit human review and approve/reject. No email delivery.
- Follow-up task creation, due task querying and completion; **no background scheduler**.
- HMAC-signed inbound lead-form webhook, timestamp validation and idempotency.
- Responsive local dashboard, synthetic sample data and one-command demo.
- Automated local + GitHub Actions tests.

## Next iterations (not shipped)
1. OAuth, sandbox-tested HubSpot CRM and consent/field mapping, and n8n automation with traceable audit IDs.
2. Gmail or transactional-email integration with a separate *send confirmation* gate, opt-outs, unsubscribe handling and domain compliance.
3. True AI-assisted copy generation with user-approved provider connection, privacy filters and prompt-injection defenses; human review remains mandatory.
4. Staff accounts, RBAC, tenant isolation, credential rotation, GDPR/CCPA workflows, record deletion and backup/restore.
5. Lead enrichment only with permitted sources, disclosed provenance and applicable legal compliance.
6. Background job worker, retries, queues, metrics and monitored production deployment.
7. CRM-specific end-to-end provider sandbox tests and real-user acceptance criteria.

**Current priority:** Verify a trustworthy functioning demo before introducing sensitive external integrations.
