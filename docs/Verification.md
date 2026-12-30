# Verification record

The final reconstruction was tested on Linux with Python 3.12, Node 24 and Next.js 16. The fixtures are fictional. No paid model request or financial transaction was made.

| Check | Observed result |
| --- | --- |
| Python tests | 17 passed. Thirteen core cases and four adapter contract cases. |
| Fresh local database | Nine sample cases yielded four automatic approvals totalling ₹5,346 and five human pauses. |
| Checkpoint recovery | Closed and reopened the app with SQLite. Human approval and denial both resumed. A second decision was rejected. |
| Ledger and ownership | Repeated returns and reversals blocked. A separate buyer could not access another buyer's order or photo. Customer could not approve. Audit trigger rejected a change. |
| Failure behaviour | An unreachable OPA endpoint held processing without a credit. An admin retry succeeded after restoration. |
| PostgreSQL, Redis and arq | Started the server binaries directly with an independent arq worker. Nine initial jobs plus one resumed denial completed. Verified the affected case's audit chain. |
| Frontend | Next.js production build passed. Browser journey in Chromium covered trace and audit tabs, role switching, a purchase, a damaged item claim, staff approval, customer status, ledger reversal and a mobile case view. |
| MCP | Started the included MCP server, listed its tools and exercised normalisation over streamable HTTP directly. |
| Notebook | Executed all Python cells in order, including automatic approval, an interrupted claim, human resume and an overdue claim. |
| Compose | Parsed both files and validated them against the Compose Specification JSON schema. Generated the Keycloak realm locally. |

## Limits

The live browser test used the role-switching demo. Windows batch execution, Docker image pulls and the full multi-container stack were not run here. Docker was unavailable. The standalone PostgreSQL and worker run did not include Keycloak or gateway services. OPA denial, Qdrant result handling and gateway token accounting used controlled test responses. Langfuse, ContextForge, Bifrost, MinIO, MailHog, Grafana, Prometheus scraping, Vault and external vision weights still require a live integration check. No production fraud detection performance is claimed.

## Full-stack acceptance checklist

1. Sign in as each of the three Keycloak accounts. Confirm the API rejects a missing bearer token on /v1/desk and the reviewer cannot access the admin ledger.
2. Place an order, claim damage and attach a test JPEG. Check that the reviewer can see the image and that the object name in MinIO matches the content digest in the submitted audit event.
3. Approve a claim, check MailHog, verify the credit under Refund ledger and reverse it. Check the negative entry and audit event. Verify open cases come back after a worker restart.
4. Open Prometheus targets and the Grafana dashboard. With optional services enabled, review a fresh trace, confirm both language stages and provider token counts, then test an unavailable gateway with dummy data.
5. Check the vision model IDs and output labels on your own labelled test set. Reject deployment if expected failures release a credit or customer data appears in unauthorised views.
