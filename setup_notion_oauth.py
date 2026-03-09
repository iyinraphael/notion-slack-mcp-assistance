# setup_notion_oauth.py
# Run this ONCE to authorize Notion and save tokens to .env
# Usage: python setup_notion_oauth.py

import secrets
import hashlib
import base64
import webbrowser
import json
import re
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlencode, urlparse, parse_qs, urljoin

import requests
from dotenv import set_key, dotenv_values

REDIRECT_URI = "http://localhost:8080/callback"
ENV_FILE = ".env"


# ── PKCE ──────────────────────────────────────────────────────────────────────

def generate_pkce_pair():
    code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).decode().rstrip("=")
    return code_verifier, code_challenge


# ── OAuth discovery ───────────────────────────────────────────────────────────

def discover_oauth_metadata():
    print("Discovering Notion OAuth endpoints...")
    pr = requests.get("https://mcp.notion.com/.well-known/oauth-protected-resource")
    pr.raise_for_status()
    auth_server_url = pr.json()["authorization_servers"][0]

    meta = requests.get(f"{auth_server_url}/.well-known/oauth-authorization-server")
    meta.raise_for_status()
    return meta.json()


# ── Dynamic client registration ───────────────────────────────────────────────

def register_client(metadata):
    print("Registering OAuth client...")
    reg_endpoint = metadata.get("registration_endpoint")
    if not reg_endpoint:
        raise RuntimeError("Notion MCP does not expose a registration endpoint.")

    resp = requests.post(reg_endpoint, json={
        "client_name": "Internal Knowledge Assistant",
        "redirect_uris": [REDIRECT_URI],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    })
    resp.raise_for_status()
    creds = resp.json()
    return creds["client_id"], creds.get("client_secret")


# ── Local callback server ─────────────────────────────────────────────────────

class CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        self.server.callback_params = params
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"<h2>Authorization complete. You can close this tab.</h2>")

    def log_message(self, *args):
        pass  # suppress access logs


def wait_for_callback():
    server = HTTPServer(("localhost", 8080), CallbackHandler)
    server.callback_params = None
    print("Waiting for Notion authorization (browser should open automatically)...")
    server.handle_request()
    return server.callback_params


# ── Token exchange ────────────────────────────────────────────────────────────

def exchange_code(code, code_verifier, metadata, client_id, client_secret):
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "code_verifier": code_verifier,
    }
    if client_secret:
        data["client_secret"] = client_secret

    resp = requests.post(
        metadata["token_endpoint"],
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    resp.raise_for_status()
    return resp.json()


# ── Save to .env ──────────────────────────────────────────────────────────────

def save_tokens(access_token, refresh_token, client_id, client_secret):
    set_key(ENV_FILE, "NOTION_ACCESS_TOKEN", access_token)
    if refresh_token:
        set_key(ENV_FILE, "NOTION_REFRESH_TOKEN", refresh_token)
    set_key(ENV_FILE, "NOTION_CLIENT_ID", client_id)
    if client_secret:
        set_key(ENV_FILE, "NOTION_CLIENT_SECRET", client_secret)
    print("Tokens saved to .env")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    metadata = discover_oauth_metadata()
    client_id, client_secret = register_client(metadata)

    code_verifier, code_challenge = generate_pkce_pair()
    state = secrets.token_hex(16)

    auth_url = metadata["authorization_endpoint"] + "?" + urlencode({
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    })

    print(f"\nOpening browser for Notion authorization...")
    print(f"If it doesn't open, visit:\n  {auth_url}\n")
    webbrowser.open(auth_url)

    params = wait_for_callback()

    if params.get("error"):
        raise RuntimeError(f"Auth error: {params['error'][0]}")
    if params.get("state", [None])[0] != state:
        raise RuntimeError("State mismatch — possible CSRF.")

    code = params["code"][0]
    tokens = exchange_code(code, code_verifier, metadata, client_id, client_secret)

    save_tokens(
        tokens["access_token"],
        tokens.get("refresh_token"),
        client_id,
        client_secret,
    )

    print("\nSetup complete!")
    print(f"  access_token : {tokens['access_token'][:20]}...")
    print(f"  expires_in   : {tokens.get('expires_in')} seconds")
    print(f"  refresh_token: {'yes' if tokens.get('refresh_token') else 'no'}")
    print("\nYou can now run: streamlit run app.py")


if __name__ == "__main__":
    main()
