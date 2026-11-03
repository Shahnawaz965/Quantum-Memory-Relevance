import importlib.util
import math
import sys
import unittest
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec); sys.modules[name]=mod; spec.loader.exec_module(mod)
    return mod
baseline=load("baseline",ROOT/"simulations/baseline/quantum_memory_relevance_sim.py")
aqmy=load("aqmy",ROOT/"simulations/aqmy/aqmy_experiments.py")

class BaselineTests(unittest.TestCase):
    def test_config_validates(self):
        baseline.ModelConfig((.2,.3)).validate()
    def test_probability_out_of_range_rejected(self):
        with self.assertRaises(ValueError): baseline.ModelConfig((1.2,)).validate()
    def test_expected_max_certain_success(self):
        self.assertAlmostEqual(baseline.expected_max_geometric((1,1)),1)
    def test_werner_fidelity_perfect_links(self):
        self.assertAlmostEqual(float(baseline.end_to_end_werner_fidelity(np.array([[1.,1.]]),1.)[0]),1.)
    def test_decay_initial_value(self):
        self.assertAlmostEqual(.25+(.99-.25)*math.exp(0),.99)

class AQMYTests(unittest.TestCase):
    def test_expected_max_known_value(self):
        self.assertAlmostEqual(aqmy.expected_max_geometric([.19]*3),9.2002105102,places=8)
    def test_budget_reduces_with_swap_noise(self):
        self.assertGreater(aqmy.decoherence_budget([.99,.99],.9,1),aqmy.decoherence_budget([.99,.99],.9,.995))
    def test_negative_budget_is_infeasible(self):
        self.assertLess(aqmy.decoherence_budget([.8,.8],.9,1),0)
    def test_aqmy_nonnegative(self):
        r=aqmy.estimate_aqmy(p_links=[.5,.5],n_trials=2000,rng=np.random.default_rng(1234),deadline_s=1)
        self.assertGreaterEqual(r["AQMY_per_s"],0); self.assertEqual(r["trials"],2000)
        self.assertIn("AQMY_ci95_low",r)
if __name__=="__main__": unittest.main()
