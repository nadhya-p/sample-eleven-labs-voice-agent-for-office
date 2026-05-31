"""
Deploy knowledge base documents to ElevenLabs agent via API.

Usage:
    export ELEVENLABS_API_KEY="your-api-key"
    export ELEVENLABS_AGENT_ID="your-agent-id"
    python scripts/deploy_knowledge.py

This script:
1. Uploads all markdown files from knowledge/ directory
2. Attaches them to the configured agent
"""

import os
import sys
import requests
from pathlib import Path
from dotenv import load_dotenv

# Load .env file if present
load_dotenv(Path(__file__).parent.parent / ".env")

API_KEY = os.environ.get("ELEVENLABS_API_KEY")
AGENT_ID = os.environ.get("ELEVENLABS_AGENT_ID")
BASE_URL = "https://api.elevenlabs.io/v1"
KNOWLEDGE_DIR = Path(__file__).parent.parent / "knowledge"
HEADERS = {"xi-api-key": API_KEY}


def check_env():
    if not API_KEY:
        print("Error: ELEVENLABS_API_KEY not set")
        sys.exit(1)
    if not AGENT_ID:
        print("Error: ELEVENLABS_AGENT_ID not set")
        sys.exit(1)


def upload_file(filepath):
    """Upload a file to the knowledge base. Returns (doc_id, doc_name)."""
    name = filepath.stem.replace("_", " ").title()
    with open(filepath, "rb") as f:
        resp = requests.post(
            f"{BASE_URL}/convai/knowledge-base/file",
            headers=HEADERS,
            files={"file": (filepath.name, f, "text/markdown")},
            data={"name": name},
        )
    if not resp.ok:
        print(f"Error {resp.status_code}: {resp.text}")
    resp.raise_for_status()
    doc = resp.json()
    print(f"  Uploaded: {filepath.name} -> {doc['id']}")
    return doc["id"], name


def attach_docs_to_agent(doc_ids, doc_names):
    """Update the agent to use the uploaded knowledge base documents."""
    knowledge_base = [
        {"type": "file", "name": name, "id": doc_id}
        for doc_id, name in zip(doc_ids, doc_names)
    ]
    resp = requests.patch(
        f"{BASE_URL}/convai/agents/{AGENT_ID}",
        headers={**HEADERS, "Content-Type": "application/json"},
        json={
            "conversation_config": {
                "agent": {
                    "prompt": {
                        "knowledge_base": knowledge_base,
                    }
                }
            }
        },
    )
    if not resp.ok:
        print(f"Error {resp.status_code}: {resp.text}")
    resp.raise_for_status()
    print(f"  Attached {len(doc_ids)} docs to agent {AGENT_ID}")


def main():
    check_env()

    knowledge_files = sorted(KNOWLEDGE_DIR.glob("*.md"))
    if not knowledge_files:
        print("No knowledge files found in knowledge/ directory")
        sys.exit(1)

    print(f"Found {len(knowledge_files)} knowledge files:")
    for f in knowledge_files:
        print(f"  - {f.name}")

    print("\nUploading to ElevenLabs...")
    doc_ids = []
    doc_names = []
    for filepath in knowledge_files:
        doc_id, name = upload_file(filepath)
        doc_ids.append(doc_id)
        doc_names.append(name)

    print("\nAttaching to agent...")
    attach_docs_to_agent(doc_ids, doc_names)

    print("\nDone! Knowledge base deployed.")


if __name__ == "__main__":
    main()
