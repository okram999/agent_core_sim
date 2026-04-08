"""
03_create_memory.py
Sets up AgentCore Memory for the Returns & Refunds agent with three strategies:
  - summaryMemoryStrategy     : conversation summaries
  - userPreferenceMemoryStrategy : customer preferences
  - semanticMemoryStrategy    : facts / return history

Saves the resulting memory ID to memory_config.json.
"""

import json
from bedrock_agentcore.memory import MemoryClient

REGION          = "us-west-2"
MEMORY_NAME     = "returns_refunds_memory"
DESCRIPTION     = "Stores customer interactions, preferences, and return history"
EVENT_EXPIRY    = 90          # days
CONFIG_FILE     = "memory_config.json"


def main():
    print(f"Connecting to AgentCore Memory in {REGION}...")
    client = MemoryClient(region_name=REGION)

    # ── Create memory resource with all three strategies in one call ──────────
    print(f"\nCreating memory '{MEMORY_NAME}' with 3 strategies (waiting for ACTIVE)...")

    strategies = [
        {
            "summaryMemoryStrategy": {
                "name": "ConversationSummary",
                "description": "Summarises customer return and refund conversations",
                "namespaces": ["/returns/summary/{actorId}/{sessionId}/"]
            }
        },
        {
            "userPreferenceMemoryStrategy": {
                "name": "CustomerPreferences",
                "description": "Stores customer preferences such as refund method and communication style",
                "namespaces": ["/returns/preferences/{actorId}/"]
            }
        },
        {
            "semanticMemoryStrategy": {
                "name": "ReturnHistory",
                "description": "Stores facts about past returns, order details, and policy interactions",
                "namespaces": ["/returns/history/{actorId}/"]
            }
        },
    ]

    memory = client.create_memory_and_wait(
        name=MEMORY_NAME,
        strategies=strategies,
        description=DESCRIPTION,
        event_expiry_days=EVENT_EXPIRY,
    )

    memory_id = memory.get("memoryId") or memory.get("id")
    status    = memory.get("status", "UNKNOWN")

    print(f"\n  Memory ID : {memory_id}")
    print(f"  Status    : {status}")
    print(f"  Strategies: {len(memory.get('strategies', memory.get('memoryStrategies', [])))}")

    # ── Persist config ────────────────────────────────────────────────────────
    config = {
        "memory_id":   memory_id,
        "memory_name": MEMORY_NAME,
        "description": DESCRIPTION,
        "region":      REGION,
        "status":      status,
        "strategies": [
            {"name": "ConversationSummary",   "type": "summaryMemoryStrategy"},
            {"name": "CustomerPreferences",   "type": "userPreferenceMemoryStrategy"},
            {"name": "ReturnHistory",         "type": "semanticMemoryStrategy"},
        ],
    }

    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\nMemory config saved to {CONFIG_FILE}")
    print("\nSetup complete. Memory is ready for use.")
    return memory_id


if __name__ == "__main__":
    main()
