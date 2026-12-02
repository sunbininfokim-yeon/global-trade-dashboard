import unittest

from macro_monitor.cpi.vehicle_scenarios import AUTO, INS, NEW, PARTS, REPAIR, USED, scan

JAN, FEB, MAR, APR, MAY = ("2026-01", "2026-02", "2026-03", "2026-04", "2026-05")
BROAD, RESIDUAL, COST = "vehicle_broadening_watch", "insurance_residual_watch", "ownership_cost_watch"


def point(month, *, mom=None, spike=(), state="no_defined_pattern", baseline=0.1):
    return month, {k: {"mom_pct": (mom or {}).get(k, 0.0), "positive_spike": k in spike,
                       "prior_3m_mom_pct": baseline, "avg_3m_mom_pct": baseline} for k in AUTO}, state


def rows(timeline, month):
    return {e["scenario_id"]: e for e in scan(timeline, month)["cases"]}


class VehicleScenariosTests(unittest.TestCase):
    def test_new_car_follow_up_no_lookahead_and_reuses_event_id(self):
        timeline = [
            point(JAN, mom={NEW: 1}, spike=(NEW,)),
            point(FEB, mom={NEW: .4, USED: .2}, spike=(NEW,)),
            point(MAR, mom={USED: .5, PARTS: .7}),
        ]
        start = rows(timeline, JAN)[BROAD]
        self.assertEqual((start["status"], start["horizon_end_month"]), ("opened", APR))
        self.assertEqual((rows(timeline, FEB)[BROAD]["id"], rows(timeline, FEB)[BROAD]["status"]),
                         (start["id"], "monitoring"))
        out = rows(timeline, MAR)[BROAD]
        self.assertEqual((out["id"], out["status"], out["ended_month"]), (start["id"], "observed", MAR))
        self.assertEqual(scan(timeline, JAN), scan(timeline[:1], JAN))
        self.assertEqual(rows([point(JAN, mom={NEW: 1, USED: .3, REPAIR: .3}, spike=(NEW,))], JAN), {})

    def test_two_weak_months_release_and_missing_does_not_count(self):
        start = point(JAN, mom={NEW: 1}, spike=(NEW,))
        self.assertEqual(rows([start, point(FEB), point(MAR)], MAR)[BROAD]["status"], "invalidated")
        missing = (MAR, {}, "insufficient_data")
        timeline = [start, point(FEB), missing, point(APR)]
        self.assertEqual(rows(timeline, MAR)[BROAD]["status"], "awaiting_data")
        end = rows(timeline, APR)[BROAD]
        self.assertEqual((end["status"], end["months_checked"], end["missing_months"]),
                         ("expired_insufficient_data", 2, [MAR]))
        equal = [start] + [point(m, mom={NEW: .2}) for m in (FEB, MAR, APR)]
        self.assertEqual(rows(equal, APR)[BROAD]["status"], "expired_unconfirmed")

    def test_residual_requires_cooling_and_breaks_on_rebound(self):
        residual = point(JAN, mom={INS: 2}, spike=(INS,), state="possible_residual_insurance_pressure")
        self.assertEqual(rows([residual, point(FEB)], FEB)[RESIDUAL]["status"], "monitoring")
        self.assertEqual(rows([residual, point(FEB), point(MAR)], MAR)[RESIDUAL]["status"], "observed")
        renewed = point(FEB, mom={REPAIR: 2}, spike=(REPAIR,))
        self.assertEqual(rows([residual, renewed], FEB)[RESIDUAL]["status"], "invalidated")
        self.assertEqual(rows([point(JAN, mom={INS: 2}, spike=(INS,), state="insurance_spike_unresolved")], JAN), {})

    def test_joint_costs_are_tracked_and_continuous_trigger_does_not_restart(self):
        def joint(month):
            return point(month, mom={INS: 1, REPAIR: .6}, spike=(INS,))
        sequence = [joint(JAN), joint(FEB), joint(MAR), point(APR), joint(MAY)]
        self.assertEqual(rows(sequence, JAN)[COST]["status"], "opened")
        self.assertEqual(rows(sequence, FEB)[COST]["status"], "observed")
        self.assertNotIn(COST, rows(sequence, MAR))
        self.assertEqual(rows(sequence, MAY)[COST]["origin_month"], MAY)
        self.assertEqual(rows([joint(JAN), point(FEB), point(MAR)], MAR)[COST]["status"], "invalidated")
