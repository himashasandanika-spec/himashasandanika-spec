"""KPI calculations. Pure functions over normalised rows (see source.py), so they
are easy to test and do not depend on where the data came from."""
from collections import defaultdict
from datetime import date, timedelta

import config


def _order(names, preferred):
    """Configured names first (in config order), then any others alphabetically."""
    names = set(names)
    return [n for n in preferred] + sorted(names - set(preferred))


def _outstanding(p):
    return max(p["amount"] - p["paid_amount"], 0.0)


def payment_status(p):
    if _outstanding(p) < 0.5:
        return "Paid"
    return "Partial" if p["paid_amount"] > 0 else "Pending"


def _wavg(rows, value, weight):
    pairs = [(r[value], r[weight]) for r in rows if r[value] is not None and r[weight] > 0]
    total_w = sum(w for _, w in pairs)
    return round(sum(v * w for v, w in pairs) / total_w, 2) if total_w else None


def _months(year, first, last):
    """'YYYY-MM' keys from first to last month (inclusive) within the year."""
    if not first:
        return []
    return [f"{year}-{m:02d}" for m in range(int(first[5:7]), int(last[5:7]) + 1)]


def _daily_stock(valid, consumption, year, until):
    """Per-day stock in / consumption / closing balance from 1 Jan to `until`."""
    stock_in, used = defaultdict(float), defaultdict(float)
    for p in valid:
        stock_in[p["weigh_time"][:10]] += p["net_kg"]
    for c in consumption:
        used[c["date"]] += c["consumption_kg"]
    balance = float(config.OPENING_STOCK_KG.get(year, 0))
    days, d = [], date(year, 1, 1)
    end = date.fromisoformat(until) if until else d - timedelta(days=1)
    while d <= end:
        k = d.isoformat()
        balance += stock_in[k] - used[k]
        days.append({"date": k, "stock_in": round(stock_in[k]), "consumption": round(used[k]),
                     "balance": round(balance)})
        d += timedelta(days=1)
    return days


def split(purchases, consumption, year):
    y = str(year)
    valid = [p for p in purchases if p["status"] == "COMPLETED" and p["weigh_time"][:4] == y]
    cons = [c for c in consumption if c["date"][:4] == y]
    last_purchase = max((p["weigh_time"][:10] for p in valid), default=None)
    last_cons = max((c["date"] for c in cons), default=None)
    last = max(filter(None, [last_purchase, last_cons]), default=None)
    return valid, cons, last_purchase, last_cons, last


def overview(purchases, consumption, year):
    valid, cons, last_purchase, last_cons, last = split(purchases, consumption, year)
    on_last = [p for p in valid if p["weigh_time"][:10] == last_purchase]

    by_type, by_supply = defaultdict(float), defaultdict(float)
    for p in on_last:
        by_type[p["wood_type"]] += p["net_kg"]
        by_supply[p["supply_type"]] += p["net_kg"]
    last_total = sum(by_supply.values())

    first = min([p["weigh_time"][:7] for p in valid] + [c["date"][:7] for c in cons], default=None)
    months = _months(year, first, last)
    monthly = {m: {"month": m, "stock_in": 0.0, "consumption": 0.0, "payment_made": 0.0, "_m": []} for m in months}
    for p in valid:
        m = monthly.get(p["weigh_time"][:7])
        if m:
            m["stock_in"] += p["net_kg"]
            m["_m"].append(p)
        pm = monthly.get((p["payment_date"] or p["weigh_time"])[:7])
        if pm and p["paid_amount"]:
            pm["payment_made"] += p["paid_amount"]
    for c in cons:
        if c["date"][:7] in monthly:
            monthly[c["date"][:7]]["consumption"] += c["consumption_kg"]
    monthly_rows = []
    for m in monthly.values():
        rows = m.pop("_m")
        monthly_rows.append({**{k: (round(v) if isinstance(v, float) else v) for k, v in m.items()},
                             "moisture_pct": _wavg(rows, "moisture_pct", "net_kg")})

    days = _daily_stock(valid, cons, year, last)
    pending = sorted((p for p in valid if _outstanding(p) >= 0.5), key=lambda p: p["weigh_time"])

    return {
        "year": year,
        "last_update": last,
        "last_purchase_date": last_purchase,
        "last_consumption_date": last_cons,
        "purchasing_by_type": [{"name": n, "kg": round(by_type.get(n, 0))}
                               for n in _order(by_type, config.WOOD_TYPES)],
        "supply_by_distance": [{"name": n, "kg": round(by_supply.get(n, 0)),
                                "pct": round(100 * by_supply.get(n, 0) / last_total, 1) if last_total else 0}
                               for n in _order(by_supply, config.SUPPLY_TYPES)],
        "supply_total_kg": round(last_total),
        "payment": {"made": round(sum(p["paid_amount"] for p in valid)),
                    "outstanding": round(sum(_outstanding(p) for p in valid))},
        "stock": {"last_consumption": round(sum(c["consumption_kg"] for c in cons if c["date"] == last_cons)),
                  "balance": days[-1]["balance"] if days else round(config.OPENING_STOCK_KG.get(year, 0))},
        "moisture": {"last_pct": _wavg(on_last, "moisture_pct", "net_kg"),
                     "monthly": [{"month": m["month"], "pct": m["moisture_pct"]} for m in monthly_rows]},
        "monthly": monthly_rows,
        "pending": [{"vehicle_no": p["vehicle_no"], "date": p["weigh_time"][:10], "ticket_no": p["ticket_no"],
                     "supplier": p["supplier"], "kg": round(p["net_kg"]), "outstanding": round(_outstanding(p)),
                     "status": payment_status(p)} for p in pending],
        "pending_total": {"kg": round(sum(p["net_kg"] for p in pending)),
                          "outstanding": round(sum(_outstanding(p) for p in pending))},
        "annual": {"consumption": round(sum(c["consumption_kg"] for c in cons)),
                   "stock_in": round(sum(p["net_kg"] for p in valid)),
                   "outstanding": round(sum(_outstanding(p) for p in valid))},
    }


