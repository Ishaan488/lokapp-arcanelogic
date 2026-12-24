import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, CheckCheck, Mail } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";
import { formatDateTime, isMunicipalRole } from "../lib/status";
import type { NotificationItem, NotificationList } from "../types/api";

export function NotificationBell() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const containerRef = useRef<HTMLDivElement | null>(null);

  const [open, setOpen] = useState(false);
  const [data, setData] = useState<NotificationList>({ unread_count: 0, items: [] });
  const [loading, setLoading] = useState(false);

  const fetchNotifications = useCallback(async () => {
    if (!user) return;
    try {
      const res = await apiRequest<NotificationList>("/notifications?limit=20");
      setData(res);
    } catch {
      // Quietly ignore polling errors
    }
  }, [user]);

  useEffect(() => {
    void fetchNotifications();
    const timer = window.setInterval(() => void fetchNotifications(), 30000);
    return () => window.clearInterval(timer);
  }, [fetchNotifications]);

  useEffect(() => {
    const handleOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  if (!user) return null;

  const handleToggle = () => {
    const next = !open;
    setOpen(next);
    if (next) void fetchNotifications();
  };

  const handleMarkAllRead = async () => {
    setLoading(true);
    try {
      await apiRequest("/notifications/read-all", { method: "POST" });
      await fetchNotifications();
    } finally {
      setLoading(false);
    }
  };

  const handleClickItem = async (item: NotificationItem) => {
    if (!item.is_read) {
      try {
        await apiRequest(`/notifications/${item.id}/read`, { method: "POST" });
        setData((prev) => ({
          unread_count: Math.max(0, prev.unread_count - 1),
          items: prev.items.map((n) => (n.id === item.id ? { ...n, is_read: true } : n)),
        }));
      } catch {
        // Proceed with navigation even if marking read failed
      }
    }
    setOpen(false);
    if (item.complaint_id) {
      if (user.role === "CITIZEN") {
        navigate(`/my/complaints/${item.complaint_id}`);
      } else if (isMunicipalRole(user.role)) {
        navigate(`/portal/complaints/${item.complaint_id}`);
      } else {
        navigate(`/complaints/${item.complaint_id}`);
      }
    }
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={handleToggle}
        aria-label="Notifications"
        className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
      >
        <Bell className="h-4 w-4" />
        {data.unread_count > 0 && (
          <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">
            {data.unread_count > 9 ? "9+" : data.unread_count}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-80 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl sm:w-96">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Notifications</h3>
              <p className="text-[11px] text-slate-500">
                {data.unread_count} unread
              </p>
            </div>
            {data.unread_count > 0 && (
              <button
                type="button"
                disabled={loading}
                onClick={() => void handleMarkAllRead()}
                className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-200 disabled:opacity-50"
              >
                <CheckCheck className="h-3.5 w-3.5" />
                Mark all read
              </button>
            )}
          </div>

          <div className="max-h-96 overflow-y-auto divide-y divide-slate-100">
            {data.items.length === 0 ? (
              <div className="px-4 py-8 text-center text-xs text-slate-500">
                You&apos;re all caught up — no notifications yet.
              </div>
            ) : (
              data.items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => void handleClickItem(item)}
                  className={`w-full px-4 py-3 text-left transition hover:bg-slate-50 ${
                    item.is_read ? "bg-white" : "bg-blue-50/50"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-bold text-slate-900">{item.title}</span>
                    {!item.is_read && (
                      <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-blue-600" />
                    )}
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-slate-600">{item.message}</p>
                  <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-400">
                    <span>{formatDateTime(item.created_at)}</span>
                    {item.email_sent && (
                      <span className="inline-flex items-center gap-0.5 text-emerald-600">
                        <Mail className="h-3 w-3" />
                        Email sent
                      </span>
                    )}
                  </div>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
