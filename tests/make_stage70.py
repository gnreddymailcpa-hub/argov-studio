import json, random, openpyxl

random.seed(7070)
arms = ["Green", "Violet", "Blue"]

def build(path, dup=False):
    wb = openpyxl.Workbook()
    s = wb.active
    s.title = "Subjects"
    s.append(["Site", "Subject ID", "Treatment Group", "Safety Population", "Age"])
    roster = [(f"S70-{i:03d}", "No" if i in (3, 11) else "Yes", arms[i % 3]) for i in range(1, 25)]
    for sid, sf, arm in roster:
        s.append(["Site 7", sid, arm, sf, 30 + len(sid)])
    if dup:
        s.append(["Site 7", "S70-005", "Blue", "Yes", 44])
    e = wb.create_sheet("Events")
    e.append(["Event Term", "Subject ID", "Treatment Emergent", "Grade"])
    events = []
    for sid, sf, arm in roster:
        for _ in range(random.choice([0, 1, 1, 2, 3])):
            events.append([random.choice(["Nausea", "Cough", "Rash"]), sid, random.choice(["Yes", "Yes", "No"]), random.randint(1, 3)])
    for r in events:
        e.append(r)
    wb.save(path)
    safe = {sid: arm for sid, sf, arm in roster if sf == "Yes"}
    q = [r for r in events if r[2] == "Yes" and r[1] in safe]
    out = {"safety_n": len(safe), "people": len({r[1] for r in q}), "rows": len(q), "arms": {}}
    for a in arms:
        rows = [r for r in q if safe[r[1]] == a]
        out["arms"][a] = {"people": len({r[1] for r in rows}), "n": sum(v == a for v in safe.values()), "rows": len(rows)}
    return out

exp = build("/app/tests/Stage70_Unseen.xlsx")
build("/app/tests/Stage70_Unseen_duplicate.xlsx", dup=True)
json.dump(exp, open("/app/tests/stage70_expected.json", "w"), indent=1)
print(json.dumps(exp))
