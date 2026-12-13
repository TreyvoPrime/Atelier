import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from studio.execution import (
    record_board,
    require_review,
    write_record,
    edit_evidence,
    require_edit,
)


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.plan = {"shots": [{"id": "wide"}]}
        self.report = dict(
            passed=True,
            quality_tier="final",
            blocking_defects=[],
            technical_validation={"passed": True},
        )
        for name in ("stage.blend", "board.jpg", "audit.json", "wide.png"):
            (self.folder / name).write_bytes(b"revision one")

    def record(self, blockout=False):
        write_record(self.folder / "inspection.json", self.report)
        record_board(self.folder, self.plan, self.report, blockout)

    def test_failed_inspection_blocks_token(self):
        self.report["blocking_defects"].append({"check": "camera_obstruction"})
        self.record()
        with self.assertRaisesRegex(ValueError, "camera_obstruction"):
            require_review(self.folder, self.plan, "1080p")

    def test_stale_panel(self):
        self.record()
        require_review(self.folder, self.plan, "1080p")
        (self.folder / "wide.png").write_bytes(b"revision two")
        with self.assertRaisesRegex(ValueError, "changed"):
            require_review(self.folder, self.plan, "1080p")

    def test_blockout_and_preview(self):
        for blockout, tier in ((True, "final"), (False, "preview")):
            self.report["quality_tier"] = tier
            self.record(blockout)
            require_review(self.folder, self.plan, "animatic")
            with self.assertRaisesRegex(ValueError, "Delivery"):
                require_review(self.folder, self.plan, "720p")

    def test_changed_movie(self):
        for name in ("wide.mp4", "edit.blend"):
            (self.folder / name).write_bytes(b"original")
        write_record(
            self.folder / "render.json",
            dict(approval="abc", files=edit_evidence(self.folder, self.plan)),
        )
        require_edit(self.folder, self.plan, "abc")
        (self.folder / "wide.mp4").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            require_edit(self.folder, self.plan, "abc")
