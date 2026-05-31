# Office Voice Agent

A conversational office assistant built with [ElevenLabs Conversational AI](https://elevenlabs.io/docs/eleven-agents). Handles questions about office services, pricing, and hours — and can check calendar availability and book appointments — via a web chat widget with voice and text support.

## How It Works

```mermaid
flowchart LR
    User[User\nvoice/text] --> Widget[ElevenLabs Widget]
    Widget --> Agent[ElevenLabs Agent]
    Agent --> KB[Knowledge Base]
    Agent -->|tool call w/ Bearer token| APIGW[API Gateway]
    APIGW -->|validate token| Authorizer[Lambda Authorizer]
    Authorizer -->|allow| APIGW
    APIGW -->|forward| Lambda
    Lambda --> DynamoDB
```

The widget connects directly to ElevenLabs. The agent answers general questions from its knowledge base, and calls out to AWS for appointment-related actions.

## AWS Stack

The SAM template deploys:

- **API Gateway** — REST API with Lambda authorizer protecting all endpoints
- **Lambda Authorizer** — validates Bearer token on every request
- **Secrets Manager** — auto-generates a 48-char API token on first deploy (used by ElevenLabs to authenticate tool calls)
- **DynamoDB** — single table for appointment slots (partition key: date, sort key: time_slot)
- **Lambda functions** — authorizer, check_availability, book_appointment, seed

## Project Structure

```
agent_prompt.txt            — System prompt pushed to the ElevenLabs agent
requirements.txt            — Python dependencies for the scripts
.env.example                — Template for required environment variables

frontend/
  index.html                — Web page with embedded chat widget
  styles.css                — Styling

knowledge/                  — Source docs to upload to ElevenLabs knowledge base
  office_info.md            — Address, hours, contact
  pricing.md                — Rates and fixed fees
  faq.md                    — Common questions
  service_family_law.md
  service_real_estate.md
  service_corporate.md
  service_immigration.md
  service_employment.md

backend/
  template.yaml             — SAM template (API Gateway + Lambda + DynamoDB)
  samconfig.toml            — SAM deploy config (stack name, region)
  functions/
    authorizer.py           — Validates the Bearer token on every request
    availability.py         — Returns open slots for a date
    book_appointment.py     — Books a slot
    seed.py                 — Populates sample booked appointments

scripts/
  create_agent.py           — Creates/updates the agent from agent_prompt.txt
  deploy_knowledge.py       — Uploads knowledge docs to ElevenLabs via API
  configure_tools.py        — Registers server + client tools on the agent
  check_appointments.py     — CLI to inspect bookings in DynamoDB
```

## Prerequisites

- [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html) — on macOS: `brew install aws-sam-cli`
- AWS credentials configured (`aws configure` or `aws sso login`)
- An [ElevenLabs](https://elevenlabs.io) account (free tier works)
- Python 3.12+

## Setup

### 0. Configure ElevenLabs API key

1. Go to [ElevenLabs API Keys](https://elevenlabs.io/app/settings/api-keys) and create a new key
2. Enable these permissions:
   - Endpoints: **ElevenAgents** → Write, **Voices** → Read
   - Administration: **Models** → Access
3. Copy `.env.example` to `.env` and paste your key:

```bash
cp .env.example .env
# Edit .env and fill in ELEVENLABS_API_KEY
```

### 1. Set up Python environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Deploy the backend

First deploy takes ~2 minutes.

```bash
cd backend
sam build
sam deploy --guided
```

Then seed sample data (books a few slots across the next 7 days so availability checks return realistic results):

```bash
aws lambda invoke --function-name <SeedFunctionName from stack outputs> /dev/null
```

### 3. Create your agent

```bash
python scripts/create_agent.py
```

This creates the agent via the ElevenLabs API using the system prompt from `agent_prompt.txt` and saves the agent ID to your `.env` file. It also configures the widget automatically — full variant, language selector, and text input — plus the French and Dutch voice presets, so no manual dashboard setup is needed. (Tools are wired up separately in step 5.)

### 4. Deploy knowledge base

```bash
python scripts/deploy_knowledge.py
```

The script reads credentials from your `.env` file. This uploads all files from `knowledge/` and attaches them to your agent automatically.

### 5. Configure server tools

```bash
python scripts/configure_tools.py
```

This automatically fetches your API Gateway URL and auth token from AWS, then registers three tools on your agent and attaches them:

- `check_availability` (webhook) → POST /availability
- `book_appointment` (webhook) → POST /appointments
- `get_current_date` (client tool) → runs in the browser to resolve relative dates like "tomorrow"; its implementation lives in `frontend/index.html`

### 6. Configure the frontend

The agent ID is saved to `.env` by `create_agent.py`. Set it as the `agent-id` on the widget tag in `frontend/index.html`:

```html
<elevenlabs-convai agent-id="YOUR_AGENT_ID" variant="full"></elevenlabs-convai>
```

### 7. Run locally

```bash
cd frontend
python3 -m http.server 8000
```

Visit http://localhost:8000

### 7b. Or deploy frontend to AWS (optional)

Host the frontend on S3 with CloudFront for a shareable public URL:

```bash
aws s3 mb s3://office-agent-frontend
aws s3 sync frontend/ s3://office-agent-frontend --acl public-read
```

Or use CloudFront for HTTPS — create a distribution pointing to the S3 bucket as origin. The widget only requires a static HTML host, no server-side rendering needed.

### 8. Verify appointments

After testing the agent, check that bookings landed in DynamoDB:

```bash
python scripts/check_appointments.py tomorrow
python scripts/check_appointments.py 2026-06-03
python scripts/check_appointments.py today
```

## Agent System Prompt

See `agent_prompt.txt` — this is pushed to ElevenLabs via the create/update script.

## Making Updates

**Agent prompt or voice config changed:**
```bash
python scripts/create_agent.py
```

**Knowledge files changed:**
```bash
python scripts/deploy_knowledge.py
```

**Backend (Lambda/DynamoDB) changed:**
```bash
cd backend
sam build
sam deploy
```

**Tool endpoints or auth changed:**
```bash
python scripts/configure_tools.py
```

All changes take effect immediately — no restart needed.

## Teardown

To remove everything this project created, delete the ElevenLabs resources first, then the AWS stack.

Run all commands from the **project root** (where `.env` lives) and load your credentials into the shell first:

```bash
set -a; source .env; set +a
```

This exports `ELEVENLABS_API_KEY` and `ELEVENLABS_AGENT_ID` for the commands below. (Note: `source .venv/bin/activate` does NOT load `.env` — it only activates the Python venv. You need the line above.)

### 1. Delete the ElevenLabs agent (and widget)

The widget is part of the agent config, so deleting the agent removes the widget too. Delete it first: knowledge base docs and tools are workspace-level resources that the agent only references, so removing the agent first orphans them and they delete cleanly afterward.

```bash
curl -X DELETE "https://api.elevenlabs.io/v1/convai/agents/$ELEVENLABS_AGENT_ID" \
  -H "xi-api-key: $ELEVENLABS_API_KEY"
```

### 2. Delete the knowledge base documents

Knowledge base docs aren't removed when the agent is deleted. This lists every doc ID and deletes them all (`?force=true` removes a doc even if another agent still references it):

```bash
curl -s "https://api.elevenlabs.io/v1/convai/knowledge-base" \
  -H "xi-api-key: $ELEVENLABS_API_KEY" \
  | python3 -c "import sys,json; [print(d['id']) for d in json.load(sys.stdin)['documents']]" \
  | while read -r id; do
      curl -s -o /dev/null -w "kb $id -> %{http_code}\n" \
        -X DELETE "https://api.elevenlabs.io/v1/convai/knowledge-base/$id?force=true" \
        -H "xi-api-key: $ELEVENLABS_API_KEY"
    done
```

### 3. Delete the server and client tools

Tools are also workspace-level. Re-running `configure_tools.py` creates duplicates, so there may be several — this deletes them all:

```bash
curl -s "https://api.elevenlabs.io/v1/convai/tools" \
  -H "xi-api-key: $ELEVENLABS_API_KEY" \
  | python3 -c "import sys,json; [print(t['id']) for t in json.load(sys.stdin)['tools']]" \
  | while read -r id; do
      curl -s -o /dev/null -w "tool $id -> %{http_code}\n" \
        -X DELETE "https://api.elevenlabs.io/v1/convai/tools/$id?force=true" \
        -H "xi-api-key: $ELEVENLABS_API_KEY"
    done
```

You can also delete the agent, knowledge base docs, and tools from the [ElevenLabs dashboard](https://elevenlabs.io/app/conversational-ai) if you prefer a UI.

### 4. Delete the AWS stack

This removes API Gateway, Lambda functions, the authorizer, the DynamoDB table, and the auto-generated Secrets Manager token:

```bash
cd backend
sam delete
```

`sam delete` reads the stack name (`sample-elevenlabs`) and region from `samconfig.toml`. It prompts for confirmation before removing resources.

### 5. Clean up the frontend (if deployed)

The frontend isn't part of the SAM stack — step 7b deploys it manually to its own S3 bucket, so `sam delete` doesn't touch it. If you hosted it on S3, remove that bucket separately:

```bash
aws s3 rb s3://office-agent-frontend --force
```

If you created a CloudFront distribution, disable and delete it from the CloudFront console.

## Example Usage

![Frontend](images/initialview.png)

Use the widget in the bottom-right corner to chat with the agent. You can type a message or start a call to hear the sample voices in English, French, or Dutch.

![Language Options](images/languages.png)

![Chat conversation](images/text.png)

### Voice Demos

Start a call and talk to the agent in your language. Click to watch sample recordings:

- ▶️ [English — consultation booking](images/englishspeakingexample.mp4)
- ▶️ [French — booking en français](images/frenchexample.mp4)

**Sample questions to try:**

- "What kind of services do you offer?"
- "How much does an initial consultation cost?"
- "Can you help me book a consultation appointment for tomorrow?"
- "Quels sont vos horaires d'ouverture ?"
- "Kan ik een afspraak maken voor volgende week?"

## Note

This is a demo project using DynamoDB as a simple appointment store. In production, the same Lambda functions could connect to a real calendar provider (Outlook/Microsoft Graph, Google Calendar, Calendly API, etc.) instead.

## License

MIT
