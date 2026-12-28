import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Notification } from "../api";
import { EmptyState, ErrorPanel, PageSkeleton } from "../components/ui";

export function Notifications() {
  const [items, setItems] = useState<Notification[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => { api.notifications().then(result => setItems(result.items)).catch(setError); }, []);
  async function mark(id: string) {
    try { await api.readNotification(id); setItems(current => current?.map(item => item.id === id ? { ...item, read_at: new Date().toISOString() } : item) ?? null); }
    catch (err) { setError(err); }
  }
  return <div className="stack"><div><div className="eyebrow">IN-APP UPDATES</div><h1>Notifications</h1>
    <p className="muted">These alerts come from completed local monitoring jobs. They are stored in your workspace.</p></div>
    {error !== null && <ErrorPanel error={error} title="Could not load notifications" />}
    {!items ? <PageSkeleton label="Loading notifications" /> : items.length === 0 ? <EmptyState title="No notifications yet">Monitoring changes will appear here after an audit finishes.</EmptyState> :
      <div className="notification-list">{items.map(item => <article key={item.id} className={`panel notification-item ${item.read_at ? "" : "notification-unread"}`}>
        <div className="row"><span className="eyebrow">{item.kind.replaceAll("_", " ")}</span><span className="spacer" /><span className="small muted">{item.created_at.replace("T", " ").slice(0, 16)} UTC</span></div>
        <p>{item.message}</p><div className="row">{item.audit_id && <Link to={`/audits/${item.audit_id}`}>Open audit ↗</Link>}
          {!item.read_at && <button className="btn btn-sm" onClick={() => void mark(item.id)}>Mark read</button>}</div></article>)}</div>}
  </div>;
}
