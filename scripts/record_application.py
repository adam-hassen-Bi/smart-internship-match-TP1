"""Record an application from the dashboard's "J'ai postulé" button.

The button opens a GitHub issue titled "Postulé : <offer_id>". The workflow
record_application.yml runs this script with the issue title, which appends the
offer to data/tracker/applied.csv (date, offer id, company, title). monitor.py
then counts it. Status updates (interview, refusal...) stay in my private
tracker data/tracker/applications.csv on my Mac.
"""
import csv
import json
import os
import sys
from datetime import date

APPLIED = "data/tracker/applied.csv"
MATCHES = "docs/data/matches.json"
FIELDS = ["date_applied", "offer_id", "company", "title"]


def main():
    title = os.environ.get("ISSUE_TITLE") or " ".join(sys.argv[1:])
    if ":" not in title:
        sys.exit(f"Title not understood: {title!r} (expected 'Postulé : <offer_id>')")
    offer_id = title.split(":", 1)[1].strip()
    offers = {o["id"]: o for o in json.load(open(MATCHES, encoding="utf-8")).get("offers", [])}
    if offer_id not in offers:
        sys.exit(f"Unknown offer id: {offer_id}")
    rows = list(csv.DictReader(open(APPLIED, encoding="utf-8"))) if os.path.exists(APPLIED) else []
    if any(r["offer_id"] == offer_id for r in rows):
        print(f"Already recorded: {offer_id}")
        return
    o = offers[offer_id]
    rows.append({"date_applied": date.today().isoformat(), "offer_id": offer_id,
                 "company": o.get("company") or "", "title": o.get("title") or ""})
    with open(APPLIED, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"Recorded: {o.get('title')} @ {o.get('company')}")


if __name__ == "__main__":
    main()
