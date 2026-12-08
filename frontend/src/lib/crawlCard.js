// Shareable crawl postcard (1080x1350 PNG): every stop with a check-in stamp.
// Holiday crawls get a festive skin (snow, string lights, red + green).
const W = 1080, H = 1350;

function stamp(ctx, x, y, color) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-0.2);
  ctx.strokeStyle = color;
  ctx.lineWidth = 5;
  ctx.beginPath(); ctx.arc(0, 0, 50, 0, Math.PI * 2); ctx.stroke();
  ctx.fillStyle = color;
  ctx.font = "bold 18px Georgia, serif";
  ctx.textAlign = "center";
  ctx.fillText("CHECKED", 0, -2);
  ctx.fillText("IN", 0, 20);
  ctx.restore();
}

// Trim to fit maxW pixels with an ellipsis.
function fit(ctx, text, maxW) {
  if (ctx.measureText(text).width <= maxW) return text;
  let t = text;
  while (t.length > 1 && ctx.measureText(`${t}…`).width > maxW) t = t.slice(0, -1);
  return `${t.trimEnd()}…`;
}

function lights(ctx) {
  const cols = ["#E8232B", "#2E9E5B", "#F2C14E", "#4FA3E0"];
  ctx.strokeStyle = "#3b2a1a"; ctx.lineWidth = 3;
  ctx.beginPath();
  for (let x = 0; x <= W; x += 10) ctx.lineTo(x, 70 + Math.sin(x / 90) * 22);
  ctx.stroke();
  for (let x = 30, k = 0; x < W; x += 60, k++) {
    ctx.fillStyle = cols[k % 4];
    ctx.beginPath(); ctx.ellipse(x, 84 + Math.sin(x / 90) * 22, 9, 14, 0, 0, Math.PI * 2); ctx.fill();
  }
}

export async function crawlCardBlob({ label, stops, visited, festive }) {
  const c = document.createElement("canvas");
  c.width = W; c.height = H;
  const ctx = c.getContext("2d");
  ctx.fillStyle = festive ? "#14241B" : "#0E0E0E";
  ctx.fillRect(0, 0, W, H);
  if (festive) {
    ctx.fillStyle = "rgba(255,255,255,0.8)";
    for (let i = 0; i < 140; i++) { ctx.beginPath(); ctx.arc((i * 137) % W, (i * 89) % H, (i % 3) + 1.5, 0, Math.PI * 2); ctx.fill(); }
    lights(ctx);
  }
  if (festive) { ctx.fillStyle = "rgba(20,36,27,0.92)"; ctx.fillRect(60, 120, W - 120, 230); }
  const accent = festive ? "#E8232B" : "#E01E26";
  ctx.textAlign = "left";
  ctx.fillStyle = festive ? "#F2C14E" : accent;
  ctx.font = "bold 30px Helvetica, Arial, sans-serif";
  ctx.fillText(festive ? "FORK·FATE · HOLIDAY EDITION" : "FORK·FATE", 80, 170);
  ctx.fillStyle = "#FFFFFF";
  ctx.font = "bold 76px Georgia, serif";
  ctx.fillText(fit(ctx, label, W - 160), 80, 260);
  const done = stops.filter((s) => visited[s.id]).length;
  ctx.fillStyle = "rgba(255,255,255,0.65)";
  ctx.font = "34px Helvetica, Arial, sans-serif";
  ctx.fillText(`${done}/${stops.length} stops checked in`, 80, 320);
  const rowH = Math.min(150, 860 / Math.max(stops.length, 1));
  stops.forEach((s, i) => {
    const y = 400 + i * rowH;
    ctx.fillStyle = festive ? "rgba(20,36,27,0.92)" : "rgba(30,30,30,0.92)";
    ctx.fillRect(70, y, W - 140, rowH - 18);
    ctx.fillStyle = visited[s.id] ? (festive ? "#2E9E5B" : "#2E7D32") : accent;
    ctx.beginPath(); ctx.arc(130, y + (rowH - 18) / 2, 30, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#FFFFFF";
    ctx.font = "bold 32px Helvetica, Arial, sans-serif";
    ctx.textAlign = "center"; ctx.fillText(String(i + 1), 130, y + (rowH - 18) / 2 + 11);
    ctx.textAlign = "left";
    ctx.font = "bold 40px Georgia, serif";
    ctx.fillText(fit(ctx, s.name || "", W - 400), 190, y + (rowH - 18) / 2 - 2);
    ctx.fillStyle = "rgba(255,255,255,0.55)";
    ctx.font = "26px Helvetica, Arial, sans-serif";
    ctx.fillText(fit(ctx, s.cuisine || "", W - 400), 190, y + (rowH - 18) / 2 + 34);
    if (visited[s.id]) stamp(ctx, W - 140, y + (rowH - 18) / 2, festive ? "#F2C14E" : "#2E7D32");
  });
  ctx.fillStyle = accent;
  ctx.font = "bold 40px Georgia, serif";
  ctx.textAlign = "center";
  ctx.fillText("Let fate decide · fork-fate.com", W / 2, H - 70);
  return new Promise((res) => c.toBlob(res, "image/png"));
}

/** Native share sheet with the image when supported, else download it. */
export async function shareCrawlCard(opts) {
  const blob = await crawlCardBlob(opts);
  const file = new File([blob], "fork-fate-crawl.png", { type: "image/png" });
  if (navigator.canShare?.({ files: [file] })) {
    try { await navigator.share({ files: [file], title: opts.label }); return "shared"; } catch (e) { if (e?.name === "AbortError") return "cancelled"; }
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = file.name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  return "downloaded";
}
