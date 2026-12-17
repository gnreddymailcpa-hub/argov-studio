from test_stage35 import app35
import json
import pytest
from fastapi import HTTPException


def test_reports(app35):  # noqa: F811
    from core.analytics import calculate
    data = dict(profile=[dict(sheet="Data",columns=[dict(name="Group",missing=0),dict(name="Value",missing=1)])],
                tables=json.dumps([[[group,v] for group in ("A","B") for v in (-2,0,4,1,3)]+[["B",None]]]))
    for question, expected in [
        ("Summary",[11]), ("Count by Group in Data",[6,5]),
        ("Missing values in Data",[0,1]), ("Summary Value in Data",[-2,1,1.2,4])
    ]:
        chart = {}
        assert calculate(data,question,chart) == calculate(data,question)
        assert [p["value"] for p in chart["points"]] == expected
    chart = {}
    with pytest.raises(HTTPException):
        calculate(data,"Count by Value in Data",chart)
    assert not chart


def test_arm_denominators(app35):  # noqa: F811
    from core.analytics import calculate
    data = dict(profile=[dict(sheet="ADSL",columns=[dict(name="USUBJID"),dict(name="ARM")]),
                         dict(sheet="ADAE",columns=[dict(name="USUBJID")])],
                tables=json.dumps([[[i,"A" if i<5 else "B"] for i in range(15)],[[0],[0],[1],[8],[9]]]))
    chart = {}
    calculate(data,"How many subjects had adverse events by arm?",chart)
    assert chart["points"] == [dict(label="A",value=40,detail="2 of 5"),dict(label="B",value=20,detail="2 of 10")]
    assert chart["unit"] == "%"
    calculate(data,"Match ADSL and ADAE on USUBJID",chart)
    assert [p["value"] for p in chart["points"]] == [4,11,0]
