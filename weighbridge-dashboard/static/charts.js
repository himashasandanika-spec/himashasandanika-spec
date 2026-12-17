// Tiny SVG chart helpers (no external libraries). Charts redraw on resize.
const Charts = (() => {
  const NS = "http://www.w3.org/2000/svg";
  const tip = () => document.getElementById("tip");

  function short(n) {
    const a = Math.abs(n);
    if (a >= 1e6) return (n / 1e6).toFixed(a >= 1e7 ? 1 : 2).replace(/\.0+$/, "") + "M";
    if (a >= 1e3) return (n / 1e3).toFixed(a >= 1e5 ? 0 : 1).replace(/\.0$/, "") + "K";
    return String(Math.round(n));
  }

  function niceMax(v) {
    if (v <= 0) return 1;
    const p = 10 ** Math.floor(Math.log10(v)), f = v / p;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p;
  }

  function el(tag, attrs, parent, text) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }

  function hover(node, html) {
    node.addEventListener("mousemove", (e) => {
      const t = tip(); t.innerHTML = html; t.style.display = "block";
      t.style.left = Math.min(e.clientX + 12, innerWidth - t.offsetWidth - 8) + "px"; t.style.top = e.clientY + 12 + "px";
    });
    node.addEventListener("mouseleave", () => { tip().style.display = "none"; });
  }

  function frame(container, opts) {
    container.innerHTML = "";
    const legendH = opts.legend ? 22 : 0;
    const W = Math.max(container.clientWidth, 200), H = Math.max(container.clientHeight - legendH, 100);
    const svg = el("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}` }, container);
    if (opts.legend) {
      const lg = document.createElement("div"); lg.className = "legend";
      lg.innerHTML = opts.legend.map((s) => `<span><i style="background:${s.color}"></i>${s.name}</span>`).join("");
      container.appendChild(lg);
    }
    return { svg, W, H };
  }

  function yAxis(svg, pad, W, H, max, fmt) {
    // pick a tick count that gives round steps and enough vertical room
    const nice = (s) => { const f = s / 10 ** Math.floor(Math.log10(s)); return [1, 2, 2.5, 5].some((x) => Math.abs(f - x) < 1e-9); };
    const ticks = [5, 4, 2].find((t) => nice(max / t) && (H - pad.t - pad.b) / t >= 22) || 2;
    for (let i = 0; i <= ticks; i++) {
      const v = (max / ticks) * i, y = H - pad.b - (v / max) * (H - pad.t - pad.b);
      el("line", { x1: pad.l, x2: W - pad.r, y1: y, y2: y, stroke: "#e3edf9" }, svg);
      el("text", { x: pad.l - 6, y: y + 4, "text-anchor": "end", "font-size": 11.5, fill: "#2b3a57" }, svg, fmt(v));
    }
  }

  function xLabels(svg, labels, xOf, H, pad, every) {
    labels.forEach((l, i) => {
      if (i % every && i !== labels.length - 1) return;
      el("text", { x: xOf(i), y: H - pad.b + 16, "text-anchor": "middle", "font-size": 11.5, fill: "#2b3a57" }, svg, l);
    });
  }

  /** Grouped vertical bars. series: [{name, color, values}] */
  function bars(container, { labels, series, fmt = short, valueLabels = true, legend = true, tipFmt }) {
    const { svg, W, H } = frame(container, { legend: legend && series.length > 1 ? series : null });
    const pad = { t: 22, r: 8, b: 24, l: 42 };
    const max = niceMax(Math.max(1, ...series.flatMap((s) => s.values)));
    yAxis(svg, pad, W, H, max, fmt);
    const n = labels.length || 1, slot = (W - pad.l - pad.r) / n;
    const bw = Math.min(26, (slot * 0.72) / series.length);
    const y = (v) => H - pad.b - (v / max) * (H - pad.t - pad.b);
    const xOf = (i) => pad.l + slot * i + slot / 2;
    // label every bar when there is room, otherwise only the highest, lowest and latest
    const v0 = series[0].values, roomy = slot >= 44;
    const keyIdx = new Set([v0.indexOf(Math.max(...v0)), v0.indexOf(Math.min(...v0.filter((v) => v > 0))), v0.length - 1]);
    labels.forEach((lab, i) => {
      series.forEach((s, j) => {
        const v = s.values[i] || 0, x = xOf(i) - (bw * series.length) / 2 + j * bw;
        const r = el("rect", { x: x + 1, y: y(v), width: Math.max(bw - 2, 1), height: Math.max(H - pad.b - y(v), 0), rx: 2, fill: s.color }, svg);
        hover(r, `<b>${lab}</b><br>${s.name}: ${(tipFmt || fmt)(v)}`);
        if (valueLabels && j === 0 && v > 0 && n <= 14 && (roomy || keyIdx.has(i)))
          el("text", { x: x + bw / 2, y: y(v) - 5, "text-anchor": "middle", "font-size": 11, "font-weight": 700, fill: "#0d1b3d" }, svg, short(v));
      });
    });
    xLabels(svg, labels, xOf, H, pad, Math.ceil(n / Math.max(2, Math.floor((W - 60) / 64))));
  }

  /** Single line with dots. */
  function line(container, { labels, values, fmt = short, color = "#1565d8", min0 = true, area = false, dots = true, tipFmt }) {
    const { svg, W, H } = frame(container, {});
    const pad = { t: 14, r: 12, b: 24, l: 42 };
    const vals = values.filter((v) => v != null);
    if (!vals.length) { el("text", { x: W / 2, y: H / 2, "text-anchor": "middle", fill: "#51607d" }, svg, "No data"); return; }
    const max = niceMax(Math.max(...vals));
    yAxis(svg, pad, W, H, max, fmt);
    const n = labels.length, step = n > 1 ? (W - pad.l - pad.r - 16) / (n - 1) : 0;
    const xOf = (i) => pad.l + 8 + step * i, y = (v) => H - pad.b - (v / max) * (H - pad.t - pad.b);
    const pts = values.map((v, i) => (v == null ? null : [xOf(i), y(v)])).filter(Boolean);
    if (area) el("path", { d: `M${pts[0][0]},${H - pad.b}L${pts.map((p) => p.join(",")).join("L")}L${pts.at(-1)[0]},${H - pad.b}Z`, fill: color, opacity: .12 }, svg);
    el("polyline", { points: pts.map((p) => p.join(",")).join(" "), fill: "none", stroke: color, "stroke-width": 2.5, "stroke-linejoin": "round" }, svg);
    values.forEach((v, i) => {
      if (v == null) return;
      const hit = el("circle", { cx: xOf(i), cy: y(v), r: dots ? 4 : 6, fill: dots ? color : "transparent", stroke: dots ? "#fff" : "none", "stroke-width": 1.5 }, svg);
      hover(hit, `<b>${labels[i]}</b><br>${(tipFmt || fmt)(v)}`);
    });
    xLabels(svg, labels, xOf, H, pad, Math.ceil(n / Math.max(2, Math.floor((W - 60) / 64))));
  }

  /** Horizontal bars (ranking). items: [{name, value}] */
  function hbars(container, { items, fmt = short, color = "#1565d8" }) {
    const { svg, W, H } = frame(container, {});
    const pad = { t: 4, r: 52, b: 4, l: Math.min(190, W * 0.42) };
    const max = Math.max(1, ...items.map((d) => d.value));
    const rowH = (H - pad.t - pad.b) / Math.max(items.length, 1);
    items.forEach((d, i) => {
      const y = pad.t + rowH * i, w = (d.value / max) * (W - pad.l - pad.r);
      el("text", { x: pad.l - 8, y: y + rowH / 2 + 4, "text-anchor": "end", "font-size": 12, fill: "#0d1b3d" }, svg, d.name);
      const r = el("rect", { x: pad.l, y: y + rowH * 0.18, width: Math.max(w, 1), height: rowH * 0.64, rx: 4, fill: color }, svg);
      hover(r, `<b>${d.name}</b><br>${fmt(d.value)}`);
      el("text", { x: pad.l + w + 6, y: y + rowH / 2 + 4, "font-size": 12, "font-weight": 700, fill: "#0d1b3d" }, svg, short(d.value));
    });
  }

  return { bars, line, hbars, short };
})();
