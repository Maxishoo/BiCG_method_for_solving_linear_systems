from pathlib import Path
import sys
import unittest

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import bicg as scipy_bicg, spsolve

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiments import build_system
from main import bicg


class BiCGTests(unittest.TestCase):
    def test_two_step_example(self):
        A = csr_matrix([[4.0, 1.0], [2.0, 3.0]])
        x, history, status = bicg(A, np.array([6.0, 8.0]), rtol=1e-12)
        self.assertEqual(status, "converged")
        self.assertEqual(len(history) - 1, 2)
        np.testing.assert_allclose(x, [1.0, 2.0], rtol=0, atol=1e-14)

    def test_nonsymmetric_system_against_independent_solvers(self):
        A, b, exact = build_system(8, 3.0, 0.7)
        self.assertGreater((A - A.T).nnz, 0)
        x, history, status = bicg(A, b, rtol=1e-10)
        reference, flag = scipy_bicg(A, b, rtol=1e-10, atol=0, maxiter=5000)
        self.assertEqual(flag, 0)
        self.assertEqual(status, "converged")
        self.assertLessEqual(np.linalg.norm(b - A.dot(x)), 1e-10 * np.linalg.norm(b))
        self.assertAlmostEqual(history[-1], np.linalg.norm(b - A.dot(x)))
        np.testing.assert_allclose(x, spsolve(A, b), rtol=1e-9, atol=1e-10)
        np.testing.assert_allclose(x, reference, rtol=1e-9, atol=1e-10)
        np.testing.assert_allclose(x, exact, rtol=1e-9, atol=1e-10)

    def test_zero_right_hand_side(self):
        A = csr_matrix([[4.0, 1.0], [2.0, 3.0]])
        x, history, status = bicg(A, np.zeros(2), x0=np.ones(2))
        np.testing.assert_array_equal(x, np.zeros(2))
        self.assertEqual(status, "converged")
        self.assertEqual(history, [0])

    def test_initial_guess_already_solves_system(self):
        A, b, exact = build_system(4)
        x, history, status = bicg(A, b, x0=exact)
        self.assertEqual(status, "converged")
        self.assertEqual(len(history), 1)
        np.testing.assert_array_equal(x, exact)
        A = csr_matrix([[4.0, 1.0], [2.0, 3.0]])
        guess = np.array([1.0 + 1e-6, 2.0])
        x, history, status = bicg(A, np.array([6.0, 8.0]), x0=guess, rtol=0, atol=1e-5)
        self.assertEqual(status, "converged")
        self.assertEqual(len(history), 1)
        np.testing.assert_array_equal(x, guess)

    def test_iteration_limit_is_not_success(self):
        A, b, exact = build_system(8, 3.0, 0.7)
        x, history, status = bicg(A, b, rtol=1e-14, maxiter=1)
        self.assertEqual(status, "maxiter")
        self.assertEqual(len(history), 2)
        self.assertGreater(np.linalg.norm(b - A.dot(x)), 1e-14 * np.linalg.norm(b))
        x, history, status = bicg(A, b, maxiter=0)
        self.assertEqual(status, "maxiter")
        self.assertEqual(len(history), 1)

    def test_genuine_breakdown_for_invertible_nonsymmetric_matrix(self):
        A = csr_matrix([[0.0, 1.0], [2.0, 0.0]])
        b = np.array([1.0, 0.0])
        x, history, status = bicg(A, b, rtol=1e-12)
        self.assertEqual(status, "breakdown_denominator")
        self.assertEqual(len(history), 1)
        self.assertTrue(np.all(np.isfinite(x)))
        self.assertGreater(np.linalg.norm(b - A.dot(x)), 1e-12 * np.linalg.norm(b))
        np.testing.assert_allclose(spsolve(A, b), [0.0, 1.0])

    def test_stencil_and_matrix_scaling(self):
        A, b, exact = build_system(3, 2.0, 1.0)
        h = 0.25
        self.assertEqual(A.format, "csr")
        self.assertEqual(A.nnz, 5 * 9 - 4 * 3)
        self.assertEqual(A[4, 4], 4 / h**2 + 3 / h + 1)
        self.assertEqual(A[4, 3], -1 / h**2 - 2 / h)
        self.assertEqual(A[4, 5], -1 / h**2)
        self.assertEqual(A[4, 1], -1 / h**2 - 1 / h)
        self.assertEqual(A[4, 7], -1 / h**2)
        self.assertEqual(A[2, 3], 0)
        self.assertEqual(A[3, 2], 0)
        for scale in (1e-9, 1e9):
            x, history, status = bicg(scale * A, scale * b, rtol=1e-10)
            self.assertEqual(status, "converged")
            np.testing.assert_allclose(x, exact, rtol=1e-9, atol=1e-10)


if __name__ == "__main__":
    unittest.main()
