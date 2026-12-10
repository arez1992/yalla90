"""Offline checks for the distribution and chronological feature primitives."""
import unittest

import numpy as np

from evaluate import TeamHistory, calibrate_grid, grids, markets, normalize, scaled


class EvaluationTests(unittest.TestCase):
    def test_score_grid_and_calibration_preserve_marginals(self):
        joint = grids(np.array([[1.4, 1.1], [1.7, 0.8]]), np.array([-.12, -.1]))
        power = calibrate_grid(joint, np.array([[1, 1], [2, 0]]))
        self.assertGreaterEqual(power, .8)
        self.assertLessEqual(power, 1.2)
        calibrated = normalize(joint ** power)
        output = markets(calibrated)
        np.testing.assert_allclose(calibrated.sum(axis=(1, 2)), 1)
        np.testing.assert_allclose(output[:, :3].sum(axis=1), 1)
        np.testing.assert_allclose(output[:, 4], calibrated[:, 1:, 1:].sum(axis=(1, 2)))
        np.testing.assert_allclose(output[:, 3], 1 - (
            calibrated[:, 0, :3].sum(axis=1)
            + calibrated[:, 1, :2].sum(axis=1) + calibrated[:, 2, 0]))

    def test_preprocessing_uses_training_only(self):
        a, b = scaled(np.array([[0., 1.], [2., 1.]]), np.array([[100., 4.]]))
        np.testing.assert_array_equal(a[:, 1], [-1, 1])
        np.testing.assert_array_equal(b, [[1, 99, 3]])

    def test_same_day_rating_updates_are_batched(self):
        h = TeamHistory()
        m = {"hk": "A", "ak": "B", "hg": 2, "ag": 0}
        h.record_day([m, m])
        self.assertAlmostEqual(h.recent["A"][0][0], h.recent["A"][1][0])
        self.assertEqual(h.count["A"], 2)
