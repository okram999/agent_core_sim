# Returns & Refunds Agent — Built on Amazon Bedrock AgentCore

A production-ready AI agent that handles customer returns and refunds, built end-to-end using **Amazon Bedrock AgentCore** — AWS's fully managed platform for deploying, scaling, and operating AI agents in production.

---

## What This Project Demonstrates

This project walks through building a real-world returns assistant from scratch, progressively adding capabilities at each stage:

1. A basic Strands agent with custom tools
2. Knowledge Base integration for policy retrieval
3. Persistent memory across customer sessions
4. Gateway integration for live order lookups via Lambda
5. Full production deployment on AgentCore Runtime

The result is a personalized agent that remembers customers, looks up their orders, checks return eligibility, calculates refunds, and retrieves accurate policy information — all in a single conversation.

---

## Amazon Bedrock AgentCore — The Core Platform

This project is a hands-on showcase of the four pillars of AgentCore:

### AgentCore Runtime
Serverless hosting for AI agents. No containers to manage, no infrastructure to provision. You write your agent code, point the CLI at it, and AgentCore handles packaging, deployment, scaling, and session isolation.

```bash
agentcore configure --entrypoint 17_runtime_agent.py --protocol HTTP
agentcore launch
agentcore invoke '{"prompt": "Can I return my laptop?", "actor_id": "user_001"}'
```

### AgentCore Memory
Persistent memory that gives agents a long-term understanding of each customer. Two memory types work together:
- **Short-term memory** — raw conversation turns within a session
- **Long-term memory** — extracted facts, preferences, and history across sessions

The agent automatically recalls that a customer prefers email updates, previously returned a defective laptop, and has an open order — without the customer repeating themselves.

### AgentCore Gateway
A managed MCP (Model Context Protocol) endpoint that connects agents to external tools and services. Instead of hardcoding API calls, the agent discovers and invokes tools through a single authenticated Gateway URL. This project registers an AWS Lambda function as a Gateway target, exposing an `lookup_order` tool the agent can call to retrieve live order details.

### AgentCore Observability
CloudWatch Logs, X-Ray tracing, and the GenAI Observability Dashboard are automatically configured at deployment time — giving you traces, latency metrics, and error rates out of the box.

---

## Architecture

```
Customer Request
      ↓
AgentCore Runtime  (17_runtime_agent.py — hosted, scaled, secured)
      ↓
Strands Agent Loop
   ├── current_time          — built-in tool
   ├── retrieve              — Amazon Bedrock Knowledge Base (return policies)
   ├── check_return_eligibility  — custom tool
   ├── calculate_refund_amount   — custom tool
   ├── format_policy_response    — custom tool
   └── lookup_order          — via AgentCore Gateway → Lambda
      ↓
AgentCore Memory
   ├── Short-term: conversation turns (per session)
   └── Long-term: preferences, return history, facts (across sessions)
```

---

## Project Structure

| File | Purpose |
|------|---------|
| `01_returns_refunds_agent.py` | Base agent with custom tools and KB retrieval |
| `02_test_agent.py` | Test suite for the base agent |
| `03_create_memory.py` | Create AgentCore Memory with 3 strategies |
| `04_seed_memory.py` | Seed sample customer conversations |
| `05_test_memory.py` | Verify memory retrieval is working |
| `06_memory_enabled_agent.py` | Agent with memory hooks |
| `07_test_memory_agent.py` | Test memory recall |
| `08_create_cognito.py` | Cognito User Pool + OAuth for Gateway auth |
| `09_create_gateway_role.py` | IAM role for the Gateway |
| `10_create_lambda.py` | Order lookup Lambda function |
| `11_create_gateway.py` | Create AgentCore Gateway |
| `12_add_lambda_to_gateway.py` | Register Lambda as Gateway target |
| `13_list_gateway_targets.py` | List and verify Gateway targets |
| `14_full_agent.py` | Full agent: memory + gateway + KB |
| `15_test_full_agent.py` | End-to-end test of the full agent |
| `16_create_runtime_role.py` | IAM execution role for AgentCore Runtime |
| `17_runtime_agent.py` | Production entrypoint (BedrockAgentCoreApp) |
| `19_deploy_agent.py` | Deploy to AgentCore Runtime via CLI |
| `20_check_status.py` | Monitor deployment status |
| `21_invoke_agent.py` | Invoke the deployed agent with OAuth |
| `22_get_dashboard.py` | Get CloudWatch observability links |
| `23_get_logs_info.py` | View CloudWatch log group info |

---

## Prerequisites

- AWS account with access to Amazon Bedrock
- AWS CLI configured (`aws configure`)
- Python 3.12+
- `uv` installed ([astral.sh/uv](https://astral.sh/uv))
- An existing Bedrock Knowledge Base (for policy retrieval)

---

## Quick Start

```bash
pip install -r requirements.txt

# 1. Create memory
python 03_create_memory.py

# 2. Set up auth + gateway
python 08_create_cognito.py
python 09_create_gateway_role.py
python 10_create_lambda.py
python 11_create_gateway.py
python 12_add_lambda_to_gateway.py

# 3. Deploy to AgentCore Runtime
python 19_deploy_agent.py

# 4. Invoke
python 21_invoke_agent.py
```

---

## Configuration

Copy and populate the following config files before running:

| File | What to fill in |
|------|----------------|
| `kb_config.json` | Your Bedrock Knowledge Base ID |
| `cognito_config.json` | Populated by `08_create_cognito.py` — add your `client_secret` |
| `memory_config.json` | Populated by `03_create_memory.py` |
| `gateway_config.json` | Populated by `11_create_gateway.py` |
| `runtime_config.json` | Populated by `19_deploy_agent.py` |

---

## Built With

- [Amazon Bedrock AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/) — Runtime, Memory, Gateway
- [Strands Agents](https://strandsagents.com) — Agent framework
- [Amazon Bedrock Knowledge Bases](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base.html) — Policy document retrieval
- [AWS Lambda](https://aws.amazon.com/lambda/) — Order lookup backend
- [Amazon Cognito](https://aws.amazon.com/cognito/) — OAuth authentication
