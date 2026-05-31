"""Seed DynamoDB appointments table with sample data for testing."""

import os
import boto3
from datetime import datetime, timedelta

dynamodb = boto3.resource("dynamodb")
appointments_table = dynamodb.Table(os.environ["APPOINTMENTS_TABLE"])


def handler(event, context):
    """Populate some booked slots so the availability check has realistic data."""
    today = datetime.now()
    booked_slots = []

    for day_offset in range(1, 8):
        date = today + timedelta(days=day_offset)
        if date.weekday() == 6:  # Skip Sunday
            continue
        date_str = date.strftime("%Y-%m-%d")

        # Book 2-3 slots per day to simulate existing appointments
        slots_to_book = ["10:00", "14:00", "16:00"] if date.weekday() < 5 else ["10:00"]
        for slot in slots_to_book:
            appointments_table.put_item(
                Item={
                    "date": date_str,
                    "time_slot": slot,
                    "client_name": "Existing Client",
                    "service": "Consultation",
                    "booked_at": datetime.utcnow().isoformat(),
                }
            )
            booked_slots.append(f"{date_str} {slot}")

    return {
        "statusCode": 200,
        "body": {
            "message": "Sample appointments seeded",
            "appointments_booked": booked_slots,
        },
    }
