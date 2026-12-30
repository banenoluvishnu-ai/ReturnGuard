import { useEffect, useRef, useState } from "react";
import { X, Undo2, ShoppingBag, ChevronRight, BadgeCheck } from "lucide-react";
import { api, Photo, Badge, Empty, money, date } from "./shared";
export function Customer({ page, data, act, go, run }) {
  const items =
    page === "shop"
      ? data.products
      : data[page === "orders" ? "orders" : "cases"];
  if (!items.length)
    return (
      <div className="panel">
        <Empty
          title={page === "orders" ? "No available orders" : "No returns yet"}
        >
          <button onClick={() => go(page === "orders" ? "shop" : "orders")}>
            {page === "orders" ? "Browse shop" : "View my orders"}
          </button>
        </Empty>
      </div>
    );
  return (
    <div className="gallery">
      {items.map((item) => (
        <article key={item.id || item.sku} className="panel">
          <Photo item={item} />
          <div className="info">
            {item.status && <Badge c={item} />}
            <h3>{item.name}</h3>
            <small>
              {item.id ? item.id + " · " : ""}
              {item.variant}
            </small>
            <h2>{money(item.amount)}</h2>
            {page === "shop" ? (
              <>
                <p>{item.window}-day return window</p>
                <button
                  className="primary"
                  onClick={() =>
                    run(async () => {
                      await api("orders", { sku: item.sku });
                      go("orders");
                      return "Demo order delivered";
                    })
                  }
                >
                  <ShoppingBag /> Buy now · demo
                </button>
              </>
            ) : page === "orders" ? (
              <>
                <p>Delivered {date(item.delivered)}</p>
                <button onClick={() => act(item, "return")}>
                  <Undo2 /> Request return
                </button>
              </>
            ) : (
              <>
                <p>
                  {item.reason} · {date(item.created)}
                </p>
                <p>
                  {item.outcome ||
                    {
                      failed: "Your request is on hold. An admin can retry it.",
                      review: "A reviewer will check your request.",
                    }[item.status] ||
                    "Checking your request…"}
                </p>
              </>
            )}
          </div>
        </article>
      ))}
    </div>
  );
}
export function Ledger({ jump }) {
  const [rows, set] = useState([]);
  useEffect(() => {
    api("ledger")
      .then(set)
      .catch(() => set(null));
  }, []);
  if (!rows) return <p>Ledger unavailable.</p>;
  return (
    <div className="panel ledger">
      <h2>
        Net demo credits · {money(rows.reduce((s, e) => s + e.rupees, 0))}
      </h2>
      {rows.map((e) => (
        <button key={e.id} onClick={() => jump(e.case)} className="row between">
          <b>{e.case}</b>
          <small>
            {e.kind} · {date(e.created)}
          </small>
          <strong>
            {money(e.rupees)} <ChevronRight />
          </strong>
        </button>
      ))}
    </div>
  );
}
export function Policy({ data }) {
  return (
    <div className="panel policy">
      <div className="row between">
        <h2>{data.policy}</h2>
        <BadgeCheck />
      </div>
      {Object.entries(data.clauses).map(([k, v]) => (
        <div key={k} className="row">
          <b>{k}</b>
          <p>{v}</p>
        </div>
      ))}
      <p>
        Three previous requests in 30 days, reused photos, unclear details or a
        review score of 55 or above also require a person. An unverified photo
        always goes to review. The score uses synthetic examples and is not a
        fraud probability.
      </p>
    </div>
  );
}
const actions = {
  return: "Request return",
  approved: "Approve refund",
  denied: "Deny return",
  reverse: "Reverse credit",
  retry: "Retry checks",
};
export function ActionForm({ data, modal, close, run, go, busy, toast }) {
  const { c, action } = modal,
    claiming = action === "return";
  const [reason, set] = useState(data.reasons[0]);
  const dlg = useRef();
  useEffect(() => {
    const d = dlg.current;
    d.showModal();
    return () => d.close();
  }, []);
  function submit(e) {
    e.preventDefault();
    const form = new FormData(e.target);
    run(async () => {
      const note = form.get("note").trim();
      if (claiming) {
        const f = form.get("photo");
        if (f.size > 3145728) throw new Error("Choose a photo under 3 MB");
        const photo = f.size
          ? await new Promise((ok, no) => {
              const r = new FileReader();
              r.onload = () => ok(r.result.split(",")[1]);
              r.onerror = no;
              r.readAsDataURL(f);
            })
          : "";
        await api("returns", {
          order: c.id,
          reason,
          note,
          unused: form.has("unused"),
          photo,
        });
        go("returns");
      } else
        await api("returns/" + c.id + "/decision", {
          revision: c.revision,
          action,
          note,
        });
      close();
      return claiming
        ? "Return submitted"
        : action === "reverse"
          ? "Demo credit reversed"
          : "Decision saved";
    });
  }
  return (
    <dialog ref={dlg} onCancel={close} aria-label={actions[action]}>
      <div className="row between">
        <h2>{actions[action]}</h2>
        <button aria-label="Close" onClick={close} className="icon">
          <X />
        </button>
      </div>
      <form onSubmit={submit}>
        <div className="row item">
          <Photo item={c} />
          <div className="grow">
            <b>{c.name}</b>
            <small>{c.id}</small>
          </div>
          <b>{money(c.amount)}</b>
        </div>
        {claiming && (
          <>
            <label>
              Reason
              <select value={reason} onChange={(e) => set(e.target.value)}>
                {data.reasons.map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
            </label>
            <label className="row">
              <input type="checkbox" name="unused" /> Unused and in original
              packaging
            </label>
            <label>
              Photo · up to 3 MB
              <input
                type="file"
                name="photo"
                accept="image/jpeg,image/png,image/webp"
              />
            </label>
            {data.reasons.slice(2, 5).includes(reason) && (
              <small>
                Without a photo, a reviewer will need to check the request.
              </small>
            )}
          </>
        )}
        <label>
          {claiming
            ? "Additional details (optional)"
            : action === "reverse" || action === "retry"
              ? "Internal reason"
              : "Reason shown to the customer"}
          <textarea
            name="note"
            required={!claiming}
            minLength={claiming ? 0 : 5}
            maxLength={claiming ? 800 : 500}
            rows="3"
            placeholder={
              claiming
                ? "Tell us what happened"
                : "Explain your decision in at least 5 characters"
            }
          />
        </label>
        {toast && (
          <p role="alert" className="danger">
            {toast}
          </p>
        )}
        <div className="row end">
          <button type="button" onClick={close}>
            Cancel
          </button>
          <button
            disabled={busy}
            className={
              ["denied", "reverse"].includes(action) ? "dangerBtn" : "primary"
            }
          >
            {claiming ? "Submit return" : actions[action]}
          </button>
        </div>
      </form>
    </dialog>
  );
}
