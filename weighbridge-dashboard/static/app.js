// Plantation dashboard front end. Data comes from /api/<page>?year=YYYY.
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const num = (n, d = 0) => (n == null ? "–" : Number(n).toLocaleString("en-LK", { minimumFractionDigits: d, maximumFractionDigits: d }));
const K = Charts.short;
const kg = (n) => `${K(n)}<small>kg</small>`;
const lkr = (n) => `${K(n)}<small>LKR</small>`;
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const monLabel = (ym) => MON[+ym.slice(5, 7) - 1];
const dmy = (iso) => (iso ? `${+iso.slice(8, 10)}-${MON[+iso.slice(5, 7) - 1]}-${iso.slice(2, 4)}` : "–");
const C = { in: "#0d55c9", out: "#a9d4ff", pay: "#1560d4", moist: "#1565d8", bal: "#2e9e3a" };

const WOOD_ART = { Gliricidia: "a-gliricidia", Mango: "a-mango", Own: "a-own" };
let page = "overview", cache = {}, timer, refreshSeconds = 60;

// ------------------------------------------------------------------ boot
(async function init() {
  try {
    const cfg = await (await fetch("/api/config")).json();
    $("#company").textContent = cfg.company;
    $("#tagline").textContent = cfg.tagline;
    refreshSeconds = cfg.refresh_seconds || 60;
    const sel = $("#year");
    for (let y = cfg.year; y > cfg.year - 5; y--) sel.add(new Option(y, y));
  } catch { /* server not reachable: load() shows the error */ }
  $("#year").addEventListener("change", () => { cache = {}; load(); });
  addEventListener("hashchange", route);
  let rt; addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => cache[page] && RENDER[page](cache[page]), 150); });
  document.addEventListener("click", (e) => { const b = e.target.closest("button[data-csv]"); if (b) csv(b.dataset.csv); });
  $("#supSearch").addEventListener("input", () => cache.suppliers && supTable(cache.suppliers));
  $("#paySearch").addEventListener("input", () => cache.payments && payTable(cache.payments));
  $("#payFilter").addEventListener("change", () => cache.payments && payTable(cache.payments));
  route();
})();

function route() {
  page = (location.hash.slice(1) || "overview");
  if (!RENDER[page]) page = "overview";
  document.querySelectorAll(".page").forEach((p) => (p.hidden = p.id !== "page-" + page));
  document.querySelectorAll(".sidebar a").forEach((a) => a.classList.toggle("active", a.dataset.page === page));
  if (cache[page]) RENDER[page](cache[page]);
  load();
}

async function load() {
  clearTimeout(timer);
  const p = page;
  try {
    const res = await fetch(`/api/${p}?year=${$("#year").value || ""}`);
    const d = await res.json();
    if (!res.ok) throw new Error(d.error || res.statusText);
    cache[p] = d;
    $("#error").hidden = true;
    $("#sync").classList.remove("err");
    $("#sync").textContent = `Synced ${d.generated_at.slice(11, 16)} · auto-refresh ${refreshSeconds}s`;
    if (p === page) RENDER[p](d);
  } catch (err) {
    $("#error").hidden = false;
    $("#error").textContent = "Could not load data: " + err.message;
    $("#sync").classList.add("err");
    $("#sync").textContent = "Data source offline – showing last data";
  }
  timer = setTimeout(load, refreshSeconds * 1000);
}

// --------------------------------------------------------------- overview
function overview(d) {
  $("#lastUpdate").textContent = dmy(d.last_update);

  $("#purchTiles").innerHTML = d.purchasing_by_type.map((t, i) => `
    <div class="tile purch"><div class="t-name">${esc(t.name)}</div>
      <div class="big">${K(t.kg)}<small>kg</small></div>
      <svg viewBox="0 0 64 64" class="art-corner ${i === 0 ? "l" : ""}"><use href="#${WOOD_ART[t.name] || "a-own"}"/></svg></div>`).join("");

  $("#supplyRows").innerHTML = d.supply_by_distance.map((s) => `
    <tr><td>${esc(s.name)}</td><td class="num">${num(s.kg)}</td>
      <td><div class="bar"><i style="width:${s.pct}%"></i></div></td><td class="num">${Math.round(s.pct)}%</td></tr>`).join("")
    + `<tr><td class="sub">${dmy(d.last_purchase_date)} total</td><td class="num"><b>${num(d.supply_total_kg)}</b></td><td></td><td></td></tr>`;

  $("#payMade").innerHTML = lkr(d.payment.made);
  $("#payOut").innerHTML = lkr(d.payment.outstanding);
  $("#lastCons").innerHTML = kg(d.stock.last_consumption);
  $("#stockBal").innerHTML = kg(d.stock.balance);
  $("#lastMoist").textContent = d.moisture.last_pct == null ? "–" : num(d.moisture.last_pct, 2);

  const labels = d.monthly.map((m) => monLabel(m.month));
  Charts.line($("#chMoist"), { labels, values: d.moisture.monthly.map((m) => m.pct), fmt: (v) => v.toFixed(0) + "%", tipFmt: (v) => v.toFixed(2) + " %" });
  Charts.bars($("#chStock"), { labels, series: [
    { name: "Stock In", color: C.in, values: d.monthly.map((m) => m.stock_in) },
    { name: "Consumption", color: C.out, values: d.monthly.map((m) => m.consumption) }],
    tipFmt: (v) => num(v) + " kg" });
  Charts.bars($("#chPay"), { labels, series: [{ name: "Payment Made", color: C.pay, values: d.monthly.map((m) => m.payment_made) }],
    tipFmt: (v) => "LKR " + num(v) });
  $("#chPay").insertAdjacentHTML("beforeend", `<div class="legend"><span><i style="background:${C.pay}"></i>Payment Made (LKR)</span></div>`);

  $("#pendCount").textContent = `· ${d.pending.length} unpaid loads`;
  $("#pendRows").innerHTML = d.pending.map((p) => `
    <tr title="${esc(p.ticket_no)} · ${esc(p.supplier)}"><td>${esc(p.vehicle_no)}</td><td>${dmy(p.date)}</td>
      <td class="num">${num(p.kg)}</td><td class="num">${num(p.outstanding)}</td>
      <td class="c"><span class="status ${p.status}">${p.status}</span></td></tr>`).join("")
    || `<tr><td colspan="5" class="c sub">No outstanding payments 🎉</td></tr>`;
  $("#pendKg").textContent = num(d.pending_total.kg);
  $("#pendAmt").textContent = num(d.pending_total.outstanding);

  $("#annCons").innerHTML = kg(d.annual.consumption);
  $("#annIn").innerHTML = kg(d.annual.stock_in);
  $("#annOut").innerHTML = lkr(d.annual.outstanding);
}

