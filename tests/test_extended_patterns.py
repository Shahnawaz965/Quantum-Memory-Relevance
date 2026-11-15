import importlib.util
import unittest
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("extended",ROOT/"simulations/extended/patterns_p1_p5.py")
extended=importlib.util.module_from_spec(spec)
spec.loader.exec_module(extended)

class ExtendedPatternTests(unittest.TestCase):
    def test_p1_profiles_have_same_mean(self):
        rows=extended.p1_link_heterogeneity(3000,123)
        self.assertEqual(len(rows),3)
        self.assertTrue(all(abs(r["arithmetic_mean_q"]-.19)<1e-12 for r in rows))

    def test_p2_returns_all_cutoffs_and_charges_restarts(self):
        rows=extended.p2_batch_age_gate(3000,456,cutoffs=(1,None))
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r["trials"]==3000 for r in rows))
        # Strict age gate should not use less generation time than no gate
        strict=next(r for r in rows if r["cutoff_rounds"]==1)
        no_gate=next(r for r in rows if r["cutoff_rounds"]=="none")
        self.assertGreaterEqual(strict["mean_elapsed_generation_rounds"],no_gate["mean_elapsed_generation_rounds"])

    def test_p3_stationary_mean_is_preserved(self):
        rows=extended.p3_markov_modulation(3000,789)
        self.assertEqual(len(rows),2)
        self.assertAlmostEqual(rows[1]["stationary_mean_q"],.19,places=10)

    def test_p4_allocations_sum_to_budget(self):
        rows=extended.p4_age_weighted_coherence(3000,321,total_tm_ms=150)
        alloc=rows[1]["coherence_allocations_ms"]
        self.assertAlmostEqual(sum(alloc),150,places=8)
        self.assertEqual(len(rows),2)

    def test_erlang_b_known_values_and_monotonicity(self):
        self.assertAlmostEqual(extended.erlang_b(1,1),.5)
        vals=[extended.erlang_b(c,2.0) for c in (1,2,4,8)]
        self.assertEqual(vals,sorted(vals,reverse=True))

    def test_p5_grid_and_arrival_accounting(self):
        rows=extended.p5_finite_slots(arrivals_per_rep=100,replications=2,seed=12,
                                     capacities=(1,2),arrival_rates=(25,100))
        self.assertEqual(len(rows),4)
        self.assertTrue(all(r["total_arrivals"]==200 for r in rows))
        self.assertTrue(all(0<=r["simulated_blocking"]<=1 for r in rows))

if __name__=="__main__":
    unittest.main()
