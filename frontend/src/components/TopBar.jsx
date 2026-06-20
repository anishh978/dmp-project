import React, { useEffect, useRef, useState, useCallback } from "react";
import { Bell, Check, Briefcase, Megaphone, ShieldAlert, UserCog } from "lucide-react";
import { api } from "@/lib/api";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { ScrollArea } from "@/components/ui/scroll-area";
import { toast } from "sonner";

const ICONS = {
  job_assigned: Briefcase,
  job_milestone: Briefcase,
  notice: Megaphone,
  role_change: UserCog,
};

const ACCENT = {
  job_assigned: "text-blue-400 bg-blue-500/10",
  job_milestone: "text-emerald-400 bg-emerald-500/10",
  notice: "text-amber-400 bg-amber-500/10",
  role_change: "text-rose-400 bg-rose-500/10",
};

function timeAgo(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  const diff = Math.floor((Date.now() - d.getTime()) / 1000);
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

export default function TopBar() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const timerRef = useRef(null);

  const fetchNotifs = useCallback(async () => {
    try {
      const { data } = await api.get("/notifications", { params: { page: 1, page_size: 30 } });
      setItems(data.items || []);
      setUnread(data.unread || 0);
    } catch (e) {
      console.error("notifications fetch failed", e);
    }
  }, []);

  useEffect(() => {
    fetchNotifs();
    timerRef.current = setInterval(fetchNotifs, 30000);
    return () => clearInterval(timerRef.current);
  }, [fetchNotifs]);

  const markAll = async () => {
    try {
      await api.post("/notifications/mark-read", { all: true });
      setItems((prev) => prev.map((n) => ({ ...n, read: true })));
      setUnread(0);
      toast.success("All notifications marked as read");
    } catch (e) {
      console.error("mark all failed", e);
      toast.error("Failed");
    }
  };

  const markOne = async (id) => {
    try {
      await api.post("/notifications/mark-read", { notif_ids: [id] });
      setItems((prev) => prev.map((n) => n.notif_id === id ? { ...n, read: true } : n));
      setUnread((u) => Math.max(0, u - 1));
    } catch (e) {
      console.error("mark notification failed", e);
    }
  };

  return (
    <div className="sticky top-0 z-20 flex items-center justify-end gap-3 px-6 lg:px-10 py-4 bg-[#080B14]/70 backdrop-blur-md border-b border-white/5">
      <Popover open={open} onOpenChange={(v) => { setOpen(v); if (v) fetchNotifs(); }}>
        <PopoverTrigger asChild>
          <button
            data-testid="notifications-bell"
            className="relative w-10 h-10 rounded-md border border-white/10 bg-slate-900/50 hover:border-blue-500/40 hover:bg-slate-900/80 transition flex items-center justify-center"
          >
            <Bell className="w-4 h-4 text-slate-300" />
            {unread > 0 && (
              <span
                data-testid="notifications-unread-badge"
                className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center border border-[#080B14]"
              >{unread > 99 ? "99+" : unread}</span>
            )}
          </button>
        </PopoverTrigger>
        <PopoverContent
          align="end"
          className="w-[380px] p-0 bg-slate-900/95 backdrop-blur-xl border border-white/10 text-white"
          data-testid="notifications-panel"
        >
          <div className="flex items-center justify-between px-4 py-3 border-b border-white/10">
            <div>
              <div className="font-heading font-bold text-white text-sm">Notifications</div>
              <div className="text-[11px] text-slate-500">{unread} unread of {items.length}</div>
            </div>
            {unread > 0 && (
              <button onClick={markAll} data-testid="notifications-mark-all" className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1">
                <Check className="w-3 h-3" /> Mark all read
              </button>
            )}
          </div>
          <ScrollArea className="max-h-[420px]">
            {items.length === 0 && (
              <div className="px-4 py-10 text-center text-sm text-slate-500">
                <ShieldAlert className="w-5 h-5 text-slate-600 mx-auto mb-2" />
                You're all caught up.
              </div>
            )}
            {items.map((n) => {
              const Icon = ICONS[n.type] || Bell;
              return (
                <button
                  key={n.notif_id}
                  onClick={() => !n.read && markOne(n.notif_id)}
                  data-testid={`notif-${n.notif_id}`}
                  className={`w-full text-left flex gap-3 px-4 py-3 border-b border-white/5 hover:bg-white/[0.03] transition ${n.read ? "opacity-70" : ""}`}
                >
                  <div className={`w-8 h-8 rounded-md flex items-center justify-center shrink-0 ${ACCENT[n.type] || "text-slate-400 bg-slate-700/30"}`}>
                    <Icon className="w-4 h-4" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <div className="font-semibold text-sm text-white truncate">{n.title}</div>
                      {!n.read && <span className="w-1.5 h-1.5 rounded-full bg-blue-400 shrink-0" />}
                    </div>
                    {n.body && <div className="text-xs text-slate-400 mt-0.5 line-clamp-2">{n.body}</div>}
                    <div className="text-[10px] text-slate-600 mt-1 font-mono-ui">{timeAgo(n.created_at)}</div>
                  </div>
                </button>
              );
            })}
          </ScrollArea>
        </PopoverContent>
      </Popover>
    </div>
  );
}
