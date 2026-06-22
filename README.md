# Notion + Slack Knowledge Assistant

# Notion + Slack Knowledge Assistant

> Stop digging through scattered docs. Ask a question and get one cited answer,
> pulled live from your Notion workspace and Slack history.

Company knowledge lives in too many places — half in Notion, half buried in old
Slack threads. This assistant searches both in real time and synthesizes a single
answer with citations, so people can trust where each fact came from. It connects
directly to live Notion and Slack data through the Model Context Protocol (MCP),
with a full OAuth flow and automatic token refresh so access never breaks
mid-session.

**Stack:** Python · Streamlit · Anthropic API (Claude) · MCP · OAuth 2.0

 ![Incident triage interface](images/slack_rag_img.png)

## Why This Exist

Company knowledge is scattered across Notion and Slack and nobody can find anything. The project exists so people can just ask a question instead of digging

## How It Works

```
User question → Claude (claude-sonnet-4) → MCP → Notion + Slack → Answer
```

Claude uses remote MCP servers to search your Notion pages and Slack messages in real time, then synthesizes a cited answer.

## Requirements

- Python 3.9+
- Anthropic API key with credits
- Notion workspace (with OAuth app set up)
- Slack workspace (with a user OAuth token)

## Setup

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd notion-slack-mcp-assistant

python -m venv venv
venv/bin/pip install anthropic streamlit python-dotenv requests
```

### 2. Create your `.env` file

```bash
cp .env.example .env
```

Fill in:

```
ANTHROPIC_API_KEY=sk-ant-...
SLACK_USER_TOKEN=xoxp-...
```

### 3. Get your Slack user token

1. Go to [api.slack.com/apps](https://api.slack.com/apps) → Create New App
2. Under **OAuth & Permissions** → add scopes under **User Token Scopes** (e.g. `search:read`, `channels:read`, `users:read`)
3. Install app to workspace
4. Copy the **User OAuth Token** (`xoxp-...`)

### 4. Authorize Notion (one-time OAuth setup)

The Notion MCP server requires OAuth 2.0 — not a simple API key. Run the setup script once:

```bash
venv/bin/python setup_notion_oauth.py
```

This will:
- Register an OAuth client with Notion automatically
- Open your browser to authorize access
- Save `NOTION_ACCESS_TOKEN`, `NOTION_REFRESH_TOKEN`, and `NOTION_CLIENT_ID` to your `.env`

> **Note:** Notion access tokens expire every hour. The app includes a `refresh_notion_token()` function that exchanges the refresh token for a new one automatically.

### 5. Run the app

```bash
venv/bin/streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

## Project Structure

```
├── app.py                  # Streamlit chat UI
├── claude_mcp.py           # Claude API + MCP integration
├── config.py               # Alternative confidence-rated system prompt
├── setup_notion_oauth.py   # One-time Notion OAuth PKCE setup script
├── .env.example            # Template for environment variables
└── .gitignore
```

## Key Technical Notes

- Uses `client.beta.messages.create()` with `betas=["mcp-client-2025-04-04"]` — required for MCP server support
- Notion's `ntn_...` internal integration token does **not** work with `mcp.notion.com` — OAuth is required
- Slack MCP requires user tokens (`xoxp-...`), not bot tokens (`xoxb-...`)
- MCP servers are rebuilt on each request so refreshed tokens are always used

## Environment Variables

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Anthropic API key |
| `SLACK_USER_TOKEN` | Slack user OAuth token (`xoxp-...`) |
| `NOTION_ACCESS_TOKEN` | Set automatically by `setup_notion_oauth.py` |
| `NOTION_REFRESH_TOKEN` | Set automatically by `setup_notion_oauth.py` |
| `NOTION_CLIENT_ID` | Set automatically by `setup_notion_oauth.py` |
