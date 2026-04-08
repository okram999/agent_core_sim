"""
09_create_gateway_role.py
Creates an IAM role for the AgentCore Gateway with Lambda invoke permissions.
Saves the role ARN to gateway_role_config.json.
"""

import json
import boto3
from botocore.exceptions import ClientError

REGION      = "us-west-2"
ROLE_NAME   = "returns-agent-gateway-role"
CONFIG_FILE = "gateway_role_config.json"


def get_account_id() -> str:
    return boto3.client("sts").get_caller_identity()["Account"]


def main():
    iam    = boto3.client("iam")
    account_id = get_account_id()
    print(f"Account : {account_id}")
    print(f"Region  : {REGION}")

    # ── 1. Trust policy — allows bedrock-agentcore to assume this role ────────
    trust_policy = json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {
                    "Service": "bedrock-agentcore.amazonaws.com"
                },
                "Action": "sts:AssumeRole",
            }
        ],
    })

    # ── 2. Create the IAM role ────────────────────────────────────────────────
    print(f"\nCreating IAM role: {ROLE_NAME}")
    try:
        role_resp = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=trust_policy,
            Description="IAM role for AgentCore Gateway - grants Lambda invoke access",
        )
        role_arn = role_resp["Role"]["Arn"]
        print(f"  Role ARN: {role_arn}")
    except ClientError as e:
        if e.response["Error"]["Code"] == "EntityAlreadyExists":
            print(f"  Role already exists — fetching ARN")
            role_arn = iam.get_role(RoleName=ROLE_NAME)["Role"]["Arn"]
            print(f"  Role ARN: {role_arn}")
        else:
            raise

    # ── 3. Inline policy — Lambda invoke permissions ──────────────────────────
    lambda_policy = json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "lambda:InvokeFunction",
                    "lambda:InvokeAsync",
                ],
                "Resource": f"arn:aws:lambda:{REGION}:{account_id}:function:*",
            }
        ],
    })

    print("\nAttaching Lambda invoke policy")
    iam.put_role_policy(
        RoleName=ROLE_NAME,
        PolicyName="GatewayLambdaInvokePolicy",
        PolicyDocument=lambda_policy,
    )
    print("  Policy: GatewayLambdaInvokePolicy attached")

    # ── 4. Save config ────────────────────────────────────────────────────────
    config = {
        "role_arn":    role_arn,
        "role_name":   ROLE_NAME,
        "account_id":  account_id,
        "region":      REGION,
    }

    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'─' * 50}")
    print("Gateway role setup complete")
    print(f"{'─' * 50}")
    print(f"  role_arn  : {role_arn}")
    print(f"  role_name : {ROLE_NAME}")
    print(f"\nConfig saved to {CONFIG_FILE}")


if __name__ == "__main__":
    main()
