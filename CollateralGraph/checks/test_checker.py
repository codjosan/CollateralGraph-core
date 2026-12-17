import json
from unittest import TestCase
from unittest.mock import patch

from collateralgraph import checker
from checks.support import certified
from tests.common import fixture


class CertificateMilestone(TestCase):
    def inputs(self, name):
        book, state, cert = certified(name)
        return book, state, json.loads(cert.canonical_json())

    def test_separate_execution(self):
        b, s, wire = self.inputs("asymptotic")
        with patch("collateralgraph.clearing.clear", side_effect=AssertionError):
            self.assertIsNone(checker.verify(b, s, None, wire))

    def test_changed_price(self):
        b, s, wire = self.inputs("mutual")
        with self.assertRaises(checker.InvalidCertificate):
            checker.verify(b, s.bumped("GOLD", 2), None, wire)

    def test_changed_book(self):
        _, _, wire = self.inputs("bounded")
        other = fixture("asymptotic")
        with self.assertRaises(checker.InvalidCertificate):
            checker.verify(other, other.base(), None, wire)

    def test_wrong_horizon(self):
        b, s, wire = self.inputs("locked")
        with self.assertRaises(checker.InvalidCertificate):
            checker.verify(b, s, 30, wire)

    def test_bad_residual(self):
        b, s, wire = self.inputs("mutual")
        wire["least"]["A"] = "137/10"
        with self.assertRaises(checker.InvalidCertificate):
            checker.verify(b, s, None, wire)

    def test_interior_fixed_point(self):
        b, s, wire = self.inputs("bounded")
        wire["least"]["A"] = "5"
        wire["greatest"]["A"] = "5"
        with self.assertRaises(checker.InvalidCertificate):
            checker.verify(b, s, None, wire)

    def test_deleted_scc(self):
        b, s, wire = self.inputs("closed")
        wire["components"].pop()
        with self.assertRaises(checker.InvalidCertificate):
            checker.verify(b, s, None, wire)

    def test_empty_basis(self):
        b, s, wire = self.inputs("closed")
        family, = [item for item in wire["components"] if item["kind"] == "linear_family"]
        family["kernel"] = []
        with self.assertRaises(checker.InvalidCertificate):
            checker.verify(b, s, None, wire)

    def test_false_null_vector(self):
        b, s, wire = self.inputs("closed")
        family, = [item for item in wire["components"] if item["kind"] == "linear_family"]
        family["kernel"] = [["1", "2"]]
        with self.assertRaises(checker.InvalidCertificate):
            checker.verify(b, s, None, wire)

    def test_unknown_format(self):
        b, s, wire = self.inputs("mutual")
        wire["version"] = 2
        with self.assertRaises(checker.InvalidCertificate):
            checker.verify(b, s, None, wire)
