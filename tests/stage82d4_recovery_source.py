"""Static source and pure exact-budget checks. No remote calls or synthetic evidence."""
import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from triallens82.championship_recovery import budget_nanousd
from triallens82.atlas_scope import IsolationError

for value, expected in [("0.1", 100_000_000), ("0.000000001", 1), ("10", 10_000_000_000)]:
    assert budget_nanousd({"STUDIO82D_BUDGET_USD": value}) == expected
for value in ("0", "-1", "10.01", "NaN", "Infinity", "0.0000000001", "bad", ""):
    try:
        budget_nanousd({"STUDIO82D_BUDGET_USD": value})
    except IsolationError:
        pass
    else:
        raise AssertionError(value)
try:
    budget_nanousd({"STAGING_AI_BUDGET_USD": "1"})
except IsolationError:
    pass
else:
    raise AssertionError("shared cap fallback")

path = ROOT / "backend/triallens82/championship_recovery.py"
source = path.read_text()
tree = ast.parse(source)
assert not any(isinstance(n, ast.Name) and n.id == "db" for n in ast.walk(tree))
assert "await process_owner.recover(database)" in source
assert "await process_owner.release_orphans(database)" in source
assert "await meter.reconcile(stale_ms=-1, rebuild=True, database=database)" in source
assert "await recovery.interrupt(database)" in source
assert "await governance.expire_approvals(database=database)" in source
assert "UNCONFIRMED_PROVIDER_SPEND_REVIEW_REQUIRED" in source
assert "RESTORE_INTERRUPTED_HOLD" in source
assert "UNPROVEN_LEASE_OWNER" in source
assert "expireAfterSeconds=0" in source
assert '"token": None, "expires_at"' in source
assert "stage82_budget" not in source
assert "models.send" not in source
assert 'os.getenv("STUDIO82D_RECOVERY_ENABLED") != "preview"' in source
for name in ("stage82_service", "stage82_management"):
    s = (ROOT / f"backend/routes/{name}.py").read_text()
    assert "async with gate.request_slot(database)" in s
    assert "championship_recovery.ready(" in s
    assert "STAGING_AI_BUDGET_USD" not in s
    assert "cap_nanousd" in s
assert "await recover_championship(app.state)" in (ROOT / "backend/server.py").read_text()
print("PASS: 12 exact-budget cases and dedicated recovery source assertions. No hosted database/model contacted.")
