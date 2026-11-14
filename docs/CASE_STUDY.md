# RevenuePilot Pro — Engineering case study

**Raja Channa / NextGen Tech Solutions**  
**Focus:** explainable lead qualification, secure inbound routing, sales task tracking and human-controlled outreach.

## The customer problem

Small and medium service businesses often receive inquiries from multiple sources but have difficulty prioritizing them, capturing relevant details and following up consistently. Spreadsheets lose context, and unreviewed automatic messaging creates reputational and regulatory risk.

## Solution demonstrated by this repository

A locally runnable, single-operator system that centralizes inbound inquiries and sales workflow **without claiming real customers, actual AI conversion predictions or revenue growth**.

1. **Lead intake and duplicate protection:** Strict JSON schema, email normalization and atomic SQLite uniqueness constraints.
2. **Explainable ranking:** Deterministic business heuristics score disclosed budget, detail, urgency, company and source. Every score includes reasons; absence of permission caps priority. This is **not** a trained or calibrated model.
3. **Sales stage transitions:** New → Qualified → Contacted → Meeting → Won/Lost, with guarded transitions and timestamped audit metadata. It cannot prove that a sale occurred.
4. **Contact-sensitive outreach:** Drafted email templates contain no customer requirement details beyond a basic greeting; creation requires recorded consent, and review requires explicit human approval. There is **no send action**.
5. **Reminders, not spam:** Create and complete due tasks. No background email or external calendar job executes.
6. **Signed form webhook:** Distinct HMAC secret, timestamp and request-body verification; replaying the same event identifier does not create a duplicate lead.
7. **Operator dashboard:** Mobile-friendly workspace for qualification, pipeline, manual draft review, task list, safe CSV import/export and local analytics.

## Client acceptance demo

Run `python scripts/demo.py` in a test installation. It creates a *temporary* SQLite database, adds a synthetic lead, validates a duplicate rejection, moves it to Qualified, generates an outreach draft, reviews the draft, creates a follow-up task and reads a metrics summary. It does not send email, place calls, post to a CRM or use a real AI provider.

## Implementation decisions

| Decision | Practical value | Limitation |
| --- | --- | --- |
| SQLite uniqueness plus `BEGIN IMMEDIATE` | Prevents same-email duplication under local concurrent writes | No horizontal database scale |
| Rationale-based priority scores | Transparent sales triage | Not predictive ML or a guarantee |
| Consent-gated templates | Prevents accidental unapproved outreach through the tool | Full consent and opt-out lifecycle not built |
| Human approve/reject state | Clear human-review checkpoint | Approval does not send email |
| Authenticated HMAC webhook | Verifies inbound form payload integrity | No provider deployment or remote E2E test |
| PII-minimized audit events | Keeps change history without duplicating contact details | Full enterprise audit compliance not implemented |
| Local CSV export escaping | Basic formula-injection protection | Sensitive exports still need handling safeguards |

## Commercial implementation path

- Discovery: map the client's existing CRM, lead channels, permissions, opt-outs, and sales stages.
- Integration milestone: connect customer-owned sandbox APIs (HubSpot / n8n / Gmail only when chosen and authorized).
- Pilot milestone: verified incoming leads, automation trace, accurate pipeline state and staff-approved outreach.
- Production milestone: monitoring, RBAC, consent lifecycle, legal review, incident response and reconciliation reporting.

**No guarantee of sales volume, higher conversions, appointment counts or return on investment.**

[Source and API](../README.md) · [Client brief](CLIENT_BRIEF.md) · [NextGen Tech Solutions](https://nextgentechdev.com)
