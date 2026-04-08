"""
08_create_cognito.py
Sets up Cognito authentication for the AgentCore Gateway.

Creates:
  - Cognito User Pool
  - Domain prefix for OAuth endpoints
  - Resource server with read/write scopes
  - App client (machine-to-machine, client_credentials flow)

Saves credentials to cognito_config.json with exact keys:
  user_pool_id, domain_prefix, client_id, client_secret,
  token_endpoint, discovery_url
"""

import json
import uuid
import boto3

REGION        = "us-west-2"
POOL_NAME     = "returns-agent-pool"
RESOURCE_URI  = "https://returns-agent-gateway"
CONFIG_FILE   = "cognito_config.json"

# Unique domain prefix (Cognito requires globally unique prefix)
DOMAIN_PREFIX = f"returns-agent-{uuid.uuid4().hex[:8]}"


def main():
    client = boto3.client("cognito-idp", region_name=REGION)

    # ── 1. Create User Pool ───────────────────────────────────────────────────
    print(f"Creating Cognito User Pool: {POOL_NAME}")
    pool_resp = client.create_user_pool(
        PoolName=POOL_NAME,
        Policies={
            "PasswordPolicy": {
                "MinimumLength": 8,
                "RequireUppercase": True,
                "RequireLowercase": True,
                "RequireNumbers": True,
                "RequireSymbols": False,
            }
        },
    )
    user_pool_id = pool_resp["UserPool"]["Id"]
    print(f"  User Pool ID: {user_pool_id}")

    # ── 2. Add domain prefix (required for OAuth token endpoint) ──────────────
    print(f"\nAdding domain prefix: {DOMAIN_PREFIX}")
    client.create_user_pool_domain(
        Domain=DOMAIN_PREFIX,
        UserPoolId=user_pool_id,
    )
    print(f"  Domain: {DOMAIN_PREFIX}.auth.{REGION}.amazoncognito.com")

    # ── 3. Create resource server with read/write scopes ──────────────────────
    print(f"\nCreating resource server: {RESOURCE_URI}")
    client.create_resource_server(
        UserPoolId=user_pool_id,
        Identifier=RESOURCE_URI,
        Name="ReturnsAgentGateway",
        Scopes=[
            {"ScopeName": "read",  "ScopeDescription": "Read access to gateway"},
            {"ScopeName": "write", "ScopeDescription": "Write access to gateway"},
        ],
    )
    print("  Scopes: read, write")

    # ── 4. Create app client (machine-to-machine, client_credentials) ─────────
    print("\nCreating app client for machine-to-machine auth")
    app_client_resp = client.create_user_pool_client(
        UserPoolId=user_pool_id,
        ClientName="returns-agent-client",
        GenerateSecret=True,
        AllowedOAuthFlows=["client_credentials"],
        AllowedOAuthScopes=[
            f"{RESOURCE_URI}/read",
            f"{RESOURCE_URI}/write",
        ],
        AllowedOAuthFlowsUserPoolClient=True,
        ExplicitAuthFlows=[],
    )
    app_client    = app_client_resp["UserPoolClient"]
    client_id     = app_client["ClientId"]
    client_secret = app_client["ClientSecret"]
    print(f"  Client ID: {client_id}")

    # ── 5. Build endpoint URLs ────────────────────────────────────────────────
    hosted_ui_base  = f"https://{DOMAIN_PREFIX}.auth.{REGION}.amazoncognito.com"
    token_endpoint  = f"{hosted_ui_base}/oauth2/token"

    # IDP-based discovery URL (required format per task spec)
    discovery_url = (
        f"https://cognito-idp.{REGION}.amazonaws.com/{user_pool_id}"
        f"/.well-known/openid-configuration"
    )

    # ── 6. Save config ────────────────────────────────────────────────────────
    config = {
        "user_pool_id":  user_pool_id,
        "domain_prefix": DOMAIN_PREFIX,
        "client_id":     client_id,
        "client_secret": client_secret,
        "token_endpoint": token_endpoint,
        "discovery_url":  discovery_url,
        "region":         REGION,
        "resource_uri":   RESOURCE_URI,
        "scopes": [
            f"{RESOURCE_URI}/read",
            f"{RESOURCE_URI}/write",
        ],
    }

    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

    # ── Summary ───────────────────────────────────────────────────────────────
    print(f"\n{'─' * 55}")
    print("Cognito setup complete")
    print(f"{'─' * 55}")
    print(f"  user_pool_id   : {user_pool_id}")
    print(f"  domain_prefix  : {DOMAIN_PREFIX}")
    print(f"  client_id      : {client_id}")
    print(f"  token_endpoint : {token_endpoint}")
    print(f"  discovery_url  : {discovery_url}")
    print(f"\nConfig saved to {CONFIG_FILE}")


if __name__ == "__main__":
    main()
