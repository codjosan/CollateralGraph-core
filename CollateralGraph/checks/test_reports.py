from dataclasses import replace
from fractions import Fraction as Q
from unittest import TestCase

from collateralgraph.audit import check_exposure, check_liquidity, check_shock
from collateralgraph.reporting import exposure, shock, withdraw
from checks.support import certified


class InvestorMilestone(TestCase):
    def test_cyclic_asset_mix(self):
        b, s, cert = certified("mutual")
        report = exposure(b, s, cert)
        a, d = ("A","equity"), ("B","equity")
        expected = {(a,"GOLD"): Q(60,7), (a,"BOND"): Q(12,7),
                    (d,"GOLD"): Q(10,7), (d,"BOND"): Q(16,7)}
        self.assertEqual(report.by_asset, expected)
        check_exposure(b, s, cert, report)

    def test_no_phantom_assets(self):
        b, s, cert = certified("closed")
        result = exposure(b, s, cert)
        check_exposure(b, s, cert, result)
        self.assertEqual(result.investor_marks, {("C","equity"): 7})

    def test_price_shock(self):
        b, s, base = certified("mutual")
        _, stressed, cert = certified("mutual", s.bumped("GOLD", Q(1,2)))
        result = shock(b, s, stressed, base, cert)
        self.assertEqual(result.investor_change, {("A","equity"): Q(-30,7),
                                                 ("B","equity"): Q(-5,7)})
        check_shock(b, s, stressed, base, cert, result)

    def test_trigger_reassigns_wealth(self):
        b, s, base = certified("priority")
        _, after, cert = certified("priority", replace(s, events=("default",)))
        result = shock(b, s, after, base, cert)
        self.assertEqual(result.external_change, 0)
        self.assertEqual(result.investor_change[("Issuer","penalty")], 5)
        self.assertEqual(result.investor_change[("Issuer","junior")], -2)
        self.assertEqual(result.investor_change[("Fund","equity")], Q(-3,2))
        check_shock(b, s, after, base, cert, result)

    def test_derivative_repricing(self):
        b, s, base = certified("options")
        _, after, cert = certified("options", s.bumped("INDEX", Q(4,5)))
        result = shock(b, s, after, base, cert)
        self.assertEqual(result.investor_change, {("A","equity"): 5})
        check_shock(b, s, after, base, cert, result)

    def test_locked_feeder(self):
        b, s, cert = certified("locked")
        for day, amount in ((0, 1), (29, 1), (30, Q(151,4))):
            report = withdraw(b, s, day, cert)
            check_liquidity(b, s, day, cert, report)
            self.assertEqual(report.mark[("Feeder","equity")], 50)
            self.assertEqual(report.cash[("Feeder","equity")], amount)

    def test_zero_cash_cycle(self):
        b, s, cert = certified("bounded")
        report = withdraw(b, s, 30, cert)
        check_liquidity(b, s, 30, cert, report)
        self.assertEqual(sum(report.cash.values()), 0)
