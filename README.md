# ReturnGuard

A working returns desk for a fictional Indian e-commerce store. Buy an item, submit a return, follow a ten-stage LangGraph run and decide a flagged case. The admin can reverse a demo credit and verify the audit record.

**[Open the interactive demo](https://banenoluvishnu-ai.github.io/ReturnGuard/)** · [Architecture](docs/Architecture.md) · [Runbook](docs/Operations.md) · [Test results](docs/Verification.md)

![ReturnGuard reviewer inspecting a flagged headphone return](assets/review-queue.png)

## Try the two versions

| Version | How it works |
| --- | --- |
| GitHub Pages | Switch between customer, reviewer and admin. A browser-side simulation uses sample orders, local scoring and a simulated ledger. Changes stay in your browser. Use fictional notes and photos only. |
| Full application | Run the Python and Next.js project below to use FastAPI, real LangGraph interrupts, durable checkpoints, policy retrieval and transactional audit records. The Docker option adds the worker and infrastructure. |

For a quick comparison, submit a size issue for the sweatshirt and a damage claim for the headphones. Open the second case as a reviewer to see why the two requests took different paths.

## Start on Windows

1. Clone this repository or extract the complete ZIP. Use a short path such as `C:\Projects\ReturnGuard`.
2. Install Python 3.12 or 3.13 and Node.js 22 or 24 with npm. Enable **Add Python to PATH** during installation. Reopen the terminal.
3. Double-click **Start-Windows.bat** or run `python run.py` from this folder. The first start needs internet to install Python and Node packages and build Next.js. Later runs reuse the installation. Keep the terminal open.
4. Open [localhost:3000](http://localhost:3000) if the browser does not open. Use this exact host for the origin check. Stop with Ctrl+C. Restart with the same command. Orders and review checkpoints persist under data/.

On macOS or Linux use `python3 run.py` with the same prerequisites. Use a current 64-bit interpreter. If you have multiple Python versions on Windows, use `py -3.12 run.py`.

No API key, database account or Docker installation is required for the default demo. It uses local CPU models, SQLite and an embedded dispatcher. Demo role switching is intentional and suitable only for your machine. Never expose demo mode on the internet. Payments, delivery and the sample people are fictional. Use test photos and notes.

## A five-minute demo

1. Start as **Reviewer**. Wait for nine seeded cases to finish. Open RG-1048. The headphones cost ₹6,499 and the customer reported damage without a photo. Open **Agent trace**. Nine stages finished and the governance gate is waiting. Open **Audit log** for original inputs, actor identities, versions and a JSON export.
2. Use the top-right role menu to choose **Customer**. Under **My orders**, open the ₹1,199 sweatshirt. Choose **Size or fit**, tick **Unused and in original packaging** and type “Too small”. Submit. It should be approved automatically on a fresh demo. Check **My returns**.
3. Return the headphones with reason **Damaged**. Submit with or without a photo. The high amount always requires review. Switch to **Reviewer**, find the new case by buyer name or ID and choose **Approve refund** or **Deny**. Write an explanation. It will be shown to the customer. Only staff can submit decisions.
4. Switch back to **Customer** and open **My returns**. Inspect the result. Switch to **Admin**, open **Refund ledger**, select a credit and **Reverse credit**. The ledger records an equal, negative entry. A reversal never removes the original refund.
5. Use **Shop** to make new test orders. Each purchase creates a single delivered order. Requests cannot be duplicated. After three returns by one customer in the last 30 days even inexpensive requests go to a person.

## Learn the code in this order

| File | What to look for |
| --- | --- |
| 15_returnguard.ipynb | Run three approval scenarios without starting the server. |
| app/agents/graph.py | TypedDict state, node functions, the independent eligibility check and interrupt(). |
| app/engine.py | Durable per-return thread IDs, replay after failure, Command(resume=...), one refund per case. |
| app/tools/ | Retrieval, image checks, risk scoring, governed LLM calls and the MCP adapter. |
| app/routes/api.py | Order ownership, submission, decisions, ledger, ticket and audit API. |
| app/db/ | Schema, case snapshots, sample orders, append-only event and ledger tables. |
| web/app/ | Next.js customer shop, queue, case details, audit trace and server-side API proxy. |
| docs/Architecture.md | Design choices, policy, model limitations, business case and improvements. |
| docs/Operations.md | Docker stack, optional gateways, credentials, tests and troubleshooting. |
| docs/Verification.md | What was run and which integrations still need a local check. |

To use the notebook after the first start, install ipykernel with `.venv\Scripts\python -m pip install ipykernel` on Windows or `.venv/bin/python -m pip install ipykernel` elsewhere. Select the project environment as the notebook kernel. Run all cells from the repository root.

## Docker option

Install and start Docker Desktop with Compose v2. Stop the regular demo, then run `python run.py --stack`. This builds the role-protected version with PostgreSQL, Redis, arq, Keycloak, OPA, local Qdrant, MinIO, Vault, MailHog, Prometheus and Grafana. See [Operations](docs/Operations.md) for accounts, optional services and setup. Use `python run.py --stop` to shut it down while retaining normal data volumes.

This is a portfolio and teaching implementation. It does not integrate a live commerce store or payment processor. All example policies, prices and identities are fictional.

## Rebuild the Pages demo

The static site is served from `main` → `/docs`. Its React source and local simulation live in [web/demo](web/demo). The demo has no access to the server or payment infrastructure. Each browser stores its own cases. For a fresh set of orders, use a new private window.

Run on Linux x64 with glibc and Node 24 to use the pinned Next.js compiler.

```sh
cd web
npm ci
cd demo
node smoke.cjs
node build.cjs
cd ../..
python3 -m http.server 8080 --bind 127.0.0.1 --directory docs
```

Open [localhost:8080](http://localhost:8080). Commit the updated bundle and any asset changes with the source. The static shell and its stylesheet live in `docs/`. The model parameters and fixtures in `web/demo/model.json` are a snapshot. Review them when changing the Python risk model or policy. Third-party notices are in [licenses.txt](docs/licenses.txt).
