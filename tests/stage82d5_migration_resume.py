"""Local contract tests only: no Atlas, provider, workbook or hosted execution."""
import asyncio
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from triallens82.atlas_scope import IsolationError
from triallens82.migrate_championship import migration_mode, verify_empty_schema

SCHEMA = {"$jsonSchema": {"bsonType": "object"}}
IDX = {"name": "key", "key": {"key": 1}, "unique": True}
COLLECTIONS = {name: (SCHEMA, [SimpleNamespace(document=IDX)]) for name in
               ("platform_settings", "model_registry")}
BASE = {"STUDIO82D_MIGRATION_APPROVED": "yes", "STUDIO82_EXPECTED_DB_NAME": "argov_stage82_champ",
        "STUDIO82_MONGO_AUTH_MODE": "password"}


def hold(call, code):
    try:
        call()
    except IsolationError as exc:
        assert str(exc) == code, (str(exc), code)
    else:
        raise AssertionError("Unexpected pass: " + code)


class Collection:
    def __init__(self, indexes):
        self.indexes, self.rows = indexes, []

    async def index_information(self):
        return self.indexes

    async def find_one(self, query):
        return next((r for r in self.rows if all(r.get(k) == v for k, v in query.items())), None)


class Target:
    def __init__(self):
        self.infos = [{"name": name, "type": "collection", "options": {"validator": SCHEMA}}
                      for name in COLLECTIONS]
        self.infos.append({"name": "restore_journal", "type": "collection", "options": {}})
        self.collections = {}
        for info in self.infos:
            name = info["name"]
            indexes = {"_id_": {"key": [("_id", 1)], "v": 2}}
            indexes.update({"state": {"key": [("state", 1)]}} if name == "restore_journal"
                           else {"key": {"key": [("key", 1)], "unique": True}})
            self.collections[name] = Collection(indexes)
        self.infos = deepcopy(self.infos)

    def __getitem__(self, name):
        return self.collections[name]

    def __getattr__(self, name):
        return self.collections[name]

    async def list_collections(self):
        async def cursor():
            for row in self.infos:
                yield row
        return cursor()

    async def list_collection_names(self):
        return [row["name"] for row in self.infos]


def verify(target):
    asyncio.run(verify_empty_schema(target, COLLECTIONS))


assert migration_mode(BASE) == "create"
assert migration_mode({**BASE, "STUDIO82D_MIGRATION_MODE": "verify-existing"}) == "verify-existing"
hold(lambda: migration_mode({}), "MIGRATION_NOT_AUTHORIZED")
hold(lambda: migration_mode({**BASE, "STUDIO82D_MIGRATION_MODE": "auto"}), "MIGRATION_MODE_INVALID")
for flag in ("STUDIO82_ENABLED", "STUDIO82D_RELEASE_APPROVED", "STUDIO82D_MANAGEMENT_ENABLED",
             "STUDIO82D_RECOVERY_ENABLED", "STUDIO82D_RECOVERY_VERIFIED"):
    hold(lambda: migration_mode({**BASE, flag: "yes"}), "MIGRATION_NOT_AUTHORIZED")
for override in ({"STUDIO82_EXPECTED_DB_NAME": "test_database"}, {"STUDIO82_MONGO_AUTH_MODE": "uri"}):
    hold(lambda: migration_mode({**BASE, **override, "STUDIO82D_MIGRATION_MODE": "verify-existing"}),
         "RESUME_CHAMPIONSHIP_PASSWORD_MODE_REQUIRED")

verify(Target())
cases = [
    (lambda t: t.infos.pop(), "COLLECTION_SET_MISMATCH"),
    (lambda t: t.infos.append({"name": "surprise"}), "COLLECTION_SET_MISMATCH"),
    (lambda t: t.infos[0]["options"].update(validationAction="warn"), "VALIDATOR_MISMATCH"),
    (lambda t: t.infos[0]["options"].update(validationLevel="moderate"), "VALIDATOR_MISMATCH"),
    (lambda t: t.infos[0]["options"].update(validator={}), "VALIDATOR_MISMATCH"),
    (lambda t: t.infos[0].update(type="view"), "VALIDATOR_MISMATCH"),
    (lambda t: t.infos[0]["options"].update(collation={"locale": "en"}), "VALIDATOR_MISMATCH"),
    (lambda t: t.platform_settings.indexes.pop("key"), "INDEX_SET_MISMATCH"),
    (lambda t: t.platform_settings.indexes.update(extra={"key": [("x", 1)]}), "INDEX_SET_MISMATCH"),
    (lambda t: t.restore_journal.indexes["state"].update(sparse=True), "INDEX_MISMATCH"),
    (lambda t: t.platform_settings.indexes["key"].update(unique=False), "INDEX_MISMATCH"),
    (lambda t: t.platform_settings.indexes["key"].update(key=[("other", 1)]), "INDEX_MISMATCH"),
    (lambda t: t.platform_settings.indexes["key"].update(expireAfterSeconds=0), "INDEX_MISMATCH"),
    (lambda t: t.platform_settings.indexes["_id_"].update(hidden=True), "ID_INDEX_MISMATCH"),
    (lambda t: t.model_registry.rows.append({"model_id": "anything"}), "UNEXPECTED_MODEL_RECORD"),
    (lambda t: t.platform_settings.rows.append({"key": "stage82d:schema"}), "SCHEMA_MARKER_ALREADY_EXISTS"),
    (lambda t: t.platform_settings.rows.append({"key": "other"}), "TARGET_CONTAINS_DATA"),
    (lambda t: t.restore_journal.rows.append({"state": "applying"}), "TARGET_CONTAINS_DATA"),
]
for mutate, code in cases:
    target = Target()
    mutate(target)
    hold(lambda: verify(target), code)
print(f"PASS: exact schema contract, {len(cases)} schema/data rejection cases, approval/mode gates; local tests only.")
