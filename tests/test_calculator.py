import json
from pathlib import Path
import unittest

import numpy as np

from calculator import calculate, read_system


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class CalculatorTests(unittest.TestCase):
    def test_examples(self):
        for name, mode, answer in [
            ("system_2x2.csv", "text", [1, 2]),
            ("system_3x3.csv", "text", [1, 2, -1]),
            ("sparse_3x3.txt", "sparse", [1, 2, -1]),
        ]:
            with self.subTest(name=name):
                text = (EXAMPLES / name).read_text(encoding="utf-8")
                result = calculate(dict(mode=mode, text=text, tol=1e-8, limit=5000))
                self.assertEqual(result["status"], "converged")
                np.testing.assert_allclose(result["x"], answer)
                np.testing.assert_allclose(result["ax"], result["b"])
                self.assertEqual(len(result["history"]), len(answer)+1)
                json.dumps(result, allow_nan=False)

    def test_grid_check(self):
        result = calculate(dict(mode="grid", side=20, vx=2, vy=1, tol=1e-8, limit=5000))
        self.assertEqual(result["n"], 400)
        self.assertEqual(result["nnz"], 1920)
        self.assertLessEqual(result["history"][-1], 1e-8 * result["normB"])
        self.assertLess(result["error"], 1e-8)

    def test_sparse_indices_and_duplicates(self):
        A, b = read_system("2\n1 1 4\n1 1 -2\n2 1 5\n2 2 3\n2 3 6", True)
        np.testing.assert_array_equal(A.toarray(), [[2, 0], [5, 3]])
        np.testing.assert_array_equal(b, [0, 6])

    def test_sparse_size_limit(self):
        A, b = read_system("40000\n1 1 1\n40000 40000 2\n40000 40001 3", True)
        self.assertEqual(A.format, "csr")
        self.assertEqual(A.nnz, 2)
        self.assertEqual(b[-1], 3)

    def test_incomplete_solution(self):
        case = dict(mode="text", tol=1e-8, limit=1)
        for text, expected in [("0 1 1\n2 0 0", "breakdown_denominator"), ("4 1 6\n2 3 8", "maxiter")]:
            result = calculate(dict(case, text=text))
            self.assertEqual(result["status"], expected)

    def test_invalid_input(self):
        for text, sparse in [("",False), ("1 2\n2 3",False), ("2 nan",False),
                             ("2\n0 1 5",True), ("2\n2 4 1",True), ("40001\n1 1 1",True)]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                read_system(text, sparse)
