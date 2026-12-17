"""Creates demo_weighbridge.db with 60 days of realistic plantation weighbridge tickets."""
import random
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import config

random.seed(42)
SUPPLIERS = {  # supplier -> divisions
    "Ambewela Estate": ["Upper", "Lower"], "Hatton Estate": ["North", "South", "East"],
    "Kandapola Estate": ["Div A", "Div B"], "Rakwana Estate": ["Main"],
    "Deniyaya Smallholders": ["Route 1", "Route 2"], "Agalawatte Estate": ["Field 3", "Field 7"],
    "Kegalle Rubber Co.": ["Block 1"], "Kurunegala Coconut Mill": ["Main"],
}
PRODUCTS_IN = {  # product -> (net kg range, deduction % range, suppliers)
    "Green Leaf": ((1200, 4800), (2, 6), ["Ambewela Estate", "Hatton Estate", "Kandapola Estate",
                                          "Rakwana Estate", "Deniyaya Smallholders"]),
    "Rubber Latex": ((800, 2500), (1, 3), ["Agalawatte Estate", "Kegalle Rubber Co."]),
    "Coconut": ((2000, 6000), (0, 1), ["Kurunegala Coconut Mill"]),
}
PRODUCTS_OUT = {"Made Tea": (2000, 7000), "Fertilizer": (3000, 9000)}
OPERATORS = ["Nimal", "Kasun", "Dilani"]
DRIVERS = ["Sunil", "Ruwan", "Chaminda", "Pradeep", "Lasantha", "Mahesh", "Asanka", "Roshan"]
VEHICLES = [f"{p} {l}-{random.randint(1000, 9999)}" for p, l in
            [("CP", "LA"), ("CP", "LB"), ("UVA", "LK"), ("SG", "LE"), ("WP", "LM"), ("NW", "LH"),
             ("CP", "LC"), ("SP", "LD"), ("UVA", "LF"), ("WP", "LN"), ("CP", "LG"), ("SG", "LJ")]]


def main():
    path = Path(config.SQLITE_PATH)
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript((Path(__file__).parent / "schema.sql").read_text())
    now = datetime.now()
    n = 0
    for day_offset in range(60, -1, -1):
        day = date.today() - timedelta(days=day_offset)
        trips = random.randint(28, 45) if day.weekday() < 6 else random.randint(10, 18)
        for _ in range(trips):
            hour = random.choices(range(5, 20), weights=[1, 3, 6, 8, 7, 5, 4, 6, 8, 9, 7, 5, 3, 2, 1])[0]
            t_in = datetime.combine(day, datetime.min.time()) + timedelta(hours=hour, minutes=random.randint(0, 59))
            if t_in > now:
                continue
            n += 1
            if random.random() < 0.85:
                product = random.choices(list(PRODUCTS_IN), weights=[6, 2, 1])[0]
                (lo, hi), (dlo, dhi), sups = PRODUCTS_IN[product]
                supplier, direction = random.choice(sups), "IN"
                net = random.uniform(lo, hi); ded = net * random.uniform(dlo, dhi) / 100
                tare = random.uniform(3500, 7500)
                first, second = tare + net + ded, tare
            else:
                product = random.choice(list(PRODUCTS_OUT))
                supplier, direction = ("Colombo Tea Brokers" if product == "Made Tea" else "Central Stores"), "OUT"
                net = random.uniform(*PRODUCTS_OUT[product]); ded = 0
                tare = random.uniform(4000, 8000)
                first, second = tare, tare + net
            t_out = t_in + timedelta(minutes=random.gauss(22, 7) if random.random() > .1 else random.uniform(45, 90))
            status = "COMPLETED"
            if random.random() < 0.02:
                status = "CANCELLED"
            if t_out > now:
                status, t_out, second = "OPEN", None, None
            con.execute("INSERT INTO weigh_tickets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                f"WB{day:%y%m%d}-{n:05d}", random.choice(VEHICLES), random.choice(DRIVERS), supplier,
                random.choice(SUPPLIERS.get(supplier, ["-"])), product, direction,
                round(first), None if second is None else round(second), 0 if second is None else round(ded),
                t_in.strftime("%Y-%m-%d %H:%M:%S"), t_out.strftime("%Y-%m-%d %H:%M:%S") if t_out else None,
                random.choice(OPERATORS), status))
    # make sure a couple of vehicles are currently on site for the demo
    for i, v in enumerate(VEHICLES[:3]):
        t_in = now - timedelta(minutes=8 + i * 11)
        con.execute("INSERT INTO weigh_tickets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            f"WB{now:%y%m%d}-OPEN{i}", v, DRIVERS[i], "Hatton Estate", "North", "Green Leaf", "IN",
            round(random.uniform(6000, 9500)), None, 0, t_in.strftime("%Y-%m-%d %H:%M:%S"), None, "Nimal", "OPEN"))
    con.commit()
    print(f"Created {path} with {n + 3} tickets")


if __name__ == "__main__":
    main()
