import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import assessment50 as gate


def measurements():
    def case(i):
        return dict(accepted=i%2==0, review_seconds=30, corrections=i%2, latency_ms=i+1)
    return dict(hourly_cents=3600,
                costs_cents={key:dict.fromkeys(gate.COSTS, 100) for key in gate.DESIGNS},
                pairs=[dict(fixed=case(i), shadow=case(i)) for i in range(20)])


class TestAssessment(unittest.TestCase):
    def test_comparison(self):
        data = measurements()
        data["costs_cents"]["shadow"]["support"] += 100
        result = gate.comparison(data)
        self.assertEqual(result["fixed"], dict(attempts=20, accepted=10, corrections=10,
            p95_ms=19, reviewer_minutes="10.00", total_usd="12.00", usd_per_accepted="1.20"))
        self.assertEqual(result["shadow"]["usd_per_accepted"],"1.30")
        for pair in data["pairs"]:
            pair["fixed"]["accepted"] = False
        self.assertIsNone(gate.comparison(data)["fixed"]["usd_per_accepted"])

    def test_incomplete(self):
        for field, value in [("latency_ms",0),("review_seconds",-1),("corrections",True),("accepted","yes")]:
            data = measurements()
            data["pairs"][0]["fixed"][field] = value
            with self.assertRaises(ValueError):
                gate.comparison(data)
        data = measurements()
        del data["costs_cents"]["fixed"]["database"]
        with self.assertRaises(ValueError):
            gate.comparison(data)

    def test_default_and_revision(self):
        record = gate.template("sha")
        self.assertEqual(gate.assess(record,"sha",Path("."))["decision"],"HOLD")
        with self.assertRaises(ValueError):
            gate.assess(record,"other",Path("."))
        del record["checks"][gate.GATES[0]]
        with self.assertRaises(ValueError):
            gate.assess(record,"sha",Path("."))

    def test_review_and_tamper(self):
        record = dict(gate.template("sha"), environment="synthetic", reviewer="two", implementer="one",
                      comparison=measurements())
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for key in gate.GATES:
                path = root/(key+".json")
                path.write_text(json.dumps(dict(revision="sha",environment="synthetic",reviewer="two",
                                                comparison_sha256=gate.comparison_digest(record["comparison"]),
                                                reference="fixture",gate=key,status="PASS")))
                record["checks"][key].update(status="PASS", evidence_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            result = gate.assess(record,"sha",root)
            self.assertEqual(result["decision"],"READY_FOR_HUMAN_REVIEW")
            self.assertFalse(result["release_authorized"])
            record["comparison"]["hourly_cents"] += 1
            self.assertIn("blind_outcome_review", gate.assess(record,"sha",root)["blockers"])
            record["comparison"]["hourly_cents"] -= 1
            record["reviewer"] = " ONE "
            self.assertIn("independent_reviewer",gate.assess(record,"sha",root)["blockers"])
            record["reviewer"] = "two"
            path.write_text("{}")
            self.assertEqual(gate.assess(record,"sha",root)["blockers"],[key])
            record["checks"][key]["evidence_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(gate.assess(record,"sha",root)["blockers"],[key])


if __name__ == "__main__":
    unittest.main()
