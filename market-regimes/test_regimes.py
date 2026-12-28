"""Numerical, causal and benchmark checks for the state experiment."""
import json
from math import isfinite
import unittest

from regimes import Model, calibrate, experiment, fit, forward, paired, probabilities, simulate, variance_stream


class RegimeTests(unittest.TestCase):
    model = Model(.5, .1, .2, 1., 2.)

    def test_seed(self):
        self.assertEqual(simulate(3),simulate(3))
        self.assertNotEqual(simulate(3),simulate(4))

    def test_bayes_by_hand(self):
        # At zero the active likelihood is exactly half the quiet likelihood.
        a,b=list(forward([0.,0.],self.model))
        self.assertAlmostEqual(a,1/3)
        prior=2/3*.1+1/3*.8
        self.assertAlmostEqual(b,prior/(2-prior))

    def test_equal_variances(self):
        symmetric=Model(.5,.2,.2,1.,1.)
        self.assertEqual(list(forward([-.2,23.,-2.,0.],symmetric)),[.5]*4)

    def test_large_observation(self):
        values=list(forward([1000.,0.,0.,-1000.],self.model))
        self.assertTrue(all(isfinite(p) and 0<=p<=1 for p in values))
        self.assertLess(values[1],1.)

    def test_variance_window(self):
        self.assertEqual(list(variance_stream([10.,14.,14.,12.],2)),[0.,4.,0.,1.])

    def test_transition_boundaries(self):
        p=fit([([1.,1.],[0,0]),([3.,3.],[1,1])])
        self.assertEqual(p,Model(.5,1/3,1/3,1.,3.))

    def test_causality(self):
        training=[simulate(i,n=200) for i in range(5)]
        model, base=fit(training), calibrate(training,5)
        returns,_=simulate(99)
        expected=probabilities(returns,model,base)
        for t in (1,10,57,527):
            other=probabilities(returns[:t]+[1000.]*20,model,base)
            for m,p in expected.items():
                self.assertEqual(p[:t],other[m][:t])

    def test_variance_calibration_range(self):
        base=calibrate([simulate(0)],8)
        self.assertEqual(len(base.edges),19)
        self.assertTrue(all(0<p<1 for p in base.rates))

    def test_resampling(self):
        self.assertEqual(paired([{"HMM":{"brier":.2},"Rolling":{"brier":.2}}]*8),[0.]*3)

    def test_benchmark(self):
        data, rows=experiment()
        self.assertEqual(len(rows),600)
        self.assertEqual({r["seed"] for r in rows},set(range(100,140)))
        self.assertEqual(sum(b["n"] for b in data["reliability"]),39000)
        self.assertLess(data["cases"]["Main"]["diff"][2],0)
        self.assertGreater(data["cases"]["Scale shift"]["diff"][1],0)
        self.assertEqual(data["width"],5)
        json.dumps(data,allow_nan=False)


if __name__=="__main__":
    unittest.main()
