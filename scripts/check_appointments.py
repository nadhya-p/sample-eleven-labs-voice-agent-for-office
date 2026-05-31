"""
Quick CLI to check appointments for a given date.

Usage:
    python scripts/check_appointments.py 2026-06-03
    python scripts/check_appointments.py today
    python scripts/check_appointments.py tomorrow
"""

import sys
import boto3
from datetime import datetime, timedelta

TABLE_NAME = "office-agent-appointments"


def resolve_date(arg):
    if arg == "today":
        return datetime.now().strftime("%Y-%m-%d")
    elif arg == "tomorrow":
        return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    return arg


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/check_appointments.py <date|today|tomorrow>")
        sys.exit(1)

    date = resolve_date(sys.argv[1])
    print(f"Appointments for {date}:\n")

    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(TABLE_NAME)

    resp = table.query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key("date").eq(date)
    )

    items = resp.get("Items", [])
    if not items:
        print("  (none)")
        return

    for item in sorted(items, key=lambda x: x["time_slot"]):
        print(f"  {item['time_slot']}  {item.get('client_name', '?')}  ({item.get('service', '?')})")


if __name__ == "__main__":
    main()
