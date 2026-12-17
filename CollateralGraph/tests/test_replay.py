from itertools import chain
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from collateralgraph.codec import compact, state_data
from collateralgraph.generator import PROFILES, generate, shocks
from collateralgraph.replay import read_stream


class StreamFormatTests(TestCase):
    """Exercise tape sequencing in isolation from certificate arithmetic."""
    def setUp(self):
        self.profile = PROFILES["tiny"]
        book = generate(17, self.profile)
        state = book.base()
        entries = chain([("base", 0, state)],
                        (("shock", i, s) for i, s in shocks(book, 17, self.profile.shocks)),
                        (("withdrawal", d, state) for d in (0, 7, 30, 90)))
        self.records = [{"kind": k, "index": i, "state": state_data(s), "certificate": {}}
                        for k, i, s in entries]
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "stream.jsonl"

    def read(self):
        self.path.write_text("".join(compact(r) + "\n" for r in self.records))
        with patch("collateralgraph.checker.verify") as checker:
            report = read_stream(17, self.profile, self.path)
            self.assertEqual(checker.call_count, report["certified_records"])
            return report

    def test_valid_order(self):
        self.assertEqual(self.read()["certified_records"], 13)

    def test_missing_record(self):
        self.records.pop()
        with self.assertRaisesRegex(ValueError, "count"):
            self.read()

    def test_extra_record(self):
        self.records.append(self.records[-1])
        with self.assertRaisesRegex(ValueError, "count"):
            self.read()

    def test_duplicate_shock(self):
        self.records[2] = self.records[1]
        with self.assertRaisesRegex(ValueError, "identity"):
            self.read()

    def test_changed_state(self):
        self.records[0]["state"] = {}
        with self.assertRaisesRegex(ValueError, "settlement state"):
            self.read()