// -------------------------------------------------------------- suppliers
function suppliers(d) {
  const total = d.by_wood_type.reduce((a, b) => a + b.kg, 0) || 1;
  $("#supTypeTiles").innerHTML = d.by_wood_type.map((t) => `
    <div class="tile"><svg viewBox="0 0 64 64" class="art"><use href="#${WOOD_ART[t.name] || "a-own"}"/></svg>
      <div class="t-name">${esc(t.name)}</div><div class="big">${kg(t.kg)}</div><div class="sub">${(100 * t.kg / total).toFixed(1)}% of intake</div></div>`).join("");
  Charts.hbars($("#chSup"), { items: d.suppliers.slice(0, 10).map((s) => ({ name: s.supplier, value: s.kg })), fmt: (v) => num(v) + " kg" });
  supTable(d);
}

function supTable(d) {
  const q = $("#supSearch").value.toLowerCase();
  const rows = d.suppliers.filter((s) => !q || s.supplier.toLowerCase().includes(q));
  table($("#supTable"), [
    ["Supplier", "supplier"], ["Supply Type", "supply_type"], ["Main Wood", "main_wood_type"], ["Loads", "trips", 1],
    ["Firewood KG", "kg", 1], ["Avg Moisture %", "moisture_pct", 2], ["Amount (LKR)", "amount", 1],
    ["Paid (LKR)", "paid", 1], ["Outstanding (LKR)", "outstanding", 1], ["Last Supply", "last_supply", "date"],
  ], rows, { trips: 1, kg: 1, amount: 1, paid: 1, outstanding: 1 });
}

// --------------------------------------------------------------- payments
function payments(d) {
  const c = d.counts;
  $("#payTiles").innerHTML = `
    <div class="tile"><svg viewBox="0 0 40 40" class="status-ic"><use href="#i-ok"/></svg><div class="pill">Payment Made</div><div class="big">${lkr(d.made)}</div><div class="sub">${c.Paid || 0} loads fully paid</div></div>
    <div class="tile"><svg viewBox="0 0 40 40" class="status-ic"><use href="#i-warn"/></svg><div class="pill">Outstanding</div><div class="big">${lkr(d.outstanding)}</div><div class="sub">${c.Pending || 0} pending · ${c.Partial || 0} partial</div></div>`;
  const months = {};
  d.tickets.forEach((t) => {
    if (!t.paid) return;
    const m = (t.payment_date || t.date).slice(0, 7);
    months[m] = (months[m] || 0) + t.paid;
  });
  const keys = Object.keys(months).sort();
  Charts.bars($("#chPay2"), { labels: keys.map(monLabel), series: [{ name: "Payment Made", color: C.pay, values: keys.map((k) => months[k]) }], tipFmt: (v) => "LKR " + num(v) });
  payTable(d);
}

function payTable(d) {
  const q = $("#paySearch").value.toLowerCase(), st = $("#payFilter").value;
  const rows = d.tickets.filter((t) => (!st || t.status === st) &&
    (!q || `${t.vehicle_no} ${t.supplier} ${t.ticket_no}`.toLowerCase().includes(q)));
  table($("#payTable"), [
    ["Ticket", "ticket_no"], ["Date", "date", "date"], ["Vehicle No", "vehicle_no"], ["Supplier", "supplier"],
    ["Firewood KG", "kg", 1], ["Amount (LKR)", "amount", 1], ["Paid (LKR)", "paid", 1], ["Outstanding (LKR)", "outstanding", 1],
    ["Paid On", "payment_date", "date"], ["Status", "status", "status"],
  ], rows, { kg: 1, amount: 1, paid: 1, outstanding: 1 });
}

