import React, { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Bell, Trash2, X } from "lucide-react";
import { toast } from "sonner";
import { Popover, PopoverContent, PopoverTrigger } from "./ui/popover";
import { announceUpdates } from "../lib/whatsNew";
import { readInbox, markAllRead, clearInbox, removeMessage, runInboxAction, INBOX_TABS } from "../lib/inbox";
import { useLang } from "../i18n/i18n";

const ago = (ms) => {
  const m = Math.round((Date.now() - ms) / 60000);
  if (m < 1) return "now";
  if (m < 60) return `${m}m`;
  const h = Math.round(m / 60);
  return h < 24 ? `${h}h` : `${Math.round(h / 24)}d`;
};

// Phones: tuck the quiet bell away while scrolling down so it never sits on the
// form; it returns on scroll-up and always shows while news is unread.
function useScrollTucked() {
  const [tucked, setTucked] = useState(false);
  useEffect(() => {
    let last = window.scrollY;
    const onScroll = () => {
      const y = window.scrollY;
      if (Math.abs(y - last) < 8) return;
      setTucked(y > last && y > 120);
      last = y;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  return tucked;
}

function useInbox() {
  const [list, setList] = useState(readInbox);
  useEffect(() => {
    const sync = () => setList(readInbox());
    window.addEventListener("ff:inbox", sync);
    window.addEventListener("storage", sync);
    return () => { window.removeEventListener("ff:inbox", sync); window.removeEventListener("storage", sync); };
  }, []);
  return list;
}

function InboxItem({ m, onAction }) {
  return (
    <li className="ff-inbox-item relative rounded-xl border border-white/10 bg-white/[0.04] p-3 pr-8" style={m.accent ? { borderColor: m.accent } : undefined} data-testid="inbox-item">
      <button onClick={() => removeMessage(m.id)} aria-label="Remove" data-testid="inbox-item-remove" className="absolute right-2 top-2 grid h-6 w-6 place-items-center rounded-full text-white/40 transition-colors hover:bg-white/10 hover:text-white"><X className="h-3.5 w-3.5" /></button>
      <div className="flex items-baseline gap-2">
        {!m.read && <span className="h-2 w-2 shrink-0 rounded-full bg-[#E01E26]" />}
        <p className="font-serif text-[15px] font-bold leading-tight text-white" style={m.accent ? { color: m.accent } : undefined}>{m.title}</p>
        <span className="ml-auto text-[10px] uppercase tracking-wider text-white/40">{ago(m.at)}</span>
      </div>
      {m.description && <p className="mt-1 text-xs leading-relaxed text-[#B8BCC2]">{m.description}</p>}
      {m.actions?.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-2">
          {m.actions.map((a) => (
            <button key={a.label} onClick={() => onAction(a)} data-testid={`inbox-action-${a.kind}`} className="rounded-full bg-[#E01E26] px-3 py-1 text-xs font-bold text-white transition-colors hover:bg-[#B3141A]">{a.label}</button>
          ))}
        </div>
      )}
    </li>
  );
}

const TAB_LABEL = { all: "All", heist: "Heists", reward: "Rewards", news: "News" };

function InboxTabs({ tab, setTab, list, t }) {
  return (
    <div className="mb-2 flex gap-1 rounded-full bg-white/5 p-1" role="tablist" data-testid="inbox-tabs">
      {INBOX_TABS.map((k) => {
        const n = list.filter((m) => !m.read && (k === "all" || (m.category || "news") === k)).length;
        return (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} data-testid={`inbox-tab-${k}`}
            className={`relative flex-1 rounded-full px-2 py-1.5 text-xs font-bold transition-colors ${tab === k ? "bg-[#E01E26] text-white" : "text-white/60 hover:text-white"}`}>
            {t(TAB_LABEL[k])}
            {n > 0 && <span className="ml-1 text-[10px] opacity-80">{n}</span>}
          </button>
        );
      })}
    </div>
  );
}

export default function InboxBell() {
  const { t } = useLang();
  const list = useInbox();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState("all");
  const tucked = useScrollTucked();
  useEffect(() => { const id = setTimeout(announceUpdates, 4000); return () => clearTimeout(id); }, []);
  const unread = list.filter((m) => !m.read).length;
  const shown = tab === "all" ? list : list.filter((m) => (m.category || "news") === tab);
  if (pathname.startsWith("/admin") || pathname.startsWith("/dev")) return null;
  const onOpenChange = (v) => { setOpen(v); if (!v && unread) markAllRead(); };
  const onAction = (a) => { setOpen(false); markAllRead(); runInboxAction(a, navigate, pathname === "/", () => toast(t("Fate is busy — try the replay again in a moment."))); };
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>
        <button aria-label={t("Messages")} data-testid="inbox-bell" style={{ top: "calc(var(--ff-bell-top) + env(safe-area-inset-top, 0px))" }}
          className={`ff-inbox-bell fixed right-3 z-[45] grid h-11 w-11 place-items-center rounded-full border shadow-lg transition-[transform,opacity] duration-300 hover:scale-110 active:scale-95 md:right-6 ${tucked && !unread && !open ? "pointer-events-none -translate-y-16 opacity-0 md:translate-y-0 md:opacity-100 md:pointer-events-auto" : ""} ${unread ? "ff-inbox-flash border-[#FFD36B] bg-[#E01E26] text-white" : "border-black/10 bg-white/85 text-[#5A5F66] backdrop-blur-md"}`}>
          {unread ? <span className="font-serif text-2xl font-black leading-none" data-testid="inbox-alert">!</span> : <Bell className="h-4 w-4" />}
          {unread > 0 && <span className="absolute -right-1 -top-1 grid h-5 min-w-5 place-items-center rounded-full bg-[#111] px-1 text-[10px] font-bold text-white" data-testid="inbox-count">{unread}</span>}
        </button>
      </PopoverTrigger>
      <PopoverContent align="end" sideOffset={8} className="z-[60] w-[min(92vw,360px)] border-white/10 bg-[#0E0E10]/95 p-3 text-white backdrop-blur-xl" data-testid="inbox-panel">
        <div className="mb-2 flex items-center justify-between">
          <p className="font-serif text-lg font-bold">{t("Messages")}</p>
          {shown.length > 0 && <button onClick={() => (tab === "all" ? clearInbox() : shown.forEach((m) => removeMessage(m.id)))} data-testid="inbox-clear" className="inline-flex items-center gap-1 text-xs text-white/50 transition-colors hover:text-white"><Trash2 className="h-3.5 w-3.5" /> {tab === "all" ? t("Clear all") : `${t("Clear")} ${t(TAB_LABEL[tab])}`}</button>}
        </div>
        <InboxTabs tab={tab} setTab={setTab} list={list} t={t} />
        {shown.length === 0
          ? <p className="py-6 text-center text-sm text-white/50" data-testid="inbox-empty">{t("Nothing yet — fate is quiet.")}</p>
          : <ul className="max-h-[55vh] space-y-2 overflow-y-auto pr-1">{shown.map((m) => <InboxItem key={m.id} m={m} onAction={onAction} />)}</ul>}
      </PopoverContent>
    </Popover>
  );
}
