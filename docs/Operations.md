# Operator guide

## Choose one runtime

| Capability | python run.py | python run.py --stack |
| --- | --- | --- |
| Web and API | Next.js App Router and FastAPI | Same UI, Node 24, Python 3.13 containers |
| Identity | Signed local role selector | Keycloak, Auth.js, PKCE and JWKS |
| Data and checkpoints | Separate SQLite files | PostgreSQL with async SQLAlchemy and LangGraph tables |
| Worker and live updates | In-process dispatcher and WebSocket | Redis, arq, pub/sub and WebSocket |
| Retrieval | Local cosine similarity | Local Qdrant, same vectoriser |
| Policy | In-process allowlist | Same allowlist plus mandatory OPA |
| Images | Sanitised local files | MinIO with credentials loaded through development Vault |
| Monitoring | Audit view, JSON, API metrics | Also MailHog, Grafana and Prometheus |
| Optional integrations | Local endpoints with additional packages | Bifrost, ContextForge, Langfuse and CPU vision adapters below |

Both modes are for local development. Use synthetic data only. The small demo allows anyone at the keyboard to switch roles. Do not expose either setup publicly as configured. No credentials are bundled. The app runs while your laptop and the local processes are running.

## Compose setup

1. Keep Docker Desktop running with Linux containers. Stop the Python demo first. The full set of services needs substantially more memory and disk than the basic demo.
2. Run `python run.py --prepare-stack` from the extracted project. This generates **.stack.env** with local passwords and **.generated/realm.json** with a Keycloak realm. Both are ignored by Git. Keep them private and keep the same credentials when reusing volumes.
3. Validate with `docker compose --env-file .stack.env config -q`. Run `python run.py --stack`. Wait for Keycloak and the worker. Use `docker compose --env-file .stack.env ps` in another terminal to check startup.
4. Visit [the app](http://localhost:3000). Sign in as **customer**, **reviewer** or **admin** with the generated DEMO_PASSWORD. Each account sees a different workspace. The sign-out button is next to the name. Sign in again to change role. Use a separate private window if you want two roles at once. The Keycloak realm stays in its H2 volume and is imported on first creation.
5. Use Shop to make test orders for any new customer. The external provider integrations are off by default.
6. Run `python run.py --stop` when finished. To stop optional profiles use the same Compose flags used to start them with down instead of up. Keep named volumes for your next run. Development Vault is ephemeral. After restarting it, run the vault-init service again before restarting the API and worker.

| Local URL | Purpose |
| --- | --- |
| [localhost:3000](http://localhost:3000) | Application |
| [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) | API schema. Protected operations require bearer tokens. Use the web app to exercise them. |
| [127.0.0.1:8000/health](http://127.0.0.1:8000/health) | API liveness |
| [localhost:8080](http://localhost:8080) | Keycloak master account rgadmin with KC_PASSWORD |
| [localhost:8025](http://localhost:8025) | MailHog inbox for simulated notifications |
| [localhost:9001](http://localhost:9001) | MinIO console, returnguard with S3_PASSWORD |
| [localhost:9090](http://localhost:9090) | Prometheus targets, queries and alerts |
| [localhost:3001](http://localhost:3001) | Grafana admin with GRAFANA_PASSWORD. Open ReturnGuard operations. |

The base stack uses internal addresses for Redis, PostgreSQL, Qdrant, OPA and Vault. The JWT signing key, database password and Vault bootstrap material live in environment variables. The development Vault root token is unsuitable for production.

## Additional services

### Groq or OpenAI through Bifrost

The embedded classifier, model and policy engine run without these services. Turning on the language gateway sends the selected reason and customer note to the provider. Use synthetic data and an approved account. Provider usage may cost money. Photos, names and order IDs are excluded from the constructed prompt, but a customer could still type private data.

1. Start `docker compose --env-file .stack.env --profile llm up -d --build`. Go to [Bifrost](http://localhost:8088). Configure a provider, its key, permitted models and budget or rate limits. Use an exact model ID available in that account.
2. Add `BIFROST_URL=http://bifrost:8080` and `LLM_MODEL=groq/openai/gpt-oss-20b` to .stack.env if that model is enabled. LLM_FALLBACK can hold an additional configured provider/model route. Leave the fallback empty if only one provider is authorised.
3. Optional USD_PER_MILLION is JSON mapping the provider's exact returned model ID to a pair of input and output USD prices per million tokens. Use actual billed rates. The trace shows unknown cost when no price is available. The example in tests/test_optional.py uses fictional prices.
4. Run the same Compose command again. Make a new return. Inspect Intake and Explanation under Agent trace. Existing completed cases retain their original traces. Remove BIFROST_URL and recreate to switch back.

### MCP with IBM ContextForge

Run `docker compose --env-file .stack.env --profile mcp up -d --build`. In [ContextForge](http://localhost:4444/admin), use admin@returnguard.test and DEMO_PASSWORD. Register the streamable HTTP gateway at `http://tools:8070/mcp` with no upstream authentication on the isolated local network. Add just normalize_claim to a virtual server. Generate a scoped client token. Copy that virtual server's streamable endpoint into CONTEXTFORGE_URL in .stack.env, replacing the host with contextforge:4444. Set CONTEXTFORGE_TOKEN to the token. Rerun the Compose command. The adapter checks that exactly one matching tool exists and compares its output against local normalisation. A mismatch stops processing. Re-register after removing the gateway container, whose development database is temporary.

### Langfuse v3

Use the combined configuration. It creates a separate trace database, cache, ClickHouse, web service and ingestion worker. The base MinIO instance stores events in a separate bucket.

```sh
docker compose --env-file .stack.env -f docker-compose.yml -f infra/langfuse.yml up -d --build
```

After provisioning, use [Langfuse](http://localhost:3002) with admin@returnguard.test and DEMO_PASSWORD. Create a new order and return to verify spans. The optional exporter sends case IDs, stage metadata and timings, and model usage if present. Staff-only audit records are authoritative for full inputs, exact prompts, fees and revisions. Span end times reflect export time and durations reflect node execution. The versioned prompt registry is a JSON file in app/agents, managed through source control. Langfuse UI edits do not modify the running prompts. The local workflow still completes if export fails. Check rg_integration_errors_total in Prometheus. If using several optional services, keep their --profile and -f arguments together.

### CPU vision

The basic evidence path supports JPEG, PNG and WebP up to 3 MiB, at most 16 million pixels and at least 32 pixels per side. Without weights a human checks every uploaded photo. No generative detector weights are shipped.

To add inference put trusted, locally saved, Transformers-compatible model directories at models/clip and models/detector. The first should support zero-shot-image-classification, for example a locally saved CLIP ViT-B/32. The second should be a validated real-versus-synthetic image classifier. Set VISION=1, CLIP_PATH=/models/clip, DETECTOR_PATH=/models/detector and FAKE_LABEL to the exact synthetic class name in .stack.env. Rebuild using --build. Test both kinds of photos before relying on scores. Invalid weights or an unknown label stop the run. These scores can send a request to review and cannot deny it.

## Tests and debugging

The API tests use a temporary database and credentials. Run in a Python environment with the dev dependencies.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

For the optional browser check, start a fresh local demo with nine seeded cases. In a second terminal with the same dependencies run `python -m playwright install chromium`, then `python tests/browser_flow.py`. This creates and reverses a synthetic refund and writes screenshots into artifacts/. The CI workflow also checks the production build, Compose configuration and Rego tests.

| Symptom | Check |
| --- | --- |
| Python or npm missing | Install Python 3.12 or 3.13 plus Node.js 22 or 24, reopen the terminal, run python --version and npm --version. |
| Blank page or 403 on a write | Use http://localhost:3000 exactly. Clear old site cookies when moving between modes. Check ports 3000 and 8000 are free. |
| Processing persists | Check the terminal and /health. In Compose use `docker compose --env-file .stack.env logs --tail 80 api worker redis`. Check OPA and Qdrant if a case goes on hold. |
| Keycloak is starting | Wait for import, confirm http://localhost:8080/realms/returnguard/.well-known/openid-configuration loads, then sign in again. |
| Customer sees no orders | Use Shop and Buy now. Returned items move from My orders to My returns. |
| Unexpected review | Inspect Agent trace. Missing photos, a conflicting note and repeated returns may independently require review. |
| Retry a failed run | Fix the service, sign in as admin, open the failed case, choose Retry checks and give a reason. |
| Need fresh fixtures | Stop the demo, rename data/ to a backup folder and restart. Keep the two database files and evidence folder together. |

For API-only development after setup run `python -m uvicorn app.main:app --port 8000`. For frontend development pass the same RG_SECRET to the web process and run `npm run dev` from web/. Use the launcher for the usual one-command flow.
