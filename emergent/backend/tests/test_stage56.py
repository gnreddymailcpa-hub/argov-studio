"""No model call. Validate the boundary between suggested and executable plans."""
import json

import pytest
from fastapi import HTTPException


def test_ai_routes():
    from core import planning, workflow
    body = dict(request="Billing prefix means Billing and urgent means Priority. Prepare a handoff.")
    rules = [dict(op="starts", term="billing", label="Billing"),
             dict(op="contains", term="urgent", label="Priority")]
    raw = json.dumps(dict(rules=rules, handoff=True))
    plan = planning.from_model(body, raw)
    nodes = plan["flow"]["nodes"]
    assert workflow.schedulable(plan["flow"], allow_review=True)
    assert not workflow.schedulable(plan["flow"])
    for value, expected in [("Billing urgent", "Billing"), ("URGENT", "Priority"), ("other", "Standard")]:
        result = workflow.run(nodes, value)
        assert result["output"].startswith("Case: "+expected+" · "+value)
        assert result["trace"][-1] == "Owner review"
    for invalid in [None, "{}", "[]", raw+" trailing", '{"rules":[],"handoff":true,"handoff":false}',
                    json.dumps(dict(rules=rules, handoff=1)),
                    json.dumps(dict(rules=rules, handoff=True, tool="mail")),
                    json.dumps(dict(rules=rules*3, handoff=False)),
                    json.dumps(dict(rules=[rules[0]]*2, handoff=False))]:
        with pytest.raises(HTTPException):
            planning.from_model(body, invalid)
    for override in [dict(label="Delete"), dict(term="unmentioned"), dict(op="execute"), dict(term="{{input}}")]:
        with pytest.raises(HTTPException):
            planning.from_model(body, json.dumps(dict(rules=[{**rules[0], **override}], handoff=True)))
    pin = dict(id="table", version=2)
    calc = planning.from_model(dict(body, dataset=pin), '{"metric":"incidence"}')
    assert calc["flow"]["nodes"] == [dict(type="review", value=""), dict(type="incidence", value="", dataset=pin)]
    with pytest.raises(HTTPException):
        planning.from_model(dict(body, dataset=pin), raw)
