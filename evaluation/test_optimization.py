import unittest

import numpy as np

import optimize
from optimization_metrics import block_ci, stats


class OptimizationTests(unittest.TestCase):
    def test_grid_and_calibration_preserve_probability_mass(self):
        rates = np.array([[5., 1.], [1.5, 1.6]])
        rho = optimize.rho_limits(rates, -.4)
        probabilities = optimize.grid(rates, rho)
        calibrated = optimize.apply_calibration(probabilities, [1., 0., 0.])
        self.assertTrue(np.all(probabilities >= 0))
        np.testing.assert_allclose(probabilities.sum(axis=(1, 2)), 1.)
        np.testing.assert_allclose(probabilities, calibrated)

    def test_invalid_joint_distribution_is_rejected(self):
        with self.assertRaises(ValueError):
            optimize.normalize(np.array([[[1., -.01], [.01, 0.]]]))

    def test_outcome_selection_does_not_equal_draw_probability(self):
        forecasts = np.array([[.36, .35, .29, .5, .5, 1, 1]])
        measures, _ = stats(forecasts, np.array([[1, 1]]))
        self.assertEqual(measures["draw_recall"], 0.)
        self.assertAlmostEqual(measures["draw_ece"], .65)
        self.assertEqual(measures["exact"], 1.)

    def test_paired_bootstrap_keeps_constant_difference(self):
        np.testing.assert_allclose(block_ci(np.array([-.01, -.01, -.01]),
                                           ["2019-01-01", "2019-01-02", "2019-02-01"]),
                                   [-.01, -.01])


if __name__ == "__main__":
    unittest.main()
