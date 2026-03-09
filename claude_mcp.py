import os
import json
import anthropic
import requests
from dotenv import load_dotenv, set_key

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

ENV_FILE = ".env"


def get_notion_token() -> str:
    """Return a valid Notion access token, refreshing if needed."""
    token = os.environ.get("NOTION_ACCESS_TOKEN")
    if token:
        return token
    raise RuntimeError(
        "NOTION_ACCESS_TOKEN not set. Run: python setup_notion_oauth.py"
    )


def refresh_notion_token() -> str:
    """Exchange refresh token for a new access token and persist it."""
    refresh_token = os.environ.get("NOTION_REFRESH_TOKEN")
    client_id = os.environ.get("NOTION_CLIENT_ID")
    client_secret = os.environ.get("NOTION_CLIENT_SECRET")

    if not refresh_token or not client_id:
        raise RuntimeError("Missing refresh credentials. Re-run setup_notion_oauth.py")

    resp = requests.post(
        "https://mcp.notion.com/token",
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
            **({"client_secret": client_secret} if client_secret else {}),
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    resp.raise_for_status()
    tokens = resp.json()

    new_access = tokens["access_token"]
    os.environ["NOTION_ACCESS_TOKEN"] = new_access
    set_key(ENV_FILE, "NOTION_ACCESS_TOKEN", new_access)

    if "refresh_token" in tokens:
        os.environ["NOTION_REFRESH_TOKEN"] = tokens["refresh_token"]
        set_key(ENV_FILE, "NOTION_REFRESH_TOKEN", tokens["refresh_token"])

    return new_access


def build_mcp_servers() -> list:
    return [
        {
            "type": "url",
            "url": "https://mcp.notion.com/mcp",
            "name": "notion",
            "authorization_token": get_notion_token(),
        },
        {
            "type": "url",
            "url": "https://mcp.slack.com/mcp",
            "name": "slack",
            "authorization_token": os.environ["SLACK_USER_TOKEN"],
        },
    ]

SYSTEM_PROMPT = """You are a helpful internal knowledge assistant for our company.

Your job:
1. Search the company's Notion knowledge base to answer questions
2. Always cite which Notion page your answer comes from (include the page title)
3. If you find relevant context in Slack conversations, reference those too
4. If you cannot find a confident answer, say so clearly and suggest who to ask

Rules:
- Only answer based on information you find in Notion or Slack — never make things up
- If your search returns nothing relevant, say "I couldn't find this in our knowledge base"
- Always include a source reference so the person can verify
- Keep answers concise and actionable"""

def _call_claude(messages: list) -> str:
    """Make the Claude API call and extract text from response."""
    response = client.beta.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=messages,
        mcp_servers=build_mcp_servers(),
        betas=["mcp-client-2025-04-04"],
    )
    return "\n".join(b.text for b in response.content if b.type == "text")


def ask_knowledge_assistant(question: str) -> str:
    """Send a question to Claude with Notion and Slack MCP access."""
    messages = [{"role": "user", "content": question}]
    try:
        return _call_claude(messages)
    except anthropic.BadRequestError as e:
        if "Authentication error" in str(e):
            refresh_notion_token()
            return _call_claude(messages)
        raise


# Test it
if __name__ == "__main__":
    questions = [
        "What's our refund policy?",
        "How do I set up my development environment as a new hire?",
        "What are our API rate limits?",
        "Who do I talk to about expense reimbursements?",
    ]

    for q in questions:
        print(f"\n{'='*60}")
        print(f"Q: {q}")
        print(f"{'='*60}")
        answer = ask_knowledge_assistant(q)
        print(f"A: {answer}")

def ask_with_followup(question: str, conversation_history: list = None) -> str:
    """Support multi-turn conversations with context."""

    if conversation_history is None:
        conversation_history = []

    conversation_history.append({"role": "user", "content": question})

    response = client.beta.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=conversation_history,
        mcp_servers=build_mcp_servers(),
        betas=["mcp-client-2025-04-04"],
    )

    # Append assistant response to history for multi-turn
    assistant_message = {"role": "assistant", "content": response.content}
    conversation_history.append(assistant_message)

    # Extract text
    text_parts = [b.text for b in response.content if b.type == "text"]
    return "\n".join(text_parts), conversation_history

def process_mcp_response(response) -> dict:
    """Parse a Claude response that may contain MCP tool usage."""

    result = {
        "answer": "",
        "tools_used": [],
        "sources": []
    }

    for block in response.content:
        if block.type == "text":
            result["answer"] += block.text
        elif block.type == "mcp_tool_use":
            result["tools_used"].append({
                "tool": block.name,
                "input": block.input
            })
        elif block.type == "mcp_tool_result":
            # Tool results contain the data from Notion/Slack
            if block.content:
                for item in block.content:
                    if hasattr(item, 'text'):
                        try:
                            parsed = json.loads(item.text)
                            result["sources"].append(parsed)
                        except json.JSONDecodeError:
                            result["sources"].append(item.text)

    return result

def format_answer_with_sources(raw_response: dict) -> str:
    """Format the response with clean source citations."""
    
    answer = raw_response["answer"]
    
    # Add a governance footer
    footer = "\n\n---\n_This answer was generated by AI from internal docs. " \
             "Always verify critical information with the source page._"
    
    return answer + footer

def ask_with_retry(question: str, max_retries: int = 2) -> str:
    """Handle MCP connection issues gracefully."""
    
    for attempt in range(max_retries + 1):
        try:
            return ask_knowledge_assistant(question)
        except anthropic.APIError as e:
            print(f"APIError on attempt {attempt + 1}: {e}")
            if attempt < max_retries:
                continue
            return f"Error: {e}"