"""
11_create_gateway.py
Creates the ReturnsRefundsGateway using AgentCore Gateway API.
Loads Cognito config and IAM role config, saves gateway ID and URL
to gateway_config.json.
"""

import json
import time
import uuid
import boto3
from botocore.exceptions import ClientError

REGION       = "us-west-2"
GATEWAY_NAME = "ReturnsRefundsGateway"
CONFIG_FILE  = "gateway_config.json"
MAX_WAIT     = 120   # seconds to wait for READY status
POLL_INTERVAL = 10


def load_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def wait_for_ready(client, gateway_id: str) -> dict:
    """Poll until gateway status is READY or FAILED."""
    print(f"  Waiting for gateway to become READY (max {MAX_WAIT}s)...")
    start = time.time()
    while time.time() - start < MAX_WAIT:
        resp   = client.get_gateway(gatewayIdentifier=gateway_id)
        status = resp.get("status", "UNKNOWN")
        print(f"    status: {status}")
        if status == "READY":
            return resp
        if status == "FAILED":
            reasons = resp.get("statusReasons", [])
            raise RuntimeError(f"Gateway creation failed: {reasons}")
        time.sleep(POLL_INTERVAL)
    raise TimeoutError(f"Gateway {gateway_id} did not reach READY within {MAX_WAIT}s")


def main():
    cognito = load_json("cognito_config.json")
    role    = load_json("gateway_role_config.json")

    print(f"Gateway name   : {GATEWAY_NAME}")
    print(f"Region         : {REGION}")
    print(f"Role ARN       : {role['role_arn']}")
    print(f"Discovery URL  : {cognito['discovery_url']}")
    print(f"Client ID      : {cognito['client_id']}")

    client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    # ── Create gateway ────────────────────────────────────────────────────────
    print(f"\nCreating gateway: {GATEWAY_NAME}")
    try:
        resp = client.create_gateway(
            name=GATEWAY_NAME,
            description="MCP gateway for the Returns and Refunds agent",
            clientToken=uuid.uuid4().hex + "x",  # min 33 chars
            roleArn=role["role_arn"],
            protocolType="MCP",
            protocolConfiguration={
                "mcp": {
                    "searchType": "SEMANTIC",
                }
            },
            authorizerType="CUSTOM_JWT",
            authorizerConfiguration={
                "customJWTAuthorizer": {
                    "discoveryUrl": cognito["discovery_url"],
                    "allowedClients": [cognito["client_id"]],
                }
            },
        )
    except ClientError as e:
        # If already exists, look it up by name
        if e.response["Error"]["Code"] in ("ConflictException", "ValidationException"):
            print(f"  Gateway may already exist — searching by name...")
            gateways = client.list_gateways().get("items", [])
            existing = next((g for g in gateways if g.get("name") == GATEWAY_NAME), None)
            if existing:
                gateway_id  = existing["gatewayId"]
                gateway_arn = existing["gatewayArn"]
                gateway_url = existing.get("gatewayUrl", "")
                print(f"  Reusing existing gateway: {gateway_id}")
            else:
                raise
        else:
            raise
    else:
        gateway_id  = resp["gatewayId"]
        gateway_arn = resp["gatewayArn"]
        gateway_url = resp.get("gatewayUrl", "")
        print(f"  Gateway ID  : {gateway_id}")
        print(f"  Gateway ARN : {gateway_arn}")

    # ── Wait for READY ────────────────────────────────────────────────────────
    final = wait_for_ready(client, gateway_id)
    gateway_url = final.get("gatewayUrl", gateway_url)
    print(f"  Gateway URL : {gateway_url}")

    # ── Save config ───────────────────────────────────────────────────────────
    config = {
        "gateway_id":  gateway_id,
        "gateway_arn": gateway_arn,
        "gateway_url": gateway_url,
        "gateway_name": GATEWAY_NAME,
        "region":      REGION,
        "role_arn":    role["role_arn"],
    }

    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'─' * 55}")
    print("Gateway setup complete")
    print(f"{'─' * 55}")
    print(f"  gateway_id  : {gateway_id}")
    print(f"  gateway_url : {gateway_url}")
    print(f"\nConfig saved to {CONFIG_FILE}")


if __name__ == "__main__":
    main()
