"""Server-defined capabilities. Only the dispatcher selects a contract."""
from dataclasses import asdict, dataclass
from core.content_validation import require


@dataclass(frozen=True)
class Contract:
    action: str
    purpose: str
    destination: str
    version: int = 1
    roles: tuple = ("Owner", "Editor")
    review: tuple = ()


PROCEDURE = "procedure.preview"
PREVIEW = "dataset.preview"
CALCULATE = "dataset.calculate"
EXPORT = "report.export"
DELIVER = "report.deliver"
CONTRACTS = {c.action: c for c in (
    Contract(PROCEDURE, "Preview a procedure for agent drafting", "workspace"),
    Contract(PREVIEW, "Inspect workbook structure for import", "workspace"),
    Contract(CALCULATE, "Calculate aggregates from a linked dataset", "workspace"),
    Contract(EXPORT, "Download a local report", "browser", review=("Editor",)),
    Contract(DELIVER, "External report delivery is disabled", "external", roles=()),
)}


def describe(action, resource=None):
    require(isinstance(action, str) and action in CONTRACTS, "Unknown capability.")
    contract = CONTRACTS[action]
    return {"capability": action, "contract_version": contract.version,
            "destination": contract.destination, "resource": resource or {}}


def apply(ctx, decision):
    spec = CONTRACTS.get(ctx.get("capability"))
    if not spec or ctx["role"] not in spec.roles:
        decision.add("DENY", "This action is not permitted.")
        return
    description = spec.purpose
    target = ctx["resource"]
    if target.get("shadow"):
        description = "Read-only shadow review · " + target["metric"]
    if "version" in target:
        description += f' · dataset v{target["version"]}'
    if ctx["capability"] == EXPORT:
        scope = "full calculation and chart" if target["format"] == "html" else f'{target["selected"]} selected rows'
        description += f' · {target["format"].upper()} · {scope} · run {target["run"]}'
    decision.add("REQUIRE_APPROVAL" if ctx["role"] in spec.review else "MONITOR", description)


def evidence(ctx):
    if not ctx.get("capability"):
        return {}
    return {key: ctx[key] for key in ("capability", "contract_version", "destination", "resource", "role")}


def catalog():
    return [asdict(c) for c in CONTRACTS.values()]
