import React, { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Bell, Trash2, X } from "lucide-react";
import { toast } from "sonner";
import { Popover, PopoverContent, PopoverTrigger } from "./ui/popover";
import { readInbox, markAllRead, clearInbox, removeMessage } from "../lib/inbox";
import { replayHeist } from "./scenes/heistLib";
import { useLang } from "../i18n/i18n";

const ago = (ms) => {
  const m = Math.round((Date.now() - ms) / 60000);
  if (m < 1) return "now";
  if (m < 60) return `${m}m`;
  const h = Math.round(m / 60);
  return h < 24 ? `${h}h` : `${Math.round(h / 24)}d`;
};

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

function runAction(a, navigate, onHome) {
  const later = (fn) => {
    if (onHome) { setTimeout(fn, 250); return; }
    window.__ffSkipGuidedOnce = true;
    window.__ffRealmChosenThisLoad = true; // straight to the scenery, no realm picker
    navigate("/");
    setTimeout(() => { fn(); window.__ffSkipGuidedOnce = false; }, 1400);
  };
  if (a.kind === "nav") navigate(a.value);
  else if (a.kind === "replay") later(() => { if (!replayHeist(a.value)) toast("Fate is busy — try the replay again in a moment."); });
  else if (a.kind === "event") later(() => window.dispatchEvent(new Event(a.value)));
  else if (a.kind === "scroll") later(() => {
    const el = document.querySelector(a.value);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    el.classList.add("ff-nudge-glow");
    setTimeout(() => el.classList.remove("ff-nudge-glow"), 3400);
  });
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

export default function InboxBell() {
  const { t } = useLang();
  const list = useInbox();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const unread = list.filter((m) => !m.read).length;
  if (pathname.startsWith("/admin") || pathname.startsWith("/dev")) return null;
  const onOpenChange = (v) => { setOpen(v); if (!v && unread) markAllRead(); };
  const onAction = (a) => { setOpen(false); markAllRead(); runAction(a, navigate, pathname === "/"); };
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>
        <button aria-label={t("Messages")} data-testid="inbox-bell" className={`fixed right-3 top-[60px] z-[45] grid h-10 w-10 place-items-center rounded-full border shadow-lg transition-transform duration-200 hover:scale-110 active:scale-95 md:right-6 md:top-[52px] ${unread ? "ff-inbox-flash border-[#FFD36B] bg-[#E01E26] text-white" : "border-black/10 bg-white/85 text-[#5A5F66] backdrop-blur-md"}`}>
          {unread ? <span className="font-serif text-2xl font-black leading-none" data-testid="inbox-alert">!</span> : <Bell className="h-4 w-4" />}
          {unread > 0 && <span className="absolute -right-1 -top-1 grid h-5 min-w-5 place-items-center rounded-full bg-[#111] px-1 text-[10px] font-bold text-white" data-testid="inbox-count">{unread}</span>}
        </button>
      </PopoverTrigger>
      <PopoverContent align="end" sideOffset={8} className="z-[60] w-[min(92vw,360px)] border-white/10 bg-[#0E0E10]/95 p-3 text-white backdrop-blur-xl" data-testid="inbox-panel">
        <div className="mb-2 flex items-center justify-between">
          <p className="font-serif text-lg font-bold">{t("Messages")}</p>
          {list.length > 0 && <button onClick={clearInbox} data-testid="inbox-clear" className="inline-flex items-center gap-1 text-xs text-white/50 transition-colors hover:text-white"><Trash2 className="h-3.5 w-3.5" /> {t("Clear all")}</button>}
        </div>
        {list.length === 0
          ? <p className="py-6 text-center text-sm text-white/50" data-testid="inbox-empty">{t("Nothing yet — fate is quiet.")}</p>
          : <ul className="max-h-[60vh] space-y-2 overflow-y-auto pr-1">{list.map((m) => <InboxItem key={m.id} m={m} onAction={onAction} />)}</ul>}
      </PopoverContent>
    </Popover>
  );
}
