import { useState } from "react";

// December-only Winter extra (Nov 15 – Jan 6): a snowy market stall with
// twinkling string lights and a tappable hot-cocoa companion.
const LIGHTS = [[4, 30], [10, 22], [16, 15], [22, 8], [28, 3], [40, 5], [52, 11], [64, 17], [76, 23], [88, 29], [96, 34]];
const LINES = ["Extra marshmallows for luck!", "Warm hands, bold fates.", "Sip slow — fate's still steeping.", "Cocoa first, then destiny."];

export default function HolidayMarketLayer() {
  const [puff, setPuff] = useState(0);
  const [line, setLine] = useState("");
  const sip = () => {
    setPuff((p) => p + 1);
    setLine(LINES[Math.floor(Math.random() * LINES.length)]);
    try {
      if (localStorage.getItem("ff_muted") !== "1") { const a = new Audio("/pixie-chime.mp3"); a.volume = 0.25; a.play().catch(() => {}); }
    } catch { /* audio unavailable */ }
    setTimeout(() => setLine(""), 2600);
  };
  return (
    <div className="pointer-events-none fixed inset-0 z-[1] overflow-hidden" aria-hidden="true" data-testid="holiday-market-layer">
      <div className="absolute bottom-[2%] left-[2%] w-[40vw] sm:bottom-[3%] sm:left-[1%] sm:w-[16vw]" style={{ aspectRatio: "900 / 644" }} data-testid="holiday-market-stall">
        <img src="/winter-market-stall.webp" alt="" className="absolute inset-0 h-full w-full object-contain opacity-[0.42]" />
        {LIGHTS.map(([x, y], i) => (
          <span key={i} className="ff-market-light absolute h-[3%] w-[2%] rounded-full" style={{ left: `${x}%`, top: `${y}%`, animationDelay: `${(i * 0.37) % 2}s`, background: ["#FFD36B", "#FF6B5E", "#7EE0A1", "#FFD36B"][i % 4] }} />
        ))}
      </div>
      <button
        type="button"
        onClick={sip}
        data-egg="1"
        data-testid="holiday-cocoa-companion"
        aria-label="Hot cocoa companion"
        className="pointer-events-auto absolute bottom-[3%] left-[34%] w-[11vw] cursor-pointer sm:bottom-[4%] sm:left-[12.5%] sm:w-[3.6vw]"
        style={{ animation: "ffCocoaBob 3.2s ease-in-out infinite" }}
      >
        <img src="/winter-cocoa-mug.webp" alt="" className="w-full opacity-[0.75]" />
        {puff > 0 && <span key={puff} className="ff-cocoa-puff absolute left-[30%] top-[-20%] h-[40%] w-[40%] rounded-full bg-white/70 blur-md" />}
        {line && (
          <span className="absolute bottom-[105%] left-1/2 w-max max-w-[50vw] -translate-x-1/2 rounded-full bg-white/90 px-3 py-1 font-sans text-[11px] font-bold text-[#7A2E1E] shadow" data-testid="holiday-cocoa-line">{line}</span>
        )}
      </button>
    </div>
  );
}
