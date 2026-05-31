"""Check available appointment slots for a given date."""

import json
import os
import boto3
from datetime import datetime

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["APPOINTMENTS_TABLE"])

# Office hours: 9:00-18:00, 1-hour slots
ALL_SLOTS = [f"{h:02d}:00" for h in range(9, 18)]


def handler(event, context):
    body = json.loads(event.get("body", "{}"))
    date = body.get("date")  # Expected format: YYYY-MM-DD

    if not date:
        return response(400, {"error": "date is required (YYYY-MM-DD)"})

    # Validate date format
    try:
        parsed = datetime.strptime(date, "%Y-%m-%d")
        if parsed.weekday() == 6:  # Sunday
            return response(200, {"date": date, "available_slots": []})
    except ValueError:
        return response(400, {"error": "Invalid date format. Use YYYY-MM-DD"})

    # Get booked slots for this date
    result = table.query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key("date").eq(date)
    )
    booked = {item["time_slot"] for item in result["Items"]}

    # Saturday: only 10:00-14:00
    if parsed.weekday() == 5:
        slots = [s for s in ALL_SLOTS if 10 <= int(s[:2]) < 14]
    else:
        slots = ALL_SLOTS

    available = [s for s in slots if s not in booked]

    return response(200, {"date": date, "available_slots": available})


def response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }
