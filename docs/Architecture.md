# How a return travels through the system

Imagine Aarav buys a ₹1,199 sweatshirt. He selects **Size or fit**, confirms the item is unused and types “Too small”. The API loads the paid amount and delivery timestamp from his order. It calculates the age at submission and recent history, then stores a snapshot. A background worker picks up the case. Changing the browser request cannot set the price or choose the buyer.

Replace the sweatshirt with ₹6,499 headphones. Even if the behavioural risk score is only 1, the amount alone pauses the graph. This is a useful viva demonstration because it separates a model's estimate from the company's authority to release a credit.

## Workflow

```mermaid
flowchart TD
  U["Browser"] --> W["Next.js and Auth.js"]
  W --> K["Keycloak"]
  W --> A["FastAPI"]
  A --> D["Order and case database"]
  D --> J["Dispatcher and queue"]
  J --> G["LangGraph worker"]
  G --> E["Evidence, rules and scoring"]
  E --> C{"Safe to approve?"}
  C -->|Yes| L["Record demo credit"]
  C -->|No| H["Pause for human review"]
  H --> R{"Reviewer decision"}
  R -->|Approve| L
  R -->|Deny| X["Close without credit"]
  L --> T["Audit and notify"]
  X --> T
  L --> V["Admin reversal"]
  V --> T
```

## Inside the graph

Each node gets its own entry in the shared ReturnState. The capability wrapper checks its identity before running its action. The trace stores outputs, model and prompt identifiers, versions and duration. The original facts plus preceding outputs reconstruct each node's input. When a language provider is enabled the exact messages it received are in staff-only audit data. Do not submit sensitive data.

| Stage | Work and boundaries |
| --- | --- |
| 1. Quality | Checks amount, dates, allowed reason and category window. Invalid API payloads are rejected earlier. |
| 2. Planner | Selects evidence checks and sets the review priority. Critical controls always run. |
| 3. Intake | Normalises text, compares TF-IDF intent with the selected reason and flags ambiguous or conflicting instructions. Optional LLM can add uncertainty. |
| 4. Policy | Retrieves matching clauses by cosine similarity. Adds every mandatory rule independently. The two highest positive matches are candidates. |
| 5. Image | Validates type and size, re-encodes images, detects duplicate content, flags poor detail and selected generation metadata. Optional CPU CLIP and a labelled classifier add product and synthetic-image signals. |
| 6. Behaviour | Scikit-learn logistic regression evaluates four numeric signals. A separate rule catches three earlier requests in 30 days. |
| 7. Decision | Combines flags into a recommendation. No model has write access to the ledger. |
| 8. Critic | Recomputes eligibility from server facts and tool results. A recommendation alone cannot authorise anything. |
| 9. Explanation | Summarises the evidence using a deterministic template. An optional LLM drafts an internal note. The customer receives the approved template or human reason. |
| 10. Governance | Auto-approves eligible cases. Otherwise calls interrupt(). The reviewer endpoint records an authenticated decision, then the worker resumes that same thread. |

## What the AI contributes

The default build performs local retrieval, text matching and supervised inference. The specialised nodes share one workflow. They are not ten independent chatbots. The fitted model trains deterministically from 2,500 generated examples using a fixed seed of 404. The feature order is recent returns capped at eight, photo reuse, a claim outside the delivery window and unconfirmed condition. The target is a simulated need for review. Scores have no demonstrated accuracy on real fraud data. A photo hash catches exact matches after re-encoding. File metadata and image classification can both be wrong. A person checks uncertain cases. Without optional weights every uploaded image requires review.

Groq or OpenAI through Bifrost can add second opinions at intake and explanation. ContextForge can expose a read-only normaliser using MCP. No gateway, subscription, embedding key or cloud vector database is needed for the default project. Local and Qdrant modes use the same TF-IDF vectors. Versions are in app/agents/prompts.json and app/config.py. Model usage is zero for local rules. Hosted costs stay unknown if the provider omits tokens or an exact model rate is missing.

## Policy assumptions

IND-2026.1 is a fictional merchant policy. Prices are whole rupees, one SKU per order, full refund only. The window includes day 7 for electronics or day 14 for other products. ₹3,000 or more, late items, unclear statements, missing required evidence, photo anomalies, review score of at least 55, and unconfirmed condition go to review. Automatic credits require every check to pass. A human can approve an exception. The app never automatically denies a claim. The admin can reverse an approved demo credit once. A denied case stays closed. A production appeals process is future work.

## Failure and trust model

* SQLite is for one demo API process. The larger stack uses PostgreSQL row locking and an async checkpointer. The database keeps queued and resolving cases. The dispatcher scans again after a crash, and arq deduplicates jobs by case ID. If a graph already finished, the worker reads the saved outcome before committing. It rechecks the submitted facts and recorded human answer. Unique order and ledger constraints protect the financial side effect.
* Agent IDs describe capabilities within one trusted worker process. OPA can veto declared operations. The agents do not have independent workload certificates. Failures of configured core controls pause processing as failed. After fixing the problem an admin can retry. Language gateway failures send the case to a human. Mail, live updates and external traces are best-effort after commit. Polling provides a fallback.
* Each case has a SHA-256 event chain. Database triggers prevent ordinary updates and deletes to audit and ledger rows. A privileged database operator could bypass triggers or rewrite a complete chain. A production service would need external immutable anchors, separate database privileges, retention rules, signed payment events, service identities, network isolation and redaction.
* Local sessions are for learning. The Compose version uses the OIDC code flow with PKCE, an HTTP-only encrypted Auth.js session, a server-side proxy and FastAPI JWT issuer, audience, signature and expiry validation. The browser uses a short-lived ticket to open a refresh socket. Localhost uses HTTP and WS. Use HTTPS and WSS with a trusted proxy before network deployment.

## Illustrative business case

Assume 10,000 monthly claims, 4 minutes per manual review, 45% safely automated and ₹250 per staff hour. Estimated capacity released is 10,000 × 0.45 × 4 / 60 = 300 hours, worth ₹75,000 a month before costs. At ₹15,000 in monthly operating expenses, the remaining capacity value is ₹60,000 before incorrect refunds, setup and escalation costs. Thirty extra incorrect ₹2,000 credits would consume that amount. These are assumptions, not measured savings.

For a real pilot, run in shadow mode, have independent reviewers label outcomes and compare false approvals, review rate, turnaround time, reversal rate and loss by category. Check calibration and label drift before changing the rules. Add a policy owner, a version migration plan, customer appeals and reconciliation with a sandbox payment provider before considering live money.

## Curriculum map

The seven visible sections correspond to the business problem and demo in the README, the platform in Operations, the customer journey, the ten core nodes, staff review and admin actions, setup plus test commands, and the pilot improvements above. Closed lecture titles and private course code were not available.
