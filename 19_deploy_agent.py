"""
19_deploy_agent.py
Deploys the returns agent to AgentCore Runtime using the agentcore CLI.

Steps:
  1. Load all config files
  2. Run `agentcore configure` with execution role + Cognito auth
  3. Run `agentcore launch` with environment variables
  4. Save agent ARN to runtime_config.json
"""

import json
import os
import subprocess
import sys
import time

REGION        = "us-west-2"
AGENT_NAME    = "returns_refunds_agent"
ENTRYPOINT    = "17_runtime_agent.py"
REQUIREMENTS  = "requirements.txt"
CONFIG_FILE   = "runtime_config.json"


# ── Helpers ───────────────────────────────────────────────────────────────────
def load_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def run(cmd: list[str], label: str) -> subprocess.CompletedProcess:
    """Run a CLI command, stream output, raise on failure."""
    print(f"\n[{label}] Running: {' '.join(cmd)}")
    print("─" * 60)
    result = subprocess.run(cmd, text=True, capture_output=False)
    if result.returncode != 0:
        print(f"\n[{label}] FAILED (exit code {result.returncode})")
        sys.exit(result.returncode)
    return result


def get_agent_arn(agent_name: str) -> str:
    """Retrieve the deployed agent ARN via agentcore status --verbose."""
    result = subprocess.run(
        ["agentcore", "status", "--agent", agent_name, "--verbose"],
        capture_output=True, text=True,
    )
    output = result.stdout + result.stderr

    # Try to parse ARN from JSON output
    try:
        data = json.loads(output)
        return (
            data.get("agentRuntimeArn")
            or data.get("agent", {}).get("agentRuntimeArn")
            or ""
        )
    except json.JSONDecodeError:
        # Fall back to line scan
        for line in output.splitlines():
            if "agentRuntimeArn" in line or "arn:aws:bedrock-agentcore" in line:
                parts = line.split(":")
                # Reconstruct ARN
                for i, p in enumerate(parts):
                    if "arn" in p.lower():
                        return ":".join(parts[i:]).strip().strip('"').strip("'").strip(",")
    return ""


def main():
    # ── Load configs ──────────────────────────────────────────────────────────
    mem_cfg     = load_json("memory_config.json")
    gw_cfg      = load_json("gateway_config.json")
    cognito_cfg = load_json("cognito_config.json")
    role_cfg    = load_json("runtime_execution_role_config.json")
    kb_cfg      = load_json("kb_config.json")

    execution_role = role_cfg["role_arn"]
    discovery_url  = cognito_cfg["discovery_url"]
    client_id      = cognito_cfg["client_id"]

    print("=" * 60)
    print("  AgentCore Runtime Deployment")
    print("=" * 60)
    print(f"  Agent name     : {AGENT_NAME}")
    print(f"  Entrypoint     : {ENTRYPOINT}")
    print(f"  Execution role : {execution_role}")
    print(f"  Region         : {REGION}")
    print(f"  Memory ID      : {mem_cfg['memory_id']}")
    print(f"  Gateway ID     : {gw_cfg['gateway_id']}")
    print(f"  KB ID          : {kb_cfg['knowledge_base_id']}")

    # ── Build authorizer config JSON ──────────────────────────────────────────
    authorizer_config = json.dumps({
        "customJWTAuthorizer": {
            "discoveryUrl":   discovery_url,
            "allowedClients": [client_id],
        }
    })

    # ── Step 1: agentcore configure ───────────────────────────────────────────
    run([
        "agentcore", "configure",
        "--entrypoint",      ENTRYPOINT,
        "--name",            AGENT_NAME,
        "--execution-role",  execution_role,
        "--requirements-file", REQUIREMENTS,
        "--authorizer-config", authorizer_config,
        "--region",          REGION,
        "--runtime",         "PYTHON_3_12",
        "--deployment-type", "direct_code_deploy",
        "--disable-memory",                        # memory handled in agent code
        "--non-interactive",
    ], "configure")

    # ── Step 2: agentcore launch with env vars ────────────────────────────────
    env_vars = [
        f"MEMORY_ID={mem_cfg['memory_id']}",
        f"GATEWAY_URL={gw_cfg['gateway_url']}",
        f"TOKEN_ENDPOINT={cognito_cfg['token_endpoint']}",
        f"CLIENT_ID={cognito_cfg['client_id']}",
        f"CLIENT_SECRET={cognito_cfg['client_secret']}",
        f"GATEWAY_SCOPES={' '.join(cognito_cfg.get('scopes', []))}",
        f"KNOWLEDGE_BASE_ID={kb_cfg['knowledge_base_id']}",
        f"AWS_REGION={REGION}",
    ]

    env_flags = []
    for ev in env_vars:
        env_flags += ["--env", ev]

    run([
        "agentcore", "launch",
        "--agent",              AGENT_NAME,
        "--auto-update-on-conflict",
    ] + env_flags, "launch")

    # ── Step 3: Retrieve agent ARN ────────────────────────────────────────────
    print("\nRetrieving agent ARN...")
    time.sleep(5)   # brief pause for status to propagate
    agent_arn = get_agent_arn(AGENT_NAME)

    if not agent_arn:
        print("  Could not parse ARN from status output — saving partial config.")

    # ── Step 4: Save runtime config ───────────────────────────────────────────
    config = {
        "agent_name":      AGENT_NAME,
        "agent_arn":       agent_arn,
        "region":          REGION,
        "execution_role":  execution_role,
        "memory_id":       mem_cfg["memory_id"],
        "gateway_id":      gw_cfg["gateway_id"],
        "kb_id":           kb_cfg["knowledge_base_id"],
        "entrypoint":      ENTRYPOINT,
    }

    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'=' * 60}")
    print("  Deployment complete")
    print(f"{'=' * 60}")
    if agent_arn:
        print(f"  Agent ARN : {agent_arn}")
    print(f"  Config saved to {CONFIG_FILE}")
    print(f"\nTest with:")
    print(f'  agentcore invoke \'{{"prompt": "Hi, can I return my laptop?", "actor_id": "user_001"}}\' --agent {AGENT_NAME}')


if __name__ == "__main__":
    main()
