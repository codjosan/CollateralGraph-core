import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from collateralgraph.benchmark import run
from collateralgraph.checker import InvalidCertificate
from collateralgraph.generator import PROFILES
from collateralgraph.replay import read_stream


class EndToEndMilestone(TestCase):
    def test_tiny_two_runs_and_readback(self):
        p = PROFILES["tiny"]
        with TemporaryDirectory() as directory:
            file = Path(directory) / "record.jsonl"
            first = run(17, p, file)
            second = run(17, p)
            checked = read_stream(17, p, file)
            self.assertEqual(first["stream_sha256"], second["stream_sha256"])
            self.assertEqual(first["stream_sha256"], checked["stream_sha256"])
            self.assertEqual(checked["certified_records"], 13)

    def test_readback_detects_modified_value(self):
        p = PROFILES["tiny"]
        with TemporaryDirectory() as directory:
            file = Path(directory) / "record.jsonl"
            run(17, p, file)
            rows = file.read_text().splitlines()
            item = json.loads(rows[1])
            item["certificate"]["least"]["V000"] = "1234"
            rows[1] = json.dumps(item)
            file.write_text("\n".join(rows)+"\n")
            with self.assertRaises(InvalidCertificate):
                read_stream(17, p, file)
