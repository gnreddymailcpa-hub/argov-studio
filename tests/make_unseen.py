import json, random, openpyxl

random.seed(6702)
arms = ["Alpha 10mg", "Beta 20mg", "Placebo"]
terms = ["Nausea", "Fatigue", "Dizziness", "Rash"]

def build(path, malformed=False):
    wb = openpyxl.Workbook()
    s = wb.active
    s.title = "Subjects"
    s.append(["Subject ID", "Age", "Safety Population", "Treatment Group", "Site"])
    roster = []
    for i in range(30):
        sid = f"UNSEEN-{i+101:03d}"
        safe = "No" if i in (4, 17, 25) else "Yes"
        roster.append((sid, safe, arms[i % 3]))
        s.append([sid, 40 + i, safe, arms[i % 3], "S1"])
    e = wb.create_sheet("Events")
    e.append(["Subject ID", "Treatment Emergent", "Event Term", "Grade"])
    events = []
    for sid, safe, arm in roster:
        for _ in range(random.choice([0, 0, 1, 1, 2])):
            events.append([sid, random.choice(["Yes", "Yes", "Yes", "No"]), random.choice(terms), random.randint(1, 4)])
    if malformed:
        s.append(["UNSEEN-105", 50, "Yes", "Placebo", "S1"])
        s.append([None, 51, "Yes", "Placebo", "S1"])
        s.append(["UNSEEN-200", 52, "Maybe", "Placebo", "S1"])
        events.append(["UNSEEN-999", "Yes", "Nausea", 2])
    for r in events:
        e.append(r)
    wb.save(path)
    if malformed:
        return None
    safe = {sid: arm for sid, sf, arm in roster if sf == "Yes"}
    q = [r for r in events if r[1] == "Yes" and r[0] in safe]
    out = {"safety_n": len(safe), "qualifying_rows": len(q), "distinct": len({r[0] for r in q}), "arms": {}, "terms": {}}
    for a in arms:
        out["arms"][a] = [len({r[0] for r in q if safe[r[0]] == a}), sum(1 for v in safe.values() if v == a)]
    for t in terms:
        rows = [r for r in q if r[2] == t]
        out["terms"][t] = [len(rows), len({r[0] for r in rows})]
    return out

if __name__ == "__main__":
    exp = build("/app/tests/UnseenStudy.xlsx")
    build("/app/tests/UnseenStudy_malformed.xlsx", malformed=True)
    json.dump(exp, open("/app/tests/unseen_expected.json", "w"), indent=1)
    print(json.dumps(exp, indent=1))
