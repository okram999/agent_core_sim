"""
12_add_lambda_to_gateway.py
Registers OrderLookupFunction as a Lambda target on the ReturnsRefundsGateway.
Target name: OrderLookup
"""

import json
import time
import uuid
import boto3
from botocore.exceptions import ClientError

REGION      = "us-west-2"
TARGET_NAME = "OrderLookup"
MAX_WAIT    = 120
POLL_INTERVAL = 10


def load_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def wait_for_target_ready(client, gateway_id: str, target_id: str) -> dict:
    """Poll until target status is READY or FAILED."""
    print(f"  Waiting for target to become READY (max {MAX_WAIT}s)...")
    start = time.time()
    while time.time() - start < MAX_WAIT:
        resp   = client.get_gateway_target(
            gatewayIdentifier=gateway_id,
            targetId=target_id,
        )
        status = resp.get("status", "UNKNOWN")
        print(f"    status: {status}")
        if status == "READY":
            return resp
        if status == "FAILED":
            reasons = resp.get("statusReasons", [])
            raise RuntimeError(f"Target creation failed: {reasons}")
        time.sleep(POLL_INTERVAL)
    raise TimeoutError(f"Target {target_id} did not reach READY within {MAX_WAIT}s")


def main():
    gw_cfg     = load_json("gateway_config.json")
    lambda_cfg = load_json("lambda_config.json")

    gateway_id  = gw_cfg["gateway_id"]
    lambda_arn  = lambda_cfg["lambda_arn"]
    tool_schema = lambda_cfg["tool_schema"]   # {inlinePayload: [...]}

    print(f"Gateway ID  : {gateway_id}")
    print(f"Lambda ARN  : {lambda_arn}")
    print(f"Target name : {TARGET_NAME}")

    client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    # ── Build inline tool schema in the format the API expects ───────────────
    # tool_schema["inlinePayload"] is a list of tool defs from lambda_config.json
    inline_tools = tool_schema["inlinePayload"]

    # ── Create gateway target ─────────────────────────────────────────────────
    print(f"\nRegistering Lambda target: {TARGET_NAME}")
    try:
        resp = client.create_gateway_target(
            gatewayIdentifier=gateway_id,
            name=TARGET_NAME,
            description="Looks up order details by order ID",
            clientToken=uuid.uuid4().hex + "x",   # min 33 chars
            targetConfiguration={
                "mcp": {
                    "lambda": {
                        "lambdaArn": lambda_arn,
                        "toolSchema": {
                            "inlinePayload": inline_tools,
                        },
                    }
                }
            },
            credentialProviderConfigurations=[
                {
                    "credentialProviderType": "GATEWAY_IAM_ROLE",
                }
            ],
        )
        target_id = resp["targetId"]
        print(f"  Target ID : {target_id}")

    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code in ("ConflictException",):
            print(f"  Target may already exist — searching...")
            targets = client.list_gateway_targets(
                gatewayIdentifier=gateway_id
            ).get("items", [])
            existing = next((t for t in targets if t.get("name") == TARGET_NAME), None)
            if existing:
                target_id = existing["targetId"]
                print(f"  Reusing existing target: {target_id}")
            else:
                raise
        else:
            raise

    # ── Wait for READY ────────────────────────────────────────────────────────
    wait_for_target_ready(client, gateway_id, target_id)

    # ── Update gateway_config.json with target info ───────────────────────────
    gw_cfg["target_id"]   = target_id
    gw_cfg["target_name"] = TARGET_NAME
    gw_cfg["lambda_arn"]  = lambda_arn

    with open("gateway_config.json", "w") as f:
        json.dump(gw_cfg, f, indent=2)

    print(f"\n{'─' * 55}")
    print("Lambda target registered successfully")
    print(f"{'─' * 55}")
    print(f"  target_id   : {target_id}")
    print(f"  target_name : {TARGET_NAME}")
    print(f"  tool        : lookup_order")
    print(f"\ngateway_config.json updated with target info")


if __name__ == "__main__":
    main()
