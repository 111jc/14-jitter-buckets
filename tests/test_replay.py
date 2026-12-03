import itertools
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from replay import Trace, Timeline, choose, layouts, q95, synthetic


class ReplayTests(unittest.TestCase):
    def test_every_cut_mask_once(self):
        for n in range(1, 12):
            p = list(layouts(n))
            self.assertEqual(len(set(p)), 2 ** (n-1))
            self.assertTrue(all(sum(s) == n and min(s) > 0 for s in p))

    def test_literal_event_oracle(self):
        r = np.random.default_rng(100).uniform(size=(7, 2, 6))
        service = np.random.default_rng(110).uniform(.1, 1, (7, 6))
        post = np.arange(7) / 20
        tl = Timeline(Trace(r, service, post))
        for sizes in layouts(6):
            times, expo = tl.run(sizes)
            for t in range(7):
                ids = iter(range(6))
                groups = [list(itertools.islice(ids, k)) for k in sizes]
                # Independent suffix form of the serial critical path.
                expected = max(max(r[t, rank, i] for rank in range(2) for i in g)
                               + sum(service[t, len(h)-1] for h in groups[j:])
                               for j, g in enumerate(groups))
                self.assertAlmostEqual(times[t], expected + post[t])
                self.assertAlmostEqual(expo[t], expected-r[t].max())
        for invalid in [(), (0, 6), (2, 3), (7,)]:
            with self.assertRaises(ValueError):
                tl.run(invalid)

    def test_matched_means(self):
        low, high = (synthetic(771, 200, m) for m in ["smooth", "bursty"])
        for a, b in [(low.ready, high.ready), (low.service, high.service),
                     (low.ready.max(1), high.ready.max(1)), (low.post, high.post)]:
            np.testing.assert_allclose(a.mean(0), b.mean(0), rtol=0, atol=1e-12)
        self.assertGreater(high.ready[:, 1, 6].std(), low.ready[:, 1, 6].std())

    def test_two_tensor_witness_and_zero(self):
        # Ready early enough on 90/100 steps to favor fusion on average.
        ready = np.zeros((100, 2, 2))
        ready[-10:, 1, 1] = 5
        t = Trace(ready, np.tile([1., 1.5], (100, 1)), np.zeros(100))
        s, _, _ = choose(t, {"default": [2], "1": [1, 1]})
        self.assertEqual(s["tail"], (1, 1))
        self.assertEqual(s["empirical_mean"], (2,))
        z = synthetic(771, 100, "zero")
        s, _, _ = choose(z, {"default": [10], "10": [10]})
        self.assertEqual(s["tail"], s["mean_model"])
        self.assertEqual(q95([1]*95+[9]*5), 1)


if __name__ == "__main__":
    unittest.main()
