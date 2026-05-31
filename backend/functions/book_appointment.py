"""Book an appointment slot."""

import json
import os
import boto3
from datetime import datetime

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["APPOINTMENTS_TABLE"])


def handler(event, context):
    body = json.loads(event.get("body", "{}"))
    date = body.get("date")
    time_slot = body.get("time_slot")
    client_name = body.get("client_name", "Unknown")
    service = body.get("service", "General consultation")

    if not date or not time_slot:
        return response(400, {"error": "date and time_slot are required"})

    # Check if slot is already booked
    existing = table.get_item(Key={"date": date, "time_slot": time_slot})
    if "Item" in existing:
        return response(409, {"error": f"Slot {time_slot} on {date} is already booked"})

    # Book the slot
    table.put_item(
        Item={
            "date": date,
            "time_slot": time_slot,
            "client_name": client_name,
            "service": service,
            "booked_at": datetime.utcnow().isoformat(),
        }
    )

    return response(200, {
        "message": f"Appointment booked for {client_name} on {date} at {time_slot}",
        "date": date,
        "time_slot": time_slot,
        "service": service,
    })


def response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }
