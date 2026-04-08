"""
21_invoke_agent.py
Invokes the deployed AgentCore Runtime agent with OAuth authentication.

Steps:
  1. Load Cognito credentials from cognito_config.json
  2. Get an OAuth token (client_credentials flow)
  3. Invoke the agent via HTTP with bearer token
  4. Display the full response
"""

import json
import urllib.parse
import uuid
import requests

REGION   = "us-west-2"
ACTOR_ID = "user_001"
PROMPT   = "Can you look up my order ORD-001 and help me with a return?"
DP_BASE  = f"https://bedrock-agentcore.{REGION}.amazonaws.com"


def load_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def get_oauth_token(cognito: dict) -> str:
    """Fetch a client_credentials OAuth token from Cognito."""
    print("Getting OAuth token...")
    resp = requests.post(
        cognito["token_endpoint"],
        data={
            "grant_type":    "client_credentials",
            "client_id":     cognito["client_id"],
            "client_secret": cognito["client_secret"],
            "scope":         " ".join(cognito.get("scopes", [])),
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=15,
    )
    resp.raise_for_status()
    token = resp.json()["access_token"]
    print(f"  Token obtained (length: {len(token)} chars)")
    return token


def invoke_agent(agent_arn: str, token: str, payload: dict, session_id: str) -> dict:
    """Invoke the AgentCore Runtime endpoint via HTTP."""
    escaped_arn = urllib.parse.quote(agent_arn, safe="")
    url = f"{DP_BASE}/runtimes/{escaped_arn}/invocations"

    headers = {
        "Content-Type":  "application/json",
        "Accept":        "application/json",
        "Authorization": f"Bearer {token}",
        "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": session_id,
    }

    print(f"Invoking agent...")
    print(f"  URL        : {DP_BASE}/runtimes/<arn>/invocations")
    print(f"  Session ID : {session_id}")
    print(f"  Payload    : {json.dumps(payload)}")

    resp = requests.post(url, json=payload, headers=headers, timeout=120)

    if resp.status_code != 200:
        raise RuntimeError(
            f"Invocation failed (HTTP {resp.status_code}): {resp.text[:500]}"
        )

    # Response may be JSON or plain text
    content_type = resp.headers.get("content-type", "")
    if "application/json" in content_type:
        return resp.json()
    return {"response": resp.text, "status_code": resp.status_code}


def main():
    cognito     = load_json("cognito_config.json")
    runtime_cfg = load_json("runtime_config.json")
    agent_arn   = runtime_cfg["agent_arn"]
    session_id  = f"session_{uuid.uuid4().hex}"   # 45 chars, satisfies min 33

    print("=" * 65)
    print("  AgentCore Runtime — Agent Invocation")
    print("=" * 65)
    print(f"  Agent ARN  : {agent_arn}")
    print(f"  Actor ID   : {ACTOR_ID}")
    print(f"  Prompt     : {PROMPT}")
    print()

    # 1. Get OAuth token
    token = get_oauth_token(cognito)

    # 2. Invoke agent
    payload = {
        "prompt":   PROMPT,
        "actor_id": ACTOR_ID,
    }
    result = invoke_agent(agent_arn, token, payload, session_id)

    # 3. Display response
    print(f"\n{'═' * 65}")
    print("  Agent Response")
    print('═' * 65)

    if isinstance(result, dict):
        response_text = (
            result.get("response")
            or result.get("output")
            or result.get("message")
            or json.dumps(result, indent=2)
        )
    else:
        response_text = str(result)

    print(response_text)
    print(f"\n{'─' * 65}")
    print(f"  Session ID : {session_id}")
    print(f"  Status     : success")


if __name__ == "__main__":
    main()
