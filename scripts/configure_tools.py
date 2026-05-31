"""
Configure server tools on the ElevenLabs agent.

Automatically fetches:
- API Gateway URL from CloudFormation stack outputs
- Bearer token from Secrets Manager

Creates tools via the Tools API, then attaches them to the agent.

Usage:
    python scripts/configure_tools.py
"""

import os
import sys
import boto3
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

API_KEY = os.environ.get("ELEVENLABS_API_KEY")
AGENT_ID = os.environ.get("ELEVENLABS_AGENT_ID", "").strip("'")
BASE_URL = "https://api.elevenlabs.io/v1"
HEADERS = {
    "xi-api-key": API_KEY,
    "Content-Type": "application/json",
}
STACK_NAME = os.environ.get("SAM_STACK_NAME", "sample-elevenlabs")


def check_env():
    if not API_KEY:
        print("Error: ELEVENLABS_API_KEY not set in .env")
        sys.exit(1)
    if not AGENT_ID:
        print("Error: ELEVENLABS_AGENT_ID not set in .env")
        sys.exit(1)


def get_stack_outputs():
    """Get API URL and secret ARN from CloudFormation stack outputs."""
    cfn = boto3.client("cloudformation")
    resp = cfn.describe_stacks(StackName=STACK_NAME)
    outputs = resp["Stacks"][0]["Outputs"]
    return {o["OutputKey"]: o["OutputValue"] for o in outputs}


def get_api_token(secret_arn):
    """Retrieve the bearer token from Secrets Manager."""
    sm = boto3.client("secretsmanager")
    resp = sm.get_secret_value(SecretId=secret_arn)
    return resp["SecretString"]


def create_tool(tool_config):
    """Create a tool in the workspace. Returns tool ID."""
    resp = requests.post(
        f"{BASE_URL}/convai/tools",
        headers=HEADERS,
        json={"tool_config": tool_config},
    )
    if resp.status_code == 422 or resp.status_code == 409:
        # Tool might already exist, try to find it
        print(f"  Tool '{tool_config['name']}' may already exist, searching...")
        return find_tool_by_name(tool_config["name"])
    if not resp.ok:
        print(f"  Error {resp.status_code}: {resp.text}")
    resp.raise_for_status()
    tool = resp.json()
    print(f"  Created tool: {tool_config['name']} -> {tool['id']}")
    return tool["id"]


def find_tool_by_name(name):
    """Find an existing tool by name."""
    resp = requests.get(f"{BASE_URL}/convai/tools", headers=HEADERS)
    resp.raise_for_status()
    for tool in resp.json().get("tools", []):
        if tool.get("tool_config", {}).get("name") == name:
            print(f"  Found existing tool: {name} -> {tool['id']}")
            return tool["id"]
    return None


def get_tool_configs(api_url, token):
    """Build webhook tool configurations."""
    return [
        {
            "type": "webhook",
            "name": "check_availability",
            "description": "Check available appointment slots for a given date. Returns a list of open time slots.",
            "api_schema": {
                "url": f"{api_url}/availability",
                "method": "POST",
                "request_headers": {
                    "Authorization": f"Bearer {token}",
                },
                "request_body_schema": {
                    "type": "object",
                    "properties": {
                        "date": {
                            "type": "string",
                            "description": "The date to check availability for, in YYYY-MM-DD format (e.g. '2026-06-03')",
                        },
                    },
                    "required": ["date"],
                },
            },
        },
        {
            "type": "webhook",
            "name": "book_appointment",
            "description": "Book an appointment slot for a client. Only call after confirming date, time, name spelling, and service with the caller.",
            "api_schema": {
                "url": f"{api_url}/appointments",
                "method": "POST",
                "request_headers": {
                    "Authorization": f"Bearer {token}",
                },
                "request_body_schema": {
                    "type": "object",
                    "properties": {
                        "date": {
                            "type": "string",
                            "description": "Appointment date in YYYY-MM-DD format",
                        },
                        "time_slot": {
                            "type": "string",
                            "description": "Time slot in HH:MM format (e.g. '11:00')",
                        },
                        "client_name": {
                            "type": "string",
                            "description": "Full name of the client, confirmed spelling",
                        },
                        "service": {
                            "type": "string",
                            "description": "Type of service (e.g. 'Family Law consultation')",
                        },
                    },
                    "required": ["date", "time_slot", "client_name", "service"],
                },
            },
        },
        {
            "type": "client",
            "name": "get_current_date",
            "description": "Returns the current date, day of week, and time from the user's browser. Call this whenever you need to resolve relative dates like 'tomorrow' or 'next Monday'.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
            "expects_response": True,
        },
    ]


def attach_tools_to_agent(tool_configs):
    """Attach tools to the agent using full tool configs."""
    resp = requests.patch(
        f"{BASE_URL}/convai/agents/{AGENT_ID}",
        headers=HEADERS,
        json={
            "conversation_config": {
                "agent": {
                    "prompt": {
                        "tools": tool_configs,
                    }
                }
            }
        },
    )
    if not resp.ok:
        print(f"  Error {resp.status_code}: {resp.text}")
    resp.raise_for_status()
    print(f"  Attached {len(tool_configs)} tools to agent {AGENT_ID}")


def main():
    check_env()

    print(f"Fetching stack outputs from '{STACK_NAME}'...")
    outputs = get_stack_outputs()
    api_url = outputs["ApiUrl"]
    secret_arn = outputs["ApiTokenSecretArn"]
    print(f"  API URL: {api_url}")

    print("Fetching bearer token from Secrets Manager...")
    token = get_api_token(secret_arn)
    print("  Token retrieved")

    print("Creating tools...")
    tool_configs = get_tool_configs(api_url, token)
    for config in tool_configs:
        create_tool(config)

    print("Attaching tools to agent...")
    attach_tools_to_agent(tool_configs)

    print("\nDone! Tools configured:")
    print(f"  - check_availability -> {api_url}/availability")
    print(f"  - book_appointment -> {api_url}/appointments")


if __name__ == "__main__":
    main()
