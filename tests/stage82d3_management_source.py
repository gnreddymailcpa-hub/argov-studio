"""Static checks of explicit database propagation, disabled-by-default gates, and migration intent.
No calls to MongoDB, identity, provider, approvals or clinical execution."""
import ast
from pathlib import Path

root = Path(__file__).resolve().parents[1]
route = (root / "backend/routes/stage82_management.py").read_text()
tree = ast.parse(route)
assert "from core.db import db" not in route
assert not any(isinstance(n, ast.Name) and n.id == "db" for n in ast.walk(tree))
for n in ast.walk(tree):
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name):
        if n.func.value.id in {"Audit","Orgs","Users","Workspaces","assets","governance","models","releases","safe","instructions"} and n.func.attr not in {
            "catalog","fingerprint","build_prompt","as_dict"}:
            assert any(k.arg == "database" for k in n.keywords), ast.unparse(n)
assert 'and not os.getenv("STUDIO82_ENABLED")' in route
assert 'and not os.getenv("STUDIO82D_RELEASE_APPROVED")' in route
assert 'len(set(pins.values())) == 3' in route
assert 'require(same_origin(request)' in route
assert '"stage82_requester": pins["OWNER"]' in route
assert 'role == "REVIEWER"' in route
assert '"enabled": False' in route
assert 'current_identity' in route
migrate = (root / "backend/triallens82/migrate_championship.py").read_text()
assert 'ensure_schema(database=target, seed_default_model=False)' in migrate
assert 'not await target.list_collection_names()' in migrate
assert 'not await target.model_registry.find_one({})' in migrate
assert 'STUDIO82D_MIGRATION_APPROVED' in migrate
assert 'STUDIO82D_MIGRATOR_PASSWORD' in migrate
assert 'MIGRATOR_CROSS_DATABASE_ACCESS' in migrate
db = (root / "backend/core/db.py").read_text()
assert 'if seed_default_model and not database.name.startswith("argov_stage82_"):' in db
runtime = (root / "backend/routes/stage82_service.py").read_text()
assert 'STUDIO82D_RECOVERY_VERIFIED' in runtime
assert "'stage82_reviewer':reviewer" in runtime
assert "'value.approved_by':owner" in runtime
assert "'requester')==owner" in runtime
assert 'app.include_router(stage82_management_router)' in (root / "backend/server.py").read_text()
print("PASS: management source and migration gates; no hosted or live certification.")
