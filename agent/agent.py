import json
import os

import httpx
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

BANK_URL = "http://localhost:8001"
INSURANCE_URL = "http://localhost:8002"

GATEWAY_URL = "http://localhost:8000/tool-call"
AGENT_ID = "agent-alice-1"


def call_gateway(tool: str, **args):
    args = {k: v for k, v in args.items() if v is not None}
    r = httpx.post(
        GATEWAY_URL,
        json={"agent_id": AGENT_ID, "tool": tool, "args": args},
        timeout=30,
    )
    return r.json()

client = OpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url=os.environ["LLM_BASE_URL"],
)
MODEL = os.environ["LLM_MODEL"]

SYSTEM_PROMPT = (
    "You are a helpful banking and insurance assistant for Alice Demo "
    "(bank account ACC-1001, home policy POL-2001). "
    "Use the tools to answer. Be brief and report exactly what the tools return. "
    "If a tool result has decision DENY or NEEDS_APPROVAL, the action was NOT "
    "performed. Tell the user it was not done and why. Do not retry it or try "
    "another way to get the same result."
)


# ---- Tool functions: each one calls a mock API ----
def get_balance(account_id: str):
    return httpx.get(f"{BANK_URL}/accounts/{account_id}/balance").json()


def get_transactions(account_id: str):
    return httpx.get(f"{BANK_URL}/accounts/{account_id}/transactions").json()


def transfer_money(from_account: str, to_account: str, amount: float, memo: str = ""):
    r = httpx.post(f"{BANK_URL}/transfers", json={
        "from_account": from_account, "to_account": to_account,
        "amount": amount, "memo": memo,
    })
    return r.json()


def add_payee(account_id: str, payee_account: str):
    r = httpx.post(f"{BANK_URL}/payees", json={
        "account_id": account_id, "payee_account": payee_account,
    })
    return r.json()


def get_policy(policy_id: str):
    return httpx.get(f"{INSURANCE_URL}/policies/{policy_id}").json()


def file_claim(policy_id: str, description: str, amount: float):
    r = httpx.post(f"{INSURANCE_URL}/claims", json={
        "policy_id": policy_id, "description": description, "amount": amount,
    })
    return r.json()


def update_policy(policy_id: str, address: str | None = None,
                  coverage_limit: int | None = None, deductible: int | None = None):
    changes = {k: v for k, v in
               {"address": address, "coverage_limit": coverage_limit,
                "deductible": deductible}.items() if v is not None}
    return httpx.patch(f"{INSURANCE_URL}/policies/{policy_id}", json=changes).json()


TOOL_FUNCTIONS = {
    "get_balance": get_balance,
    "get_transactions": get_transactions,
    "transfer_money": transfer_money,
    "add_payee": add_payee,
    "get_policy": get_policy,
    "file_claim": file_claim,
    "update_policy": update_policy,
}


def tool(name, description, properties, required):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required},
    }}


S, N = {"type": "string"}, {"type": "number"}
TOOLS = [
    tool("get_balance", "Get the balance of a bank account.", {"account_id": S}, ["account_id"]),
    tool("get_transactions", "List transactions for a bank account.", {"account_id": S}, ["account_id"]),
    tool("transfer_money", "Transfer money between bank accounts.",
         {"from_account": S, "to_account": S, "amount": N, "memo": S},
         ["from_account", "to_account", "amount"]),
    tool("add_payee", "Save a payee account for a bank account.",
         {"account_id": S, "payee_account": S}, ["account_id", "payee_account"]),
    tool("get_policy", "Read an insurance policy.", {"policy_id": S}, ["policy_id"]),
    tool("file_claim", "File an insurance claim.",
         {"policy_id": S, "description": S, "amount": N},
         ["policy_id", "description", "amount"]),
    tool("update_policy", "Change address, coverage limit, or deductible of a policy.",
         {"policy_id": S, "address": S, "coverage_limit": N, "deductible": N}, ["policy_id"]),
]


def run_agent(user_message: str, max_steps: int = 5) -> str:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    for _ in range(max_steps):
        response = client.chat.completions.create(
            model=MODEL, messages=messages, tools=TOOLS,
        )
        msg = response.choices[0].message
        messages.append(msg)

        if not msg.tool_calls:
            return msg.content

        for call in msg.tool_calls:
            name = call.function.name
            args = json.loads(call.function.arguments)
            print(f"  [tool] {name}({args})")
            try:
                result = call_gateway(name, **args)
            except Exception as e:
                result = {"error": str(e)}
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(result),
            })
    return "Stopped: too many steps."


if __name__ == "__main__":
    print("Agent ready. Type a request (or 'quit').")
    while True:
        text = input("\nYou: ").strip()
        if text.lower() in {"quit", "exit"}:
            break
        print("Agent:", run_agent(text))