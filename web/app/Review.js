import { useEffect, useState } from "react";
import {
  Inbox,
  Clock3,
  IndianRupee,
  Search,
  X,
  Workflow,
  Fingerprint,
  RotateCcw,
  CircleAlert,
  CircleX,
  CircleCheck,
  Bot,
  ArrowLeft,
  Download,
  MessageSquareText,
  ListChecks,
  ExternalLink,
} from "lucide-react";
import {
  api,
  Photo,
  Badge,
  Empty,
  labels,
  money,
  date,
  ago,
  closed,
} from "./shared";
const stages = {
  quality: "Data quality",
  planner: "Planner",
  intake: "Intake",
  policy: "Policy retrieval",
  image: "Image checks",
  behavior: "Behaviour model",
  decision: "Decision",
  critic: "Critic",
  explanation: "Explanation",
  governance: "Governance gate",
};
function Stats({ cases }) {
  const review = cases.filter((c) => c.status === "review").length;
  const approved = cases.filter((c) => c.status === "approved");
  const auto = approved.filter(
    (c) => c.result.governance?.by === "agent:governance",
  ).length;
  return (
    <div className="stats">
      {[
        ["Total requests", cases.length, Inbox, "blue"],
        ["Needs review", review, Clock3, "amber"],
        ["Auto-approved", auto, Bot, "green"],
        [
          "Refunded",
          money(approved.reduce((n, c) => n + c.amount, 0)),
          IndianRupee,
          "purple",
        ],
      ].map(([label, val, Icon, color]) => (
        <div className="stat panel" key={label}>
          <div className={"tile " + color}>
            <Icon size={20} />
          </div>
          <div>
            {label}
            <strong>{val}</strong>
          </div>
        </div>
      ))}
    </div>
  );
}
function Audit({ c }) {
  const [data, set] = useState();
  useEffect(() => {
    api("returns/" + c.id + "/audit")
      .then(set)
      .catch((e) => set({ error: e.message }));
  }, [c.id, c.revision]);
  if (!data || data.error) return <p>{data?.error || "Verifying events…"}</p>;
  return (
    <>
      <div className="row between block">
        <strong className={data.valid ? "ok" : "danger"}>
          <Fingerprint />{" "}
          {data.valid ? "Hash chain verified" : "Integrity check failed"}
        </strong>
        <a
          download={c.id + ".json"}
          href={
            "data:application/json;charset=utf-8," +
            encodeURIComponent(JSON.stringify(data, null, 2))
          }
        >
          <Download /> JSON
        </a>
      </div>
      {data.events.map((e) => (
        <details key={e.seq}>
          <summary>
            {e.seq}. {e.action} · {e.actor}
            <small>{new Date(e.created).toLocaleTimeString()}</small>
          </summary>
          <pre>{JSON.stringify(e, null, 2)}</pre>
        </details>
      ))}
    </>
  );
}
function Trace({ c }) {
  const trace = c.result.trace || [],
    calls = trace.map((e) => e.usage);
  const cost = calls.some((u) => u.cost_usd == null)
    ? "Unknown cost"
    : "$" + calls.reduce((n, u) => n + u.cost_usd, 0).toFixed(6);
  return (
    <div className="trace">
      <p>
        {trace.length} of 10 stages complete ·{" "}
        {calls.some((u) => u.input_tokens == null)
          ? "Unknown"
          : calls.reduce(
              (t, u) => t + u.input_tokens + u.output_tokens,
              0,
            )}{" "}
        tokens · {cost}
      </p>
      {trace.map((e, i) => (
        <details key={e.agent}>
          <summary>
            <span className="ord">{i + 1}</span>
            {stages[e.agent]}
            <small>{e.ms} ms</small>
          </summary>
          <p>
            {e.model} · {e.policy}
          </p>
          <pre>{JSON.stringify(e, null, 2)}</pre>
        </details>
      ))}
      {c.status === "review" && (
        <p className="notice">
          <Clock3 /> Governance gate paused for a reviewer
        </p>
      )}
    </div>
  );
}
function Detail({ c, role, act, back }) {
  const [tab, set] = useState("Overview");
  const f = c.facts,
    t = c.result;
  return (
    <section className="panel detail">
      <div className="caseHead row between">
        <div className="row">
          <button
            onClick={back}
            className="icon mobile"
            aria-label="Back to cases"
          >
            <ArrowLeft />
          </button>
          <h2>{c.id}</h2>
          <Badge c={c} />
        </div>
        <small>{date(c.created)}</small>
      </div>
      <div className="item row">
        <Photo item={c} />
        <div className="grow">
          <h3>{c.name}</h3>
          <small>
            {c.variant} · {c.order}
          </small>
        </div>
        <strong>{money(c.amount)}</strong>
      </div>
      <div className="tabs">
        {[
          ["Overview", ListChecks],
          ["Agent trace", Workflow],
          ["Audit log", Fingerprint],
        ].map(([k, I]) => (
          <button
            key={k}
            className={tab === k ? "selected" : ""}
            onClick={() => set(k)}
          >
            <I />
            {k}
          </button>
        ))}
      </div>
      <div className="body">
        {tab === "Audit log" ? (
          <Audit c={c} />
        ) : tab === "Agent trace" ? (
          <Trace c={c} />
        ) : (
          <>
            <div className="facts">
              {[
                ["Customer", c.customer],
                ["Return reason", c.reason],
                [
                  "Time since delivery",
                  f.age === 0
                    ? "Same day"
                    : f.age === 1
                      ? "1 day at request"
                      : f.age + " days at request",
                ],
                [
                  "Condition",
                  f.unused ? "Unused, packaged" : "Needs inspection",
                ],
              ].map(([k, v]) => (
                <div key={k}>
                  <small>{k}</small>
                  <b>{v}</b>
                </div>
              ))}
            </div>
            {c.note && (
              <div className="quote">
                <MessageSquareText />
                <span>“{c.note}”</span>
              </div>
            )}
            {c.hasPhoto && (
              <a
                className="proof"
                href={"/api/desk/returns/" + c.id + "/photo"}
                target="_blank"
                rel="noreferrer"
              >
                <img
                  alt="Submitted evidence"
                  src={"/api/desk/returns/" + c.id + "/photo"}
                />{" "}
                View attached photo <ExternalLink />
              </a>
            )}
            {t.critic ? (
              <div className="analysis">
                <div className="row between">
                  <h3 className="row">
                    <Bot /> Agent assessment
                  </h3>
                  <span className="modelScore">
                    Risk score <b>{c.score}/100</b>
                  </span>
                </div>
                <p>
                  {t.critic.auto && !t.explanation.usage?.failure
                    ? "Eligible for automatic approval"
                    : "Human review required"}
                </p>
                {c.flags.map((r) => (
                  <div className="flag" key={r}>
                    <CircleAlert />
                    {r}
                  </div>
                ))}
                {t.explanation.usage?.failure && (
                  <div className="flag">
                    <CircleAlert />
                    Explanation unavailable
                  </div>
                )}
                {t.explanation.advisory && (
                  <p>Model suggestion · {t.explanation.advisory}</p>
                )}
                <details>
                  <summary>Policy evidence · {t.policy.version}</summary>
                  {Object.entries(t.policy.citations).map(([k, v]) => (
                    <p key={k}>
                      <b>{k}</b> {v}
                    </p>
                  ))}
                </details>
              </div>
            ) : (
              c.status !== "failed" && <p>Running checks…</p>
            )}
            {c.error && (
              <p className="notice">
                Processing paused · {c.error}. An admin can retry after fixing
                the cause.
              </p>
            )}
            {closed(c) && <p className="notice">{c.outcome}</p>}
          </>
        )}
      </div>
      {c.status === "review" && (
        <div className="actions row">
          <button className="deny" onClick={() => act(c, "denied")}>
            <CircleX /> Deny
          </button>
          <button className="primary" onClick={() => act(c, "approved")}>
            <CircleCheck /> Approve refund
          </button>
        </div>
      )}
      {role === "admin" && ["approved", "failed"].includes(c.status) && (
        <div className="actions row">
          <button
            onClick={() =>
              act(c, c.status === "approved" ? "reverse" : "retry")
            }
          >
            <RotateCcw />{" "}
            {c.status === "approved" ? "Reverse credit" : "Retry checks"}
          </button>
        </div>
      )}
    </section>
  );
}
export default function Review({ data, page, act, initial }) {
  const [filter, setFilter] = useState(
      page === "history" ? "closed" : "pending",
    ),
    [q, search] = useState(""),
    [id, select] = useState(initial || ""),
    [open, expand] = useState(Boolean(initial));
  const group = data.cases.filter(
    (c) => filter === "all" || (filter === "closed" ? closed(c) : !closed(c)),
  );
  const rows = group.filter((c) =>
    [c.name, c.id, c.order, c.customer, c.reason, labels[c.status]]
      .join(" ")
      .toLowerCase()
      .includes(q.toLowerCase()),
  );
  const c = rows.find((x) => x.id === id) || rows[0];
  return (
    <>
      <Stats cases={data.cases} />
      <main className={"work " + (open && c ? "showCase" : "")}>
        <section className="panel inbox">
          <div className="filters">
            <div className="row between">
              <h2>
                Requests <span className="count">{rows.length}</span>
              </h2>
              <select
                aria-label="Status filter"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
              >
                <option value="pending">Open</option>
                <option value="closed">Closed</option>
                <option value="all">All cases</option>
              </select>
            </div>
            <div className="search row">
              <Search />
              <input
                placeholder="Search cases, products or customers"
                value={q}
                onChange={(e) => search(e.target.value)}
              />
              {q && (
                <button
                  aria-label="Clear"
                  className="icon"
                  onClick={() => search("")}
                >
                  <X />
                </button>
              )}
            </div>
          </div>
          <div className="list">
            {rows.map((r) => (
              <button
                key={r.id}
                className={"caseRow " + (c.id === r.id ? "selected" : "")}
                onClick={() => {
                  select(r.id);
                  expand(true);
                }}
              >
                <Photo item={r} />
                <div className="grow">
                  <div className="row between">
                    <b>{r.name}</b>
                    <strong>{money(r.amount)}</strong>
                  </div>
                  <div className="meta">
                    {r.id} · {r.customer}
                  </div>
                  <div className="row between">
                    <Badge c={r} />
                    <small>{ago(r.created)}</small>
                  </div>
                </div>
              </button>
            ))}
            {!c && (
              <Empty title={q ? "No matching cases" : "No requests here"}>
                <button
                  onClick={() => {
                    search("");
                    setFilter("all");
                  }}
                >
                  See all cases
                </button>
              </Empty>
            )}
          </div>
        </section>
        {c ? (
          <Detail
            key={c.id}
            c={c}
            role={data.user.role}
            act={act}
            back={() => expand(false)}
          />
        ) : (
          <div className="panel silent">
            <Empty title="Select a return to inspect it" />
          </div>
        )}
      </main>
    </>
  );
}
