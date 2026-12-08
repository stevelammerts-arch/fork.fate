import { Link } from "react-router-dom";
import { ArrowLeft, Sparkles, ArrowRight } from "lucide-react";
import { useLang } from "../i18n/i18n";
import { UPDATES } from "../lib/whatsNew";

const fmtDate = (d) => new Date(`${d}T12:00:00`).toLocaleDateString(undefined, { month: "long", day: "numeric", year: "numeric" });

const groupByDate = (list) => list.reduce((acc, u) => {
  const g = acc.find((x) => x.date === u.date);
  if (g) g.items.push(u); else acc.push({ date: u.date, items: [u] });
  return acc;
}, []);

const Note = ({ u, t, delay }) => (
  <div className="ff-update-in rounded-xl border border-white/10 bg-white/[0.03] px-4 py-3.5" style={{ animationDelay: `${delay}ms` }} data-testid={`update-item-${u.id}`}>
    <p className="font-sans text-sm font-bold text-white">{t(u.title)}</p>
    <p className="mt-1 font-sans text-xs leading-relaxed text-white/65">{t(u.description)}</p>
    {u.action?.kind === "nav" && (
      <Link to={u.action.value} data-testid={`update-action-${u.id}`} className="mt-2 inline-flex items-center gap-1 font-sans text-xs font-bold text-[#E6B23A] underline-offset-2 hover:underline">
        {t(u.action.label)} <ArrowRight className="h-3 w-3" />
      </Link>
    )}
  </div>
);

export default function Updates() {
  const { t } = useLang();
  const groups = groupByDate([...UPDATES].sort((a, b) => b.date.localeCompare(a.date)));
  let i = 0;
  return (
    <div className="min-h-screen bg-[#0E0E0E] pb-24 text-white" data-testid="updates-page">
      <div className="mx-auto max-w-3xl px-6 pt-8" style={{ paddingTop: "calc(2rem + env(safe-area-inset-top))" }}>
        <Link to="/" data-testid="updates-back" className="inline-flex items-center gap-1.5 font-sans text-sm font-bold text-white/60 transition-colors hover:text-white">
          <ArrowLeft className="h-4 w-4" /> {t("Back")}
        </Link>
        <p className="mt-8 font-sans text-xs font-bold uppercase tracking-[0.3em] text-[#E6B23A]/80">{t("Release notes")}</p>
        <h1 className="mt-2 font-serif text-4xl font-semibold leading-tight sm:text-5xl">{t("What's new")}</h1>
        <p className="mt-4 max-w-xl font-sans text-sm leading-relaxed text-white/65">
          {t("Every new realm trick, crawl and feature as it lands — newest first.")}
        </p>
        <ol className="mt-12 space-y-10 border-l border-[#E6B23A]/25 pl-6">
          {groups.map((g) => (
            <li key={g.date} className="relative" data-testid={`update-group-${g.date}`}>
              <span className="absolute -left-[31px] top-0.5 grid h-3.5 w-3.5 place-items-center rounded-full bg-[#E6B23A] ring-4 ring-[#0E0E0E]" />
              <h2 className="flex items-center gap-2 font-serif text-lg font-semibold text-[#F5D67B]" data-testid={`update-date-${g.date}`}>
                <Sparkles className="h-4 w-4" /> {fmtDate(g.date)}
              </h2>
              <div className="mt-3 space-y-2.5">
                {g.items.map((u) => <Note key={u.id} u={u} t={t} delay={(i++) * 60} />)}
              </div>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
