"""
Create or update the ElevenLabs agent via API.

Usage:
    python scripts/create_agent.py

If ELEVENLABS_AGENT_ID is set in .env, updates the existing agent.
Otherwise, creates a new one and saves the ID to .env.
"""

import os
import sys
import requests
from pathlib import Path
from dotenv import load_dotenv, set_key

load_dotenv(Path(__file__).parent.parent / ".env")

API_KEY = os.environ.get("ELEVENLABS_API_KEY")
AGENT_ID = os.environ.get("ELEVENLABS_AGENT_ID")
BASE_URL = "https://api.elevenlabs.io/v1"
HEADERS = {
    "xi-api-key": API_KEY,
    "Content-Type": "application/json",
}
PROMPT_FILE = Path(__file__).parent.parent / "agent_prompt.txt"
ENV_FILE = Path(__file__).parent.parent / ".env"


def check_env():
    if not API_KEY:
        print("Error: ELEVENLABS_API_KEY not set in .env")
        sys.exit(1)


def get_agent_config():
    """Build the agent configuration payload."""
    system_prompt = PROMPT_FILE.read_text()
    return {
        "name": "Office Assistant - Brussels Law Firm",
        "conversation_config": {
            "agent": {
                "prompt": {
                    "prompt": system_prompt,
                },
                "first_message": "Hello, welcome to Laurent & Partners. I can also help you in French or Dutch. How can I assist you today?",
                "language": "en",
            },
            "language_presets": {
                "fr": {
                    "first_message": "Bonjour, ici l'assistant du cabinet d'avocats de Bruxelles. Comment puis-je vous aider ?",
                    "overrides": {
                        "tts": {
                            "voice_id": "HDc7042zGcc1SdpT2m1U",
                        },
                    },
                },
                "nl": {
                    "first_message": "Hallo, u spreekt met de assistent van het advocatenkantoor in Brussel. Hoe kan ik u helpen?",
                    "overrides": {
                        "tts": {
                            "voice_id": "wqDY19Brqhu7UCoLadPh",
                        },
                    },
                },
            },
        },
        "platform_settings": {
            # Enable the language override so the widget is allowed to switch
            # languages at runtime. Without this, the widget's GET /widget
            # endpoint returns supported_language_overrides: null and the
            # language picker never renders, regardless of language_selector.
            "overrides": {
                "conversation_config_override": {
                    "agent": {
                        "language": True,
                    },
                },
            },
            "widget": {
                "variant": "full",
                # language_selector turns the picker on; the selectable list is
                # derived from language_presets below (note:
                # supported_language_overrides is read-only on GET and cannot be
                # set here).
                "language_selector": True,
                "text_input_enabled": True,
                "conversation_mode_toggle_enabled": True,
                "language_presets": {
                    "fr": {
                        "first_message": "Bonjour, ici l'assistant du cabinet Laurent & Partners. Comment puis-je vous aider ?",
                        "text_contents": None,
                        "terms_text": None,
                        "terms_html": None,
                        "terms_key": None,
                    },
                    "nl": {
                        "first_message": "Hallo, u spreekt met de assistent van Laurent & Partners. Hoe kan ik u helpen?",
                        "text_contents": None,
                        "terms_text": None,
                        "terms_html": None,
                        "terms_key": None,
                    },
                },
            },
        },
    }


def create_agent():
    """Create a new agent."""
    config = get_agent_config()
    resp = requests.post(
        f"{BASE_URL}/convai/agents/create",
        headers=HEADERS,
        json=config,
    )
    resp.raise_for_status()
    return resp.json()["agent_id"]


def update_agent(agent_id):
    """Update an existing agent."""
    config = get_agent_config()
    resp = requests.patch(
        f"{BASE_URL}/convai/agents/{agent_id}",
        headers=HEADERS,
        json=config,
    )
    if not resp.ok:
        print(f"Error {resp.status_code}: {resp.text}")
    resp.raise_for_status()
    # Check if widget config was applied
    data = resp.json()
    widget = data.get("platform_settings", {}).get("widget", {})
    print(f"  language_selector: {widget.get('language_selector')}")
    print(f"  text_input_enabled: {widget.get('text_input_enabled')}")
    print(f"Agent updated: {agent_id}")


def main():
    check_env()

    if AGENT_ID:
        print(f"Updating existing agent {AGENT_ID}...")
        update_agent(AGENT_ID)
    else:
        print("Creating new agent...")
        agent_id = create_agent()
        print(f"Agent created: {agent_id}")
        set_key(str(ENV_FILE), "ELEVENLABS_AGENT_ID", agent_id)
        print(f"Saved ELEVENLABS_AGENT_ID={agent_id} to .env")

    print("\nNext steps:")
    print("  1. Run: python scripts/deploy_knowledge.py")
    print("  2. Update frontend/index.html with your agent ID")


if __name__ == "__main__":
    main()
