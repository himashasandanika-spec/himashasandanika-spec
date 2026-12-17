"""Creates demo_weighbridge.db: firewood purchases, payments and daily consumption
from 1 March of the current year until today."""
import random
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import config

random.seed(7)
# supplier -> (supply type, main wood type, price LKR/kg)
SUPPLIERS = {
    "Rajapaksha Timber": ("Long Distance", "Gliricidia", 15.0),
    "Anuradhapura Biomass": ("Long Distance", "Gliricidia", 15.5),
    "Kurunegala Wood Traders": ("Long Distance", "Mango", 14.5),
    "Polonnaruwa Fuelwood": ("Long Distance", "Gliricidia", 15.0),
    "Matale Smallholders": ("Short Distance", "Gliricidia", 14.0),
    "Dambulla Suppliers": ("Short Distance", "Mango", 13.5),
    "Nalanda Firewood": ("Short Distance", "Gliricidia", 14.0),
    "Own Plantation - Div A": ("Own", "Own", 12.0),
    "Own Plantation - Div B": ("Own", "Own", 12.0),
}
PROVINCES = ["CP", "NP", "WP", "SP", "NW", "NC", "UVA"]
VEHICLES = [f"{random.choice(PROVINCES)} {a}{b} {random.randint(1000, 9999)}"
            for a, b in zip("KLGPRTDBHNMC", "AYDREGKTSPLW")]
SEASON = {3: 1.0, 4: 1.15, 5: 1.05, 6: 0.8, 7: 0.9, 8: 1.1, 9: 0.95, 10: 0.85, 11: 1.0, 12: 0.9}


def main():
    path = Path(config.SQLITE_PATH)
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript((Path(__file__).parent / "schema.sql").read_text())
    today = date.today()
    day = date(today.year, 3, 1) if today >= date(today.year, 3, 1) else today - timedelta(days=270)
    n, balance = 0, config.OPENING_STOCK_KG.get(today.year, 0)
    while day <= today:
        factor = SEASON.get(day.month, 1.0)
        loads = 0 if day.weekday() == 6 else max(1, round(random.gauss(4, 1) * factor))
        for _ in range(loads):
            n += 1
            supplier = random.choice(list(SUPPLIERS))
            supply, wood, price = SUPPLIERS[supplier]
            if wood != "Own" and random.random() < 0.25:
                wood = "Mango" if wood == "Gliricidia" else "Gliricidia"
            t = datetime.combine(day, datetime.min.time()) + timedelta(hours=random.randint(6, 17),
                                                                      minutes=random.randint(0, 59))
            moisture = round(min(max(random.gauss(19 + 4 * (day.month in (5, 6, 10, 11)), 3), 10), 35), 2)
            net = round(random.uniform(1800, 3000) * (1 - max(moisture - 20, 0) / 100))
            amount = round(net * price)
            # older loads are paid (about 2-4 weeks later), recent ones still pending
            age = (today - day).days
            paid, pay_date = 0, None
            if age > 21 or (age > 10 and random.random() < 0.5):
                if random.random() < 0.93:
                    paid = amount if random.random() < 0.9 else round(amount * 0.5)
                    pay_date = (day + timedelta(days=random.randint(10, min(age, 30)))).isoformat()
            status = "CANCELLED" if random.random() < 0.015 else "COMPLETED"
            balance += net if status == "COMPLETED" else 0
            con.execute("INSERT INTO firewood_purchases VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
                f"FW{day:%y%m%d}-{n:05d}", t.strftime("%Y-%m-%d %H:%M:%S"), random.choice(VEHICLES), supplier,
                wood, supply, net, moisture, amount, paid, pay_date, status))
        if day < today or datetime.now().hour >= 18:
            # the plant burns ~7.7 t/day, less when the yard stock is running low
            used = round(random.gauss(7700, 700) if balance > 40000 else random.gauss(6200, 500))
            balance -= used
            con.execute("INSERT INTO firewood_consumption VALUES (?,?)", (day.isoformat(), used))
        day += timedelta(days=1)
    con.commit()
    print(f"Created {path} with {n} purchase tickets")


if __name__ == "__main__":
    main()
