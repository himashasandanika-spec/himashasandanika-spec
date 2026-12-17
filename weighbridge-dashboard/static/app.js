// Weighbridge dashboard front end - no external libraries.
const $ = (s) => document.querySelector(s);
const fmt = (n) => (n == null ? "–" : Number(n).toLocaleString("en-LK", { maximumFractionDigits: 0 }));
const tonnes = (kg) => (kg >= 10000 ? (kg / 1000).toLocaleString("en-LK", { maximumFractionDigits: 1 }) + " t" : fmt(kg) + " kg");
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const tip = $("#tip");
let timer;

function showTip(e, html) { tip.innerHTML = html; tip.style.display = "block"; tip.style.left = e.clientX + 12 + "px"; tip.style.top = e.clientY + 12 + "px"; }
function hideTip() { tip.style.display = "none"; }

async function load() {
  const params = new URLSearchParams(new FormData($("#filters")));
  try {
    const res = await fetch("/api/dashboard?" + params);
    const d = await res.json();
    if (!res.ok) throw new Error(d.error || res.statusText);
    $("#error").hidden = true;
    render(d);
  } catch (err) {
    $("#error").hidden = false;
    $("#error").textContent = "Could not load data: " + err.message;
  }
}

function fillSelect(sel, values) {
  const cur = sel.value;
  sel.innerHTML = '<option value="">All</option>' + values.map((v) => `<option>${esc(v)}</option>`).join("");
  sel.value = values.includes(cur) ? cur : "";
}

function render(d) {
  const f = $("#filters");
  if (!f.from.value) f.from.value = d.range.from;
  if (!f.to.value) f.to.value = d.range.to;
  fillSelect(f.product, d.filters.products);
  fillSelect(f.supplier, d.filters.suppliers);
  $("#updated").textContent = `Updated ${d.generated_at} · ${d.range.from} → ${d.range.to}`;

  const k = d.kpi;
  const kpis = [
    ["Today's net weight", tonnes(k.today_net_kg), `${k.today_trips} completed trips today`],
    ["Total net weight", tonnes(k.total_net_kg), "completed tickets in range"],
    ["Completed trips", fmt(k.trips), `${k.cancelled} cancelled`],
    ["Avg net per day", tonnes(k.avg_net_per_day_kg), "over selected days"],
    ["Avg turnaround", k.avg_turnaround_min == null ? "–" : k.avg_turnaround_min + " min", "1st → 2nd weighing"],
    ["Deductions", k.deduction_pct + " %", "water / bag / moisture"],
    ["On site now", fmt(k.on_site), "open tickets"],
  ];
  $("#kpis").innerHTML = kpis.map(([l, v, n]) =>
    `<div class="kpi"><div class="label">${l}</div><div class="value">${v}</div><div class="note">${n}</div></div>`).join("");

  trendChart(d.trend);
  hourlyChart(d.hourly);
  productBars(d.by_product);
  supplierTable(d.by_supplier);
  onsiteTable(d.on_site);
  recentTable(d.recent);
}

function axisMax(v) { if (v <= 0) return 1; const p = 10 ** Math.floor(Math.log10(v)); return Math.ceil(v / p) * p; }

function trendChart(rows) {
  const W = 1000, H = 260, L = 56, B = 24, T = 10, R = 10;
  const max = axisMax(Math.max(...rows.map((r) => r.in + r.out), 0));
  const bw = (W - L - R) / Math.max(rows.length, 1);
  const y = (v) => H - B - (v / max) * (H - B - T);
  let s = "";
  for (let i = 0; i <= 4; i++) {
    const v = (max / 4) * i;
    s += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#e3e8e4"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${fmt(v)}</text>`;
  }
  rows.forEach((r, i) => {
    const x = L + i * bw + bw * 0.15, w = bw * 0.7;
    s += `<g data-i="${i}"><rect x="${L + i * bw}" y="${T}" width="${bw}" height="${H - B - T}" fill="transparent"/>`;
    s += `<rect x="${x}" y="${y(r.in)}" width="${w}" height="${H - B - y(r.in)}" fill="var(--c1)"/>`;
    s += `<rect x="${x}" y="${y(r.in + r.out)}" width="${w}" height="${y(r.in) - y(r.in + r.out)}" fill="var(--c2)"/></g>`;
    const every = Math.ceil(rows.length / 10);
    if (i % every === 0) s += `<text x="${x + w / 2}" y="${H - 6}" text-anchor="middle">${r.date.slice(5)}</text>`;
  });
  const el = $("#trend");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}">${s}</svg>`;
  el.querySelectorAll("g[data-i]").forEach((g) => {
    const r = rows[g.dataset.i];
    g.onmousemove = (e) => showTip(e, `<b>${r.date}</b><br>IN: ${fmt(r.in)} kg<br>OUT: ${fmt(r.out)} kg<br>${r.trips} trips`);
    g.onmouseleave = hideTip;
  });
}

