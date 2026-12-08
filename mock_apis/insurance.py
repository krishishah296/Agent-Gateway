from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Mock Insurance API")

# ---- Fake data (in memory, resets when the server restarts) ----
POLICIES = {
    "POL-2001": {
        "holder": "Alice Demo",
        "type": "home",
        "address": "12 Demo Street, Toronto",
        "coverage_limit": 300000,
        "deductible": 1000,
        "status": "active",
    },
    "POL-2002": {
        "holder": "Bob Demo",
        "type": "auto",
        "address": "45 Sample Ave, Toronto",
        "coverage_limit": 50000,
        "deductible": 500,
        "status": "active",
    },
}
CLAIMS = {}


# ---- Request models ----
class ClaimRequest(BaseModel):
    policy_id: str
    description: str
    amount: float = Field(gt=0)


class PolicyUpdate(BaseModel):
    address: str | None = None
    coverage_limit: int | None = Field(default=None, gt=0)
    deductible: int | None = Field(default=None, ge=0)


# ---- Helpers ----
def get_policy(policy_id: str) -> dict:
    policy = POLICIES.get(policy_id)
    if policy is None:
        raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")
    return policy


# ---- Endpoints ----
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/policies/{policy_id}")
def read_policy(policy_id: str):
    return {"policy_id": policy_id, **get_policy(policy_id)}


@app.post("/claims")
def file_claim(req: ClaimRequest):
    policy = get_policy(req.policy_id)
    if policy["status"] != "active":
        raise HTTPException(status_code=400, detail="Policy is not active")

    claim_id = f"CLM-{uuid4().hex[:8].upper()}"
    claim = {
        "claim_id": claim_id,
        "policy_id": req.policy_id,
        "description": req.description,
        "amount": req.amount,
        "status": "submitted",
        "filed_at": datetime.now(timezone.utc).isoformat(),
    }
    CLAIMS[claim_id] = claim
    return claim


@app.get("/claims/{claim_id}")
def read_claim(claim_id: str):
    claim = CLAIMS.get(claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found")
    return claim


@app.patch("/policies/{policy_id}")
def update_policy(policy_id: str, update: PolicyUpdate):
    policy = get_policy(policy_id)
    changes = update.model_dump(exclude_none=True)
    policy.update(changes)
    return {"policy_id": policy_id, **policy}