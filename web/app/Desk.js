"use client";
import { useEffect, useState, useRef } from "react";
import {
  ShieldCheck,
  Inbox,
  ScrollText,
  BookOpen,
  ShoppingBag,
  Package,
  Undo2,
  Landmark,
  Menu,
  ChevronRight,
  RefreshCw,
  Activity,
  LogOut,
} from "lucide-react";
import { api, closed } from "./shared";
import Review from "./Review";
import { ActionForm, Customer, Ledger, Policy } from "./Customer";
const titles = {
  queue: "Review queue",
  history: "Return history",
  policy: "Return policy",
  shop: "Shop",
  orders: "My orders",
  returns: "My returns",
  ledger: "Refund ledger",
};
const icons = {
  queue: Inbox,
  history: ScrollText,
  policy: BookOpen,
  shop: ShoppingBag,
  orders: Package,
  returns: Undo2,
  ledger: Landmark,
};
const desc = {
  queue: "Inspect flagged requests and decide which refunds to issue.",
  history: "Inspect completed decisions and their audit trails.",
  orders: "Choose a delivered item to start a return.",
  returns: "Track your requests and see the final decisions.",
  shop: "Try a sample purchase. Orders are delivered instantly.",
  ledger: "Each credit and reversal is recorded separately.",
  policy: "Rules used to process returns in this demo.",
};
export default function Desk({ login, logout, wsUrl }) {
  const [data, setData] = useState(),
    [page, setPage] = useState(""),
    [modal, setModal] = useState(),
    [toast, message] = useState(""),
    [busy, setBusy] = useState(false),
    [menu, setMenu] = useState(false),
    [live, setLive] = useState(false),
    [blocked, block] = useState(false),
    [target, focus] = useState("");
  const serial = useRef(0),
    role = data?.user.role,
    shop = role === "customer";
  const nav = shop
    ? ["shop", "orders", "returns", "policy"]
    : ["queue", "history", ...(role === "admin" ? ["ledger"] : []), "policy"];
  const current = nav.includes(page) ? page : shop ? "orders" : "queue";
  const go = (key, id = "") => {
    setPage(key);
    setMenu(false);
    focus(id);
    window.scrollTo(0, 0);
  };
  const refresh = async () => {
    const n = ++serial.current;
    try {
      const next = await api("desk");
      if (serial.current === n) {
        setData(next);
        block(false);
      }
    } catch (e) {
      if (e.status === 401) {
        block(true);
        setData(null);
      } else message(e.message);
    }
  };
  useEffect(() => {
    refresh();
    const h = setInterval(refresh, 6500);
    return () => clearInterval(h);
  }, []);
  useEffect(() => {
    if (!role) return;
    let socket,
      timer,
      done = false;
    async function connect() {
      try {
        const { ticket } = await api("ticket", {});
        if (done) return;
        socket = new WebSocket(wsUrl);
        socket.onopen = () => socket.send(ticket);
        socket.onmessage = (e) => {
          setLive(true);
          if (JSON.parse(e.data).refresh) refresh();
        };
        socket.onclose = () => {
          if (!done) {
            setLive(false);
            timer = setTimeout(connect, 6000);
          }
        };
      } catch {
        if (!done) timer = setTimeout(connect, 9000);
      }
    }
    connect();
    return () => {
      done = true;
      clearTimeout(timer);
      socket?.close();
    };
  }, [role, wsUrl]);
  useEffect(() => {
    const h = setTimeout(() => message(""), 3800);
    return () => clearTimeout(h);
  }, [toast]);
  const run = async (fn) => {
    if (busy) return;
    setBusy(true);
    try {
      const m = await fn();
      await refresh();
      if (m) message(m);
    } catch (e) {
      message(e.message);
      if (e.status === 409) {
        setModal(null);
        await refresh();
      }
    } finally {
      setBusy(false);
    }
  };
  const act = (c, action) => {
    message("");
    setModal({ c, action });
  };
  if (!data)
    return (
      <div className="splash">
        <ShieldCheck size={46} />
        <h1>ReturnGuard</h1>
        {blocked ? (
          <form action={login}>
            <button className="primary">Sign in with Keycloak</button>
          </form>
        ) : (
          <p>{toast || "Opening your workspace…"}</p>
        )}
      </div>
    );
  return (
    <div className="app">
      {menu && (
        <button
          className="veil"
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        />
      )}
      <aside className={menu ? "open" : ""}>
        <div className="logo row">
          <ShieldCheck />
          ReturnGuard
        </div>
        <div className="asideLabel">{shop ? "Customer" : "Operations"}</div>
        <nav>
          {nav.map((k) => {
            const Icon = icons[k];
            return (
              <button
                className={current === k ? "active" : ""}
                key={k}
                onClick={() => go(k)}
              >
                <Icon />
                {titles[k]}
                {k === "queue" && (
                  <span>{data.cases.filter((c) => !closed(c)).length}</span>
                )}
              </button>
            );
          })}
        </nav>
        <div className="space" />
        <div className="local">
          <div className="row">
            <Activity /> {data.language ? "Model gateway" : "Local engine"}
          </div>
          <p>LangGraph · {data.backend}</p>
        </div>
        <div className="profile row">
          <span>
            {data.user.name
              .split(" ")
              .map((x) => x[0])
              .slice(0, 2)}
          </span>
          <div>
            <b>{data.user.name}</b>
            <small>{role}</small>
          </div>
          {!data.demo && (
            <form action={logout}>
              <button className="icon" title="Sign out">
                <LogOut />
              </button>
            </form>
          )}
        </div>
      </aside>
      <div className="main">
        <header className="row between">
          <div className="row">
            <button
              className="icon mobile"
              aria-label="Navigation"
              onClick={() => setMenu(true)}
            >
              <Menu />
            </button>
            <span className="crumb">
              {shop ? "Storefront" : "Operations"}
              <ChevronRight />
            </span>
            <b>{titles[current]}</b>
          </div>
          <div className="row tools">
            <span className={"live " + (live ? "connected" : "")}>
              <i />
              {live ? "Live updates" : "Polling"}
            </span>
            {data.demo && (
              <select
                value={role}
                aria-label="Demo role"
                disabled={busy}
                onChange={(e) => {
                  const value = e.target.value;
                  run(async () => {
                    await api("switch", { role: value });
                    go("");
                    return "Workspace switched";
                  });
                }}
              >
                {["reviewer", "customer", "admin"].map((r) => (
                  <option key={r} value={r}>
                    Demo · {r[0].toUpperCase() + r.slice(1)}
                  </option>
                ))}
              </select>
            )}
          </div>
        </header>
        <div className="content">
          <div className="heading row between">
            <div>
              <h1>{titles[current]}</h1>
              <p>{desc[current]}</p>
            </div>
            <button
              className="refresh"
              aria-label="Refresh"
              onClick={() =>
                run(async () => {
                  focus("");
                  return "Updated";
                })
              }
            >
              <RefreshCw className={busy ? "spin" : ""} />
              <span>Refresh</span>
            </button>
          </div>
          {current === "policy" ? (
            <Policy data={data} />
          ) : shop ? (
            <Customer page={current} data={data} act={act} go={go} run={run} />
          ) : current === "ledger" ? (
            <Ledger
              key={data.cases.map((x) => x.revision).join()}
              jump={(id) => go("history", id)}
            />
          ) : (
            <Review
              data={data}
              act={act}
              key={current + target}
              page={current}
              initial={target}
            />
          )}
          <footer>Demo environment · No money moves</footer>
        </div>
      </div>
      {modal && (
        <ActionForm
          {...{ modal, data, go, run, busy, toast }}
          close={() => setModal(null)}
        />
      )}
      {toast && !modal && (
        <div role="status" className="toast">
          {toast}
        </div>
      )}
    </div>
  );
}
