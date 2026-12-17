from fractions import Fraction as Q
from unittest import TestCase

from collateralgraph.audit import AuditError, check_exposure, check_liquidity, check_shock
from collateralgraph.certificate import Certificate, context
from collateralgraph.reporting import Exposure, Shock, Withdrawal
from tests.common import fixture


def example(book, state, values, day=None):
    return Certificate(*context(book, state), day, values, values.copy(), ())


class AccountingTests(TestCase):
    def setUp(self):
        self.book = fixture("mutual")
        self.state = self.book.base()
        self.base = example(self.book, self.state, {"A": Q(96,7), "B": Q(52,7)})
        self.a, self.b = ("A","equity"), ("B","equity")

    def witness(self):
        return {("A","GOLD"): Q(80,7), ("B","GOLD"): Q(20,7),
                ("A","BOND"): Q(16,7), ("B","BOND"): Q(32,7)}

    def test_good_exposure_totals(self):
        result = Exposure({(self.a,"GOLD"): Q(60,7), (self.b,"GOLD"): Q(10,7),
                           (self.a,"BOND"): Q(12,7), (self.b,"BOND"): Q(16,7)},
                          {self.a: Q(72,7), self.b: Q(26,7)}, self.witness(), self.base)
        check_exposure(self.book, self.state, self.base, result)

    def test_bad_exposure_totals(self):
        result = Exposure({(self.a,"GOLD"): Q(72,7), (self.b,"BOND"): Q(26,7)},
                          {self.a: Q(72,7), self.b: Q(26,7)}, self.witness(), self.base)
        with self.assertRaisesRegex(AuditError, "column sums"):
            check_exposure(self.book, self.state, self.base, result)

    def test_net_shock_hides_wrong_holder(self):
        stressed = self.state.bumped("GOLD", Q(1,2))
        cert = example(self.book, stressed, {"A": 8, "B": 6})
        with self.assertRaisesRegex(AuditError, "per-investor"):
            check_shock(self.book, self.state, stressed, self.base, cert,
                        Shock({self.a: -5, self.b: 0}, -5, self.base, cert))

    def test_liquid_proceeds(self):
        b = fixture("locked")
        state = b.base()
        base = example(b, state, {"Pool": 100, "Feeder": 50})
        fast = example(b, state, {"Pool": 2, "Feeder": 1}, 0)
        keys = [("Pool","equity"), ("Feeder","equity")]
        result = Withdrawal(dict.fromkeys(keys,50), dict.fromkeys(keys,1),
                            dict.fromkeys(keys,49), base, fast)
        check_liquidity(b, state, 0, base, result)
        with self.assertRaisesRegex(AuditError, "conservation"):
            check_liquidity(b, state, 30, base, result)

    def test_correct_totals_wrong_routing(self):
        # Each row and each column balances after the reciprocal transfer.
        result = Exposure({(self.a,"GOLD"): Q(59,7), (self.b,"GOLD"): Q(11,7),
                           (self.a,"BOND"): Q(13,7), (self.b,"BOND"): Q(15,7)},
                          {self.a: Q(72,7), self.b: Q(26,7)}, self.witness(), self.base)
        with self.assertRaisesRegex(AuditError, "investor asset"):
            check_exposure(self.book, self.state, self.base, result)