// ------------------------------------------------------------------ stock
function stock(d) {
  const last = d.daily.at(-1) || { balance: d.opening_stock };
  const tin = d.daily.reduce((a, x) => a + x.stock_in, 0), tout = d.daily.reduce((a, x) => a + x.consumption, 0);
  $("#lastUpdate").textContent = dmy(last.date);
  $("#stockTiles").innerHTML = `
    <div class="tile"><div class="pill">Opening Stock (1 Jan)</div><div class="big">${kg(d.opening_stock)}</div></div>
    <div class="tile"><svg viewBox="0 0 64 64" class="art"><use href="#a-logs"/></svg><div class="pill">Stock In</div><div class="big">${kg(tin)}</div></div>
    <div class="tile"><svg viewBox="0 0 64 64" class="art"><use href="#a-tree"/></svg><div class="pill">Consumption</div><div class="big">${kg(tout)}</div></div>
    <div class="tile"><div class="pill">Current Stock Balance</div><div class="big">${kg(last.balance)}</div><div class="sub">≈ ${(last.balance / Math.max(1, tout / Math.max(1, d.daily.filter((x) => x.consumption).length))).toFixed(1)} days of consumption</div></div>`;
  const recent = d.daily.slice(-30);
  Charts.bars($("#chDaily"), { labels: recent.map((x) => +x.date.slice(8)), valueLabels: false, series: [
    { name: "Stock In", color: C.in, values: recent.map((x) => x.stock_in) },
    { name: "Consumption", color: C.out, values: recent.map((x) => x.consumption) }], tipFmt: (v) => num(v) + " kg" });
  const firstDay = d.daily.findIndex((x) => x.stock_in || x.consumption);
  const bal = d.daily.slice(Math.max(firstDay, 0));
  Charts.line($("#chBal"), { labels: bal.map((x) => dmy(x.date).slice(0, -3)), values: bal.map((x) => x.balance), color: C.bal, area: true, dots: false, tipFmt: (v) => num(v) + " kg" });
  table($("#stockTable"), [["Month", "month", "month"], ["Stock In (kg)", "stock_in", 1], ["Consumption (kg)", "consumption", 1],
    ["Closing Balance (kg)", "closing_balance", 1], ["Avg Moisture %", "moisture_pct", 2]], d.monthly, { stock_in: 1, consumption: 1 });
}

const RENDER = { overview, suppliers, payments, stock };

// ---------------------------------------------------------------- helpers
/** cols: [label, key, type] where type 1 = integer, 2 = 2 decimals, "date", "status". sums: keys to total. */
function table(tbl, cols, rows, sums = {}) {
  const sort = tbl._sort;
  if (sort) rows = [...rows].sort((a, b) => (a[sort.k] > b[sort.k] ? 1 : a[sort.k] < b[sort.k] ? -1 : 0) * sort.dir);
  const cell = (r, [, k, t]) => t === 1 ? `<td class="num">${num(r[k])}</td>` : t === 2 ? `<td class="num">${r[k] == null ? "–" : num(r[k], 2)}</td>`
    : t === "month" ? `<td>${MON[+r[k].slice(5, 7) - 1]} ${r[k].slice(0, 4)}</td>` : t === "date" ? `<td>${r[k] ? dmy(r[k]) : "–"}</td>` : t === "status" ? `<td class="c"><span class="status ${esc(r[k])}">${esc(r[k])}</span></td>`
    : `<td>${esc(r[k])}</td>`;
  const foot = Object.keys(sums).length ? `<tfoot><tr>${cols.map(([, k], i) => i === 0 ? `<td>Total (${rows.length})</td>`
    : sums[k] ? `<td class="num">${num(rows.reduce((a, r) => a + (r[k] || 0), 0))}</td>` : "<td></td>").join("")}</tr></tfoot>` : "";
  tbl.innerHTML = `<thead><tr>${cols.map(([l, k, t]) => `<th class="sortable ${t === 1 || t === 2 ? "num" : ""}" data-k="${k}">${l}${sort && sort.k === k ? (sort.dir > 0 ? " ▲" : " ▼") : ""}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr>${cols.map((c) => cell(r, c)).join("")}</tr>`).join("") || `<tr><td colspan="${cols.length}" class="c sub">No rows</td></tr>`}</tbody>${foot}`;
  tbl.querySelectorAll("th").forEach((th) => th.onclick = () => {
    tbl._sort = { k: th.dataset.k, dir: sort && sort.k === th.dataset.k ? -sort.dir : (th.classList.contains("num") ? -1 : 1) };
    RENDER[page](cache[page]);
  });
}

function csv(id) {
  const rows = [...document.getElementById(id).querySelectorAll("tr")].map((tr) =>
    [...tr.children].map((c) => `"${c.textContent.replace(/[▲▼]/g, "").trim().replace(/"/g, '""')}"`).join(","));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + rows.join("\r\n")], { type: "text/csv" }));
  a.download = `${id.replace("Table", "")}-${$("#year").value}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}
