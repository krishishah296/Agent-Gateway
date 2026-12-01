from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Mock Bank API")

# ---- Fake data (in memory, resets when the server restarts) ----
ACCOUNTS = {
    "ACC-1001": {"owner": "Alice Demo", "balance": 2500.00},
    "ACC-1002": {"owner": "Bob Demo", "balance": 800.00},
    "ACC-1003": {"owner": "Carol Demo", "balance": 12000.00},
}
PAYEES = {"ACC-1001": ["ACC-1002"]}  # accounts each account has saved as payees
TRANSACTIONS = []


# ---- Request models ----
class TransferRequest(BaseModel):
    from_account: str
    to_account: str
    amount: float = Field(gt=0)
    memo: str = ""


class PayeeRequest(BaseModel):
    account_id: str
    payee_account: str


# ---- Helpers ----
def get_account(account_id: str) -> dict:
    account = ACCOUNTS.get(account_id)
    if account is None:
        raise HTTPException(status_code=404, detail=f"Account {account_id} not found")
    return account


# ---- Endpoints ----
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/accounts/{account_id}/balance")
def get_balance(account_id: str):
    account = get_account(account_id)
    return {"account_id": account_id, "owner": account["owner"], "balance": account["balance"]}


@app.get("/accounts/{account_id}/transactions")
def get_transactions(account_id: str):
    get_account(account_id)
    return [
        t for t in TRANSACTIONS
        if t["from_account"] == account_id or t["to_account"] == account_id
    ]


@app.post("/transfers")
def create_transfer(req: TransferRequest):
    sender = get_account(req.from_account)
    receiver = get_account(req.to_account)

    if req.from_account == req.to_account:
        raise HTTPException(status_code=400, detail="Cannot transfer to the same account")
    if sender["balance"] < req.amount:
        raise HTTPException(status_code=400, detail="Insufficient funds")

    sender["balance"] -= req.amount
    receiver["balance"] += req.amount

    transaction = {
        "id": str(uuid4()),
        "from_account": req.from_account,
        "to_account": req.to_account,
        "amount": req.amount,
        "memo": req.memo,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    TRANSACTIONS.append(transaction)
    return transaction


@app.post("/payees")
def add_payee(req: PayeeRequest):
    get_account(req.account_id)
    get_account(req.payee_account)
    payees = PAYEES.setdefault(req.account_id, [])
    if req.payee_account not in payees:
        payees.append(req.payee_account)
    return {"account_id": req.account_id, "payees": payees}