"""Source/configuration checks only; no MongoDB, model, approval or workbook simulation."""
import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from triallens82.atlas_scope import configuration, IsolationError

base = dict(APP_ENV="staging", DB_NAME="test_database",
            STUDIO82_EXPECTED_DB_NAME="argov_stage82_champ",
            STUDIO82_MONGO_HOST="example.mongodb.net",
            STUDIO82_MONGO_URL="mongodb+srv://example:placeholder@example.mongodb.net/argov_stage82_champ?retryWrites=true&w=majority")
assert configuration(base).database == "argov_stage82_champ"
assert "placeholder" not in repr(configuration(base))

cases = [
    {"APP_ENV": "production"},
    {"STUDIO82_EXPECTED_DB_NAME": "test_database"},
    {"DB_NAME": "argov_stage82_champ"},
    {"STUDIO82_MONGO_HOST": "another.mongodb.net"},
    {"STUDIO82_MONGO_URL": ""},
    {"STUDIO82_MONGO_URL": base["STUDIO82_MONGO_URL"].replace("mongodb+srv", "mongodb")},
    {"STUDIO82_MONGO_URL": base["STUDIO82_MONGO_URL"].replace("/argov_stage82_champ", "/test_database")},
    {"STUDIO82_MONGO_URL": base["STUDIO82_MONGO_URL"] + "&tls=false"},
    {"STUDIO82_MONGO_URL": base["STUDIO82_MONGO_URL"] + "&tlsAllowInvalidCertificates=true"},
    {"STUDIO82_MONGO_URL": base["STUDIO82_MONGO_URL"] + "&w=1"},
    {"STUDIO82_MONGO_URL": base["STUDIO82_MONGO_URL"] + "&authSource=other"},
]
for case in cases:
    try:
        configuration({**base, **case})
    except IsolationError:
        pass
    else:
        raise AssertionError("unsafe binding accepted")

def dot(n):
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        return dot(n.value) + "." + n.attr
    return ""

# Discover explicit optional database dependencies from actual source, no mocked database.
scoped = {}
for file in (ROOT / "backend/core").glob("*.py"):
    tree = ast.parse(file.read_text())
    for n in tree.body:
        functions = [(n.name, n)] if isinstance(n, ast.AsyncFunctionDef) else (
            [(n.name + "." + c.name, c) for c in n.body if isinstance(c, ast.AsyncFunctionDef)]
            if isinstance(n, ast.ClassDef) else [])
        for name, fn in functions:
            if "database" in {a.arg for a in fn.args.kwonlyargs}:
                scoped[file.stem + "." + name] = fn
assert len(scoped) >= 80, len(scoped)
aliases = {"governance.active": "models.active", "governance.enforce": "responsibility.enforce",
           "governance.eligible_approvers": "authz.eligible_approvers", "releases.read": "db.ReleaseStore.read"}
classes = {k.split(".")[1] for k in scoped if k.startswith("db.") and k.count(".") == 2}
edges = 0
for key, fn in scoped.items():
    module = key.split(".")[0]
    for n in ast.walk(fn):
        if isinstance(n, ast.Name) and n.id == "db" and isinstance(n.ctx, ast.Load):
            assert any(isinstance(a, ast.Assign) and isinstance(a.value, ast.IfExp)
                       and a.value.body is n for a in fn.body), (key, "unscoped db access")
        if not isinstance(n, ast.Call):
            continue
        call = dot(n.func)
        target = aliases.get(module + "." + call) or ("db." + call if call.split(".")[0] in classes else
                call if call.split(".")[0] in {k.split(".")[0] for k in scoped} and "." in call else module + "." + call)
        if target in scoped:
            assert any(k.arg == "database" and isinstance(k.value, ast.Name) and k.value.id == "database"
                       for k in n.keywords), (key, target, "missing explicit database")
            edges += 1
tree = ast.parse((ROOT / "backend/routes/stage82_service.py").read_text())
assert not any(isinstance(n, ast.Name) and n.id == "db" for n in ast.walk(tree))
runtime = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Runtime")
runtime_edges = 0
for n in ast.walk(runtime):
    if not isinstance(n, ast.Call):
        continue
    call = dot(n.func)
    target = {"gov.evaluate":"governance.evaluate","gov.audit":"governance.audit",
              "releases.read":"db.ReleaseStore.read","identity":"authz.load_org"}.get(call,call)
    if target in scoped:
        assert any(k.arg == "database" and dot(k.value) == "self.database" for k in n.keywords), call
        runtime_edges += 1
assert runtime_edges >= 15
print(f"PASS: 13 config assertions; {len(scoped)} scoped functions, {edges} explicit dependency edges, {runtime_edges} runtime edges. No live infrastructure accessed.")