def suppliers(purchases, consumption, year):
    valid, *_ = split(purchases, consumption, year)
    groups = defaultdict(list)
    for p in valid:
        groups[p["supplier"]].append(p)
    rows = []
    for name, ps in groups.items():
        kinds = defaultdict(float)
        for p in ps:
            kinds[p["wood_type"]] += p["net_kg"]
        rows.append({
            "supplier": name, "trips": len(ps), "kg": round(sum(p["net_kg"] for p in ps)),
            "main_wood_type": max(kinds, key=kinds.get), "supply_type": ps[-1]["supply_type"],
            "moisture_pct": _wavg(ps, "moisture_pct", "net_kg"),
            "amount": round(sum(p["amount"] for p in ps)), "paid": round(sum(p["paid_amount"] for p in ps)),
            "outstanding": round(sum(_outstanding(p) for p in ps)),
            "last_supply": max(p["weigh_time"][:10] for p in ps),
        })
    rows.sort(key=lambda r: -r["kg"])
    by_type = defaultdict(float)
    for p in valid:
        by_type[p["wood_type"]] += p["net_kg"]
    return {"year": year, "suppliers": rows,
            "by_wood_type": [{"name": n, "kg": round(by_type.get(n, 0))} for n in _order(by_type, config.WOOD_TYPES)]}


def payments(purchases, consumption, year):
    valid, *_ = split(purchases, consumption, year)
    tickets = [{"ticket_no": p["ticket_no"], "date": p["weigh_time"][:10], "vehicle_no": p["vehicle_no"],
                "supplier": p["supplier"], "kg": round(p["net_kg"]), "amount": round(p["amount"]),
                "paid": round(p["paid_amount"]), "outstanding": round(_outstanding(p)),
                "payment_date": p["payment_date"], "status": payment_status(p)}
               for p in sorted(valid, key=lambda p: p["weigh_time"], reverse=True)]
    counts = defaultdict(int)
    for t in tickets:
        counts[t["status"]] += 1
    return {"year": year, "tickets": tickets, "counts": counts,
            "made": round(sum(p["paid_amount"] for p in valid)),
            "outstanding": round(sum(_outstanding(p) for p in valid))}


def stock(purchases, consumption, year):
    valid, cons, *_, last = split(purchases, consumption, year)
    days = _daily_stock(valid, cons, year, last)
    monthly = {}
    for d in days:
        m = monthly.setdefault(d["date"][:7], {"month": d["date"][:7], "stock_in": 0, "consumption": 0})
        m["stock_in"] += d["stock_in"]
        m["consumption"] += d["consumption"]
        m["closing_balance"] = d["balance"]
    moist = defaultdict(list)
    for p in valid:
        moist[p["weigh_time"][:7]].append(p)
    for k, m in monthly.items():
        m["moisture_pct"] = _wavg(moist[k], "moisture_pct", "net_kg")
    return {"year": year, "opening_stock": config.OPENING_STOCK_KG.get(year, 0), "daily": days,
            "monthly": [m for m in monthly.values() if m["stock_in"] or m["consumption"]]}
