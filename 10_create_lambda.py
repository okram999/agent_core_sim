"""
10_create_lambda.py
Creates the OrderLookupFunction Lambda and saves ARN + tool schema
to lambda_config.json.
"""

import io
import json
import time
import zipfile
import boto3
from botocore.exceptions import ClientError

REGION        = "us-west-2"
FUNCTION_NAME = "OrderLookupFunction"
ROLE_NAME     = "OrderLookupLambdaRole"
CONFIG_FILE   = "lambda_config.json"

# ── Lambda function source code ───────────────────────────────────────────────
LAMBDA_CODE = '''
import json

ORDERS = {
    "ORD-001": {
        "order_id":      "ORD-001",
        "product_name":  "Laptop Pro 15",
        "purchase_date": "2026-03-20",
        "amount":        1299.99,
        "category":      "electronics",
        "condition":     "defective",
        "return_eligible": True,
        "return_reason": "Within 30-day electronics return window",
    },
    "ORD-002": {
        "order_id":      "ORD-002",
        "product_name":  "Smartphone X12",
        "purchase_date": "2025-11-01",
        "amount":        799.99,
        "category":      "electronics",
        "condition":     "good",
        "return_eligible": False,
        "return_reason": "Return window of 30 days has expired",
    },
    "ORD-003": {
        "order_id":      "ORD-003",
        "product_name":  "Tablet Ultra",
        "purchase_date": "2026-03-28",
        "amount":        549.99,
        "category":      "electronics",
        "condition":     "defective",
        "return_eligible": True,
        "return_reason": "Defective item — eligible for full refund",
    },
}


def lambda_handler(event, context):
    # Support both direct invocation and MCP tool call payload
    order_id = (
        event.get("order_id")
        or event.get("parameters", {}).get("order_id")
        or event.get("inputText", "")
    )

    if not order_id:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": "order_id is required"}),
        }

    order_id = order_id.strip().upper()
    order    = ORDERS.get(order_id)

    if not order:
        return {
            "statusCode": 404,
            "body": json.dumps({
                "error": f"Order {order_id} not found",
                "available_orders": list(ORDERS.keys()),
            }),
        }

    return {
        "statusCode": 200,
        "body": json.dumps(order),
    }
'''


def make_zip(code: str) -> bytes:
    """Package the Lambda source into an in-memory zip."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("lambda_function.py", code)
    return buf.getvalue()


def get_account_id() -> str:
    return boto3.client("sts").get_caller_identity()["Account"]


def ensure_lambda_role(iam, account_id: str) -> str:
    """Create (or reuse) an IAM execution role for the Lambda."""
    trust = json.dumps({
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Principal": {"Service": "lambda.amazonaws.com"},
            "Action": "sts:AssumeRole",
        }],
    })

    try:
        resp = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=trust,
            Description="Execution role for OrderLookupFunction",
        )
        role_arn = resp["Role"]["Arn"]
        print(f"  Created role: {role_arn}")

        # Attach basic Lambda execution policy
        iam.attach_role_policy(
            RoleName=ROLE_NAME,
            PolicyArn="arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole",
        )
        print("  Attached AWSLambdaBasicExecutionRole")

        # IAM propagation delay
        print("  Waiting 10s for IAM propagation...")
        time.sleep(10)

    except ClientError as e:
        if e.response["Error"]["Code"] == "EntityAlreadyExists":
            role_arn = iam.get_role(RoleName=ROLE_NAME)["Role"]["Arn"]
            print(f"  Reusing existing role: {role_arn}")
        else:
            raise

    return role_arn


def main():
    account_id = get_account_id()
    iam        = boto3.client("iam")
    lam        = boto3.client("lambda", region_name=REGION)

    print(f"Account : {account_id}")
    print(f"Region  : {REGION}")

    # ── IAM role ──────────────────────────────────────────────────────────────
    print(f"\nEnsuring Lambda execution role: {ROLE_NAME}")
    role_arn = ensure_lambda_role(iam, account_id)

    # ── Create / update Lambda ────────────────────────────────────────────────
    zip_bytes = make_zip(LAMBDA_CODE)

    print(f"\nDeploying Lambda: {FUNCTION_NAME}")
    try:
        resp = lam.create_function(
            FunctionName=FUNCTION_NAME,
            Runtime="python3.12",
            Role=role_arn,
            Handler="lambda_function.lambda_handler",
            Code={"ZipFile": zip_bytes},
            Description="Returns order details for a given order ID",
            Timeout=10,
            MemorySize=128,
        )
        lambda_arn = resp["FunctionArn"]
        print(f"  Created: {lambda_arn}")

    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceConflictException":
            print("  Function exists — updating code")
            lam.update_function_code(
                FunctionName=FUNCTION_NAME,
                ZipFile=zip_bytes,
            )
            lambda_arn = lam.get_function(
                FunctionName=FUNCTION_NAME
            )["Configuration"]["FunctionArn"]
            print(f"  Updated: {lambda_arn}")
        else:
            raise

    # ── Tool schema for AgentCore Gateway ─────────────────────────────────────
    tool_schema = {
        "inlinePayload": [
            {
                "name": "lookup_order",
                "description": (
                    "Look up order details by order ID. "
                    "Returns product name, purchase date, amount, "
                    "and return eligibility."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "order_id": {
                            "type": "string",
                            "description": "The order ID to look up (e.g. ORD-001)",
                        }
                    },
                    "required": ["order_id"],
                },
            }
        ]
    }

    # ── Save config ───────────────────────────────────────────────────────────
    config = {
        "lambda_arn":    lambda_arn,
        "function_name": FUNCTION_NAME,
        "role_arn":      role_arn,
        "region":        REGION,
        "tool_schema":   tool_schema,
        "sample_orders": ["ORD-001", "ORD-002", "ORD-003"],
    }

    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'─' * 55}")
    print("Lambda setup complete")
    print(f"{'─' * 55}")
    print(f"  lambda_arn : {lambda_arn}")
    print(f"  tool name  : lookup_order")
    print(f"  orders     : ORD-001 (laptop), ORD-002 (phone), ORD-003 (tablet)")
    print(f"\nConfig saved to {CONFIG_FILE}")


if __name__ == "__main__":
    main()
