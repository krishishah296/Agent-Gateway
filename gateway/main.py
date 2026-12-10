import json
import re
from datetime import datetime, timezone
from pathlib import Path
from gateway.policy import evaluate, load_policy
import httpx
from fastapi import FastAPI
from pydantic import BaseModel

BANK = "http://localhost:8001"
INSURANCE = "http://localhost:8002"
AUDIT_FILE = Path("audit_log.jsonl")

app = FastAPI(title="Agent Gateway")

# tool name -> (HTTP method, backend, path template)
ROUTES = {
    "get_balance": ("GET", BANK, "/accounts/{account_id}/balance"),
    "get_transactions": ("GET", BANK, "/accounts/{account_id}/transactions"),
    "transfer_money": ("POST", BANK, "/transfers"),
    "add_payee": ("POST", BANK, "/payees"),
    "get_policy": ("GET", INSURANCE, "/policies/{policy_id}"),
    "file_claim": ("POST", INSURANCE, "/claims"),
    "update_policy": ("PATCH", INSURANCE, "/policies/{policy_id}"),
}


class ToolCall(BaseModel):
    agent_id: str
    tool: str
    args: dict = {}


def write_audit(entry: dict) -> None:
    with AUDIT_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def decide(call: ToolCall) -> tuple[str, str]:
    return evaluate(call.agent_id, call.tool, call.args, load_policy())


def forward(call: ToolCall) -> dict:
    method, base, template = ROUTES[call.tool]
    path_keys = re.findall(r"{(\w+)}", template)
    path = template.format(**{k: call.args[k] for k in path_keys})
    body = {k: v for k, v in call.args.items() if k not in path_keys}
    r = httpx.request(method, base + path, json=body or None, timeout=30)
    return {"status_code": r.status_code, "body": r.json()}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tool-call")
def tool_call(call: ToolCall):
    result = None

    if call.tool not in ROUTES:
        decision, reason = "DENY", f"Unknown tool: {call.tool}"
    else:
        required = re.findall(r"{(\w+)}", ROUTES[call.tool][2])
        missing = [k for k in required if k not in call.args]
        if missing:
            decision, reason = "DENY", f"Missing required arguments: {missing}"
        else:
            decision, reason = decide(call)

    if decision == "ALLOW":
        try:
            result = forward(call)
        except Exception as e:
            decision, reason = "ERROR", f"Backend call failed: {e}"

    write_audit({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent_id": call.agent_id,
        "tool": call.tool,
        "args": call.args,
        "decision": decision,
        "reason": reason,
        "backend_status": result["status_code"] if result else None,
    })
    return {"decision": decision, "reason": reason, "result": result}