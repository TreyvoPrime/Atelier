import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from studio.production_qualification import BENCHMARKS, CHECKS, digest, inspect


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        def record(name, contents):
            p = self.root / name
            p.write_text(contents, encoding="utf-8")
            return {"path": name, "sha256": digest(p)}
        self.record = record
        inputs = {k: record(k + ".json", "{}") for k in
                  ("release_lock", "asset_manifest", "render_settings")}
        inputs["timeline"] = record("timeline.json", json.dumps({
            "total_frames": 150, "shots": [{"id": "one", "start": 1, "end": 150}]}))
        pins = {k: v["sha256"] for k, v in inputs.items()}
        fingerprint = hashlib.sha256(json.dumps(pins, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()
        artifact = record("motion.fixture", "synthetic motion evidence")
        report = record("technical.json", "{}")
        review = {"artifact": artifact, "technical_report": report,
                  "kind": "motion", "input_digest": fingerprint,
                  "reviewed_sha256": artifact["sha256"], "decision": "approved",
                  "reviewer_role": "creator", "reviewer": "fixture",
                  "notes": "synthetic test only",
                  "checks": {k: "pass" for k in CHECKS}}
        self.m = {"version": 1, "backend": "blender-native",
                  "inputs": inputs, "unresolved_blockers": [],
                  "benchmarks": {k: copy.deepcopy(review) for k in BENCHMARKS},
                  "budget": {"attempts": 1, "attempt_limit": 3,
                             "repeated_failure": False, "usage_state": "within-budget"},
                  "animatic": copy.deepcopy(review),
                  "shots": [{"id": "one", "start": 1, "end": 150,
                             "review": copy.deepcopy(review)}],
                  "total_frames": 150, "roster_required": False,
                  "final": copy.deepcopy(review)}
        self.m["final"]["checks"]["delivery_spec"] = "pass"

    def run_gate(self, action="final-render"):
        return inspect(self.m, self.root, action)

    def test_complete_fixture(self):
        for action in ("animatic", "final-render", "delivery"):
            self.assertEqual([], self.run_gate(action))

    def test_missing_benchmark(self):
        del self.m["benchmarks"]["locomotion"]
        self.assertTrue(self.run_gate("animatic"))

    def test_legacy_backend(self):
        self.m["backend"] = "threejs"
        self.assertTrue(self.run_gate())

    def test_no_artistic_approval(self):
        self.m["animatic"]["decision"] = "pending"
        self.assertTrue(self.run_gate())

    def test_blocking_visual_defect(self):
        self.m["shots"][0]["review"]["checks"]["grounding"] = "fail"
        self.assertTrue(self.run_gate())

    def test_modified_artifact(self):
        (self.root / "motion.fixture").write_text("different")
        self.assertTrue(self.run_gate())

    def test_modified_dependency(self):
        (self.root / "asset_manifest.json").write_text("different")
        self.assertTrue(self.run_gate())

    def test_wrong_review_pin(self):
        self.m["animatic"]["input_digest"] = "old"
        self.assertTrue(self.run_gate())

    def test_timeline_mismatch(self):
        self.m["shots"][0]["id"] = "another"
        self.assertTrue(self.run_gate())

    def test_frame_gap(self):
        self.m["shots"][0]["start"] = 2
        self.assertTrue(self.run_gate())

    def test_attempt_exhaustion(self):
        self.m["budget"]["attempts"] = 3
        self.assertTrue(self.run_gate())

    def test_repeated_failure(self):
        self.m["budget"]["repeated_failure"] = True
        self.assertTrue(self.run_gate())

    def test_unknown_usage(self):
        self.m["budget"]["usage_state"] = "unknown"
        self.assertTrue(self.run_gate())
        self.m["budget"]["unknown_usage_acknowledged"] = True
        self.assertEqual([], self.run_gate())

    def test_required_roster(self):
        self.m["roster_required"] = True
        self.assertTrue(self.run_gate())

    def test_no_final_review(self):
        del self.m["final"]
        self.assertEqual([], self.run_gate())
        self.assertTrue(self.run_gate("delivery"))

    def test_outside_evidence(self):
        self.m["inputs"]["asset_manifest"]["path"] = "../outside"
        self.assertTrue(self.run_gate())

    def test_unresolved_blockers(self):
        self.m["unresolved_blockers"] = ["fixture gap"]
        self.assertTrue(self.run_gate())


if __name__ == "__main__":
    unittest.main()
