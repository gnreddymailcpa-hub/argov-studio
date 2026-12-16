"""Bounded, deterministic operations for governed workflows. No provider or network access."""
import json
import math
import operator
import re


def tool(name, value, notes=""):
    if not isinstance(value, str) or not value.strip() or len(value) > 12000:
        raise ValueError("Provide 1 to 12,000 characters.")
    if name == "calculate":
        match = re.fullmatch(r"(-?[0-9]+(?:\.[0-9]+)?)\s*([+*/-])\s*(-?[0-9]+(?:\.[0-9]+)?)", value.strip())
        if not match:
            raise ValueError("Enter two numbers separated by +, -, * or /.")
        left, op, right = match.groups()
        result = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}[op](float(left), float(right))
        if not math.isfinite(result):
            raise ValueError("Result outside numeric range.")
        output = format(result, ".14g")
    elif name == "statistics":
        numbers = [float(n) for n in re.split(r"[\s,]+", value.strip())]
        total = sum(numbers)
        output = json.dumps(dict(count=len(numbers), total=total, average=total/len(numbers),
                                 min=min(numbers), max=max(numbers)), allow_nan=False)
    elif name == "format_json":
        output = json.dumps(json.loads(value), indent=2, allow_nan=False)
    elif name == "count_words":
        output = json.dumps(dict(characters=len(value), words=len(value.split()), lines=value.count("\n")+1))
    elif name == "search_notes":
        output = "\n".join([line for line in notes.splitlines() if value.strip().casefold() in line.casefold()][:10]) or "No matching lines."
    else:
        raise ValueError("Unsupported tool.")
    if len(output) > 20000:
        raise ValueError("Output too long. Narrow your input.")
    return output


def run(nodes, initial):
    if not isinstance(initial, str) or len(initial) > 50000:
        raise ValueError("Invalid workflow input.")
    trace = []

    def walk(steps, value, depth):
        if not isinstance(steps, list) or depth > 8:
            raise ValueError("Invalid workflow structure.")
        for step in steps:
            if len(trace) >= 100 or not isinstance(step, dict) or not isinstance(step.get("value"), str):
                raise ValueError("Invalid workflow or step limit reached.")
            text = step["value"]
            if step.get("type") == "branch" and text.strip():
                op = step.get("op","contains")
                a,b = value.casefold(),text.casefold()
                if op not in ("contains","equals","starts","ends"):
                    raise ValueError("Unknown condition.")
                yes = {"contains":b in a,"equals":a==b,"starts":a.startswith(b),"ends":a.endswith(b)}[op]
                trace.append("Matched" if yes else "No match")
                value = walk(step.get("yes" if yes else "no"), value, depth+1)
            elif step.get("type") == "review":
                trace.append("Owner review")
            elif step.get("type") == "text":
                trace.append("Format text")
                chunks = re.split(r"(\{\{(?:value|input)\}\})", text)
                parts = [value if c == "{{value}}" else initial if c == "{{input}}" else c for c in chunks]
                if sum(map(len, parts)) > 50000:
                    raise ValueError("Output exceeds 50,000 characters.")
                value = "".join(parts)
            else:
                raise ValueError("This workflow needs an interactive step.")
        return value
    return {"output": walk(nodes, initial, 0), "trace": trace}


def schedulable(flow, allow_review=False):
    remaining = 100

    def valid(nodes, depth=0):
        nonlocal remaining
        if not isinstance(nodes, list) or depth > 8:
            return False
        for node in nodes:
            remaining -= 1
            if remaining < 0 or not isinstance(node, dict) or not isinstance(node.get("value"), str):
                return False
            if node.get("type") == "text" or (allow_review and node.get("type")=="review"):
                continue
            if node.get("type") != "branch" or not node["value"].strip() or not all(valid(node.get(k), depth+1) for k in ("yes", "no")):
                return False
        return True
    return bool(flow.get("nodes")) and valid(flow["nodes"])
