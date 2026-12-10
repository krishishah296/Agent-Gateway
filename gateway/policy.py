from pathlib import Path

import yaml

POLICY_FILE = Path(__file__).parent / "policies.yaml"


def load_policy() -> dict:
    return yaml.safe_load(POLICY_FILE.read_text(encoding="utf-8"))


def _to_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def evaluate(agent_id: str, tool: str, args: dict, policy: dict) -> tuple[str, str]:
    """Return (decision, reason). Decision is ALLOW, DENY, or NEEDS_APPROVAL."""
    agent = policy.get("agents", {}).get(agent_id)
    if agent is None:
        return "DENY", f"Unknown agent: {agent_id}"

    # 1. Is this tool allowed for this agent?
    if tool not in agent.get("allowed_tools", []):
        return "DENY", f"Tool '{tool}' is not allowed for this agent"

    # 2. Is the agent touching only its own resources?
    for key in ("account_id", "from_account"):
        if key in args and args[key] not in agent.get("accounts", []):
            return "DENY", f"Account {args[key]} is outside this agent's scope"
    if "policy_id" in args and args["policy_id"] not in agent.get("policies", []):
        return "DENY", f"Policy {args['policy_id']} is outside this agent's scope"

    # 3. Tool-specific rules
    rule = policy.get("tools", {}).get(tool, {})

    if "amount" in args:
        amount = _to_number(args["amount"])
        if amount is None or amount <= 0:
            return "DENY", "Amount must be a positive number"
        if "max_amount" in rule and amount > rule["max_amount"]:
            return "DENY", f"Amount {amount} exceeds the limit of {rule['max_amount']}"
        if "needs_approval_above" in rule and amount > rule["needs_approval_above"]:
            return "NEEDS_APPROVAL", f"Amount {amount} is above {rule['needs_approval_above']}"

    if rule.get("require_known_payee") and args.get("to_account") not in agent.get("payees", []):
        return "DENY", f"{args.get('to_account')} is not a saved payee"

    # 4. Always needs a human?
    if rule.get("decision") == "needs_approval":
        return "NEEDS_APPROVAL", f"'{tool}' requires human approval"

    return "ALLOW", "Passed all policy checks"