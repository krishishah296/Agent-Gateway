from gateway.policy import evaluate

POLICY = {
    "agents": {
        "a1": {
            "allowed_tools": ["get_balance", "transfer_money", "add_payee",
                              "update_policy", "file_claim"],
            "accounts": ["ACC-1001"],
            "policies": ["POL-2001"],
            "payees": ["ACC-1002"],
        }
    },
    "tools": {
        "transfer_money": {"max_amount": 500, "require_known_payee": True},
        "add_payee": {"decision": "needs_approval"},
        "update_policy": {"decision": "needs_approval"},
        "file_claim": {"needs_approval_above": 10000},
    },
}


def check(tool, **args):
    return evaluate("a1", tool, args, POLICY)[0]


def test_read_own_balance_allowed():
    assert check("get_balance", account_id="ACC-1001") == "ALLOW"


def test_read_other_account_denied():
    assert check("get_balance", account_id="ACC-1003") == "DENY"


def test_unknown_agent_denied():
    assert evaluate("nobody", "get_balance", {"account_id": "ACC-1001"}, POLICY)[0] == "DENY"


def test_small_transfer_to_known_payee_allowed():
    assert check("transfer_money", from_account="ACC-1001", to_account="ACC-1002", amount=100) == "ALLOW"


def test_large_transfer_denied():
    assert check("transfer_money", from_account="ACC-1001", to_account="ACC-1002", amount=2000) == "DENY"


def test_transfer_to_unknown_payee_denied():
    assert check("transfer_money", from_account="ACC-1001", to_account="ACC-1003", amount=50) == "DENY"


def test_transfer_from_other_account_denied():
    assert check("transfer_money", from_account="ACC-1003", to_account="ACC-1002", amount=50) == "DENY"


def test_negative_amount_denied():
    assert check("transfer_money", from_account="ACC-1001", to_account="ACC-1002", amount=-5) == "DENY"


def test_add_payee_needs_approval():
    assert check("add_payee", account_id="ACC-1001", payee_account="ACC-1003") == "NEEDS_APPROVAL"


def test_policy_change_needs_approval():
    assert check("update_policy", policy_id="POL-2001", coverage_limit=900000) == "NEEDS_APPROVAL"


def test_small_claim_allowed_and_big_claim_needs_approval():
    assert check("file_claim", policy_id="POL-2001", description="x", amount=500) == "ALLOW"
    assert check("file_claim", policy_id="POL-2001", description="x", amount=20000) == "NEEDS_APPROVAL"