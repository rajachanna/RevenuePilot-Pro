# Architecture & data boundaries

```mermaid
flowchart LR
  A[Operator or CSV import] --> B[FastAPI validation]
  W[Signed lead form] --> H[HMAC timestamp validation]
  H --> B
  B --> C[SQLite deduplicated leads]
  C --> S[Explainable score + reasons]
  C --> P[Guarded pipeline]
  C --> D[Draft templates]
  D --> E{Human review}
  E -->|Approve / Reject| F[Stored review decision ONLY]
  C --> T[Manual follow-up tasks]
  S --> U[Operator dashboard]
  P --> U
  F --> U
  T --> U
```

### Trust model

The backend only accepts the local `X-Operator-Key` for CRM endpoints. A separate `RP_WEBHOOK_SECRET` protects incoming lead-form payloads. No CRM write APIs, emails, social messages or AI vendor calls are made.

### Privacy boundaries

Contact data is stored in a local SQLite database. Audit entries refer to entity IDs and metadata, not names or emails. CSV exports are restricted to the operator and escaped against basic spreadsheet injection attacks. Local SQLite does not provide enterprise encryption or tenant isolation.