function hourlyChart(hours) {
  const W = 500, H = 200, L = 30, B = 22, T = 8;
  const max = axisMax(Math.max(...hours));
  const bw = (W - L) / 24, y = (v) => H - B - (v / max) * (H - B - T);
  let s = `<text x="${L - 4}" y="${y(max) + 4}" text-anchor="end">${max}</text><text x="${L - 4}" y="${H - B}" text-anchor="end">0</text>`;
  hours.forEach((v, h) => {
    s += `<rect data-h="${h}" x="${L + h * bw + 2}" y="${y(v)}" width="${bw - 4}" height="${H - B - y(v)}" fill="var(--c1)" rx="2"/>`;
    if (h % 3 === 0) s += `<text x="${L + h * bw + bw / 2}" y="${H - 6}" text-anchor="middle">${String(h).padStart(2, "0")}</text>`;
  });
  const el = $("#hourly");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}">${s}</svg>`;
  el.querySelectorAll("rect[data-h]").forEach((r) => {
    const h = +r.dataset.h;
    r.onmousemove = (e) => showTip(e, `${String(h).padStart(2, "0")}:00–${String(h + 1).padStart(2, "0")}:00<br>${hours[h]} vehicles`);
    r.onmouseleave = hideTip;
  });
}

function productBars(rows) {
  const max = Math.max(...rows.map((r) => r.net), 1);
  $("#products").innerHTML = rows.length ? rows.map((r) => `<div class="bar-row"><span>${esc(r.name)}</span>
     <div class="track"><div class="fill" style="width:${(100 * r.net) / max}%"></div></div><span class="num">${tonnes(r.net)}</span></div>`).join("")
    : '<div class="empty">No data</div>';
}

function supplierTable(rows) {
  $("#suppliers").innerHTML = `<tr><th>Supplier / Estate</th><th class="n">Trips</th><th class="n">Net</th><th class="n">Ded. %</th></tr>` +
    (rows.map((r) => `<tr><td>${esc(r.name)}</td><td class="n">${r.trips}</td><td class="n">${tonnes(r.net)}</td><td class="n">${r.ded_pct}</td></tr>`).join("")
      || '<tr><td colspan="4" class="empty">No data</td></tr>');
}

function minutesSince(ts) { return Math.round((Date.now() - new Date(ts.replace(" ", "T")).getTime()) / 60000); }

function onsiteTable(rows) {
  $("#onsite-count").textContent = rows.length;
  $("#onsite").innerHTML = `<tr><th>Vehicle</th><th>Supplier</th><th>Product</th><th class="n">1st weight</th><th class="n">Waiting</th></tr>` +
    (rows.map((r) => { const m = minutesSince(r.time_in);
      return `<tr><td>${esc(r.vehicle_no)}</td><td>${esc(r.supplier)}</td><td>${esc(r.product)}</td><td class="n">${fmt(r.first_weight)}</td>
              <td class="n ${m > 45 ? "late" : ""}">${m} min</td></tr>`; }).join("")
      || '<tr><td colspan="5" class="empty">No vehicles on site</td></tr>');
}

function recentTable(rows) {
  $("#recent").innerHTML = `<tr><th>Ticket</th><th>Time in</th><th>Vehicle</th><th>Supplier</th><th>Division</th><th>Product</th><th>Dir</th>
     <th class="n">1st (kg)</th><th class="n">2nd (kg)</th><th class="n">Ded. (kg)</th><th class="n">Net (kg)</th><th>Operator</th><th>Status</th></tr>` +
    rows.map((r) => `<tr><td>${esc(r.ticket_no)}</td><td>${esc(r.time_in.slice(5, 16))}</td><td>${esc(r.vehicle_no)}</td><td>${esc(r.supplier)}</td>
      <td>${esc(r.division)}</td><td>${esc(r.product)}</td><td>${r.direction}</td><td class="n">${fmt(r.first_weight)}</td>
      <td class="n">${fmt(r.second_weight)}</td><td class="n">${fmt(r.deduction_kg)}</td><td class="n">${r.status === "OPEN" ? "–" : fmt(r.net_kg)}</td>
      <td>${esc(r.operator)}</td><td><span class="pill ${esc(r.status)}">${esc(r.status)}</span></td></tr>`).join("");
}

function schedule() { clearInterval(timer); if ($("#auto").checked) timer = setInterval(load, 30000); }
$("#filters").addEventListener("change", (e) => { if (e.target.id === "auto") schedule(); else load(); });
schedule();
load();
