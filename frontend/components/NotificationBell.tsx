"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { Icon } from "@/components/Icon";
import type { NotificationItem } from "@/lib/types";

interface NotificationFeed {
  unread: number;
  items: NotificationItem[];
}

const POLL_MS = 30_000;

// Compact relative time ("3m", "2h", "5d") for the editorial mono labels.
function ago(iso: string): string {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "";
  const s = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (s < 60) return "now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m}m`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h}h`;
  return `${Math.round(h / 24)}d`;
}

export function NotificationBell() {
  const router = useRouter();
  const [feed, setFeed] = useState<NotificationFeed>({ unread: 0, items: [] });
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);

  const load = useCallback(() => {
    api
      .get<NotificationFeed>("/notifications")
      .then(setFeed)
      .catch(() => {}); // silent — the bell is ambient, never blocks the UI
  }, []);

  // initial fetch + lightweight polling so generation-complete alerts surface
  useEffect(() => {
    load();
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [load]);

  // close on outside click / Escape
  useEffect(() => {
    if (!open) return;
    function onDown(e: MouseEvent) {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) setOpen(false);
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  async function activate(n: NotificationItem) {
    // optimistic: mark read locally, then persist
    if (!n.read) {
      setFeed((f) => ({
        unread: Math.max(0, f.unread - 1),
        items: f.items.map((x) => (x.id === n.id ? { ...x, read: true } : x)),
      }));
      api.post(`/notifications/${n.id}/read`).catch(() => {});
    }
    setOpen(false);
    if (n.link_route) router.push(n.link_route);
  }

  async function markAllRead() {
    if (feed.unread === 0) return;
    setFeed((f) => ({ unread: 0, items: f.items.map((x) => ({ ...x, read: true })) }));
    await api.post("/notifications/read-all").catch(() => {});
  }

  return (
    <div className="notif" ref={wrapRef}>
      <button
        className={`sb-link notif-trigger ${open ? "active" : ""}`}
        onClick={() => setOpen((o) => !o)}
        aria-label={feed.unread > 0 ? `Notifications (${feed.unread} unread)` : "Notifications"}
        aria-expanded={open}
      >
        <span className="notif-icon">
          <Icon name="bell" size={18} />
          {feed.unread > 0 && (
            <span className="notif-dot" aria-hidden>
              {feed.unread > 9 ? "9+" : feed.unread}
            </span>
          )}
        </span>
        Notifications
      </button>

      {open && (
        <>
          <div className="notif-scrim" aria-hidden onClick={() => setOpen(false)} />
          <aside className="notif-panel" role="dialog" aria-label="Notifications">
            <div className="notif-head">
              <span className="kicker">Notifications</span>
              <div className="notif-head-actions">
                {feed.unread > 0 && (
                  <button className="notif-clear" onClick={markAllRead}>
                    Mark all read
                  </button>
                )}
                <button
                  className="notif-close"
                  onClick={() => setOpen(false)}
                  aria-label="Close notifications"
                >
                  <Icon name="x" size={18} />
                </button>
              </div>
            </div>
            {feed.items.length === 0 ? (
              <p className="notif-empty">You&rsquo;re all caught up.</p>
            ) : (
              <ul className="notif-list">
                {feed.items.map((n) => (
                  <li key={n.id}>
                    <button
                      className={`notif-item ${n.read ? "" : "unread"}`}
                      onClick={() => activate(n)}
                    >
                      {!n.read && <span className="notif-pip" aria-hidden />}
                      <span className="notif-msg">{n.message}</span>
                      <span className="notif-time mono">{ago(n.created_at)}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </aside>
        </>
      )}
    </div>
  );
}
