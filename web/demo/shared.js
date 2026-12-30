import { Inbox } from "lucide-react";
export const money = (n) => "₹" + n.toLocaleString("en-IN");
export const date = (t) =>
  new Date(t).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
export const ago = (t) => {
  const m = Math.max(0, Math.floor((Date.now() - Date.parse(t)) / 60000));
  return m < 1
    ? "Just now"
    : m < 60
      ? m + "m ago"
      : m < 1440
        ? Math.floor(m / 60) + "h ago"
        : Math.floor(m / 1440) + "d ago";
};
export const closed = (c) =>
  ["approved", "denied", "reversed"].includes(c.status);
export const labels = {
  review: "Needs review",
  queued: "Processing",
  resolving: "Finalising",
  approved: "Approved",
  denied: "Denied",
  reversed: "Reversed",
  failed: "On hold",
};
export {api} from "./engine";
export function Photo({ item }) {
  return (
    <div
      role="img"
      aria-label={item.name}
      className="product"
      style={{
        backgroundPosition:
          (item.sku % 3) * 50 + "% " + Math.floor(item.sku / 3) * 50 + "%",
      }}
    />
  );
}
export function Badge({ c }) {
  return (
    <span className={"badge " + c.status}>
      <i />
      {labels[c.status]}
    </span>
  );
}
export function Empty({ title, children }) {
  return (
    <div className="empty">
      <Inbox size={28} />
      <h3>{title}</h3>
      {children}
    </div>
  );
}
