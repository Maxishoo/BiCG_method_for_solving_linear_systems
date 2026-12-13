import numpy as np
from numpy.linalg import norm
from scipy.sparse import csr_matrix


def bicg(A, b, x0=None, rtol=1e-8, atol=0.0, maxiter=5000):
    norm_b = norm(b)
    if norm_b == 0:
        return np.zeros(len(b)), [0.0], "converged"

    x = np.zeros(len(b)) if x0 is None else x0.copy()
    r = b - A.dot(x)
    history = [norm(r)]
    tolerance = max(rtol * norm_b, atol)
    if history[0] <= tolerance:
        return x, history, "converged"

    AT = A.T.tocsr()
    r_tilde = r.copy()
    p = r.copy()
    p_tilde = r_tilde.copy()
    rho = np.dot(r_tilde, r)
    eps = np.finfo(float).eps

    for _ in range(maxiter):
        q = A.dot(p)
        q_tilde = AT.dot(p_tilde)
        denominator = np.dot(p_tilde, q)

        if not np.isfinite(rho) or not np.isfinite(denominator):
            return x, history, "nonfinite"
        if abs(rho) <= eps * norm(r_tilde) * norm(r):
            return x, history, "breakdown_rho"
        if abs(denominator) <= eps * norm(p_tilde) * norm(q):
            return x, history, "breakdown_denominator"

        alpha = rho / denominator
        x_new = x + alpha * p
        r = r - alpha * q
        r_tilde = r_tilde - alpha * q_tilde

        residual_norm = norm(b - A.dot(x_new))
        if not np.isfinite(residual_norm) or not np.isfinite(x_new).all():
            return x, history, "nonfinite"
        if not np.isfinite(r).all() or not np.isfinite(r_tilde).all():
            return x, history, "nonfinite"
        x = x_new
        history.append(residual_norm)
        if residual_norm <= tolerance:
            return x, history, "converged"

        rho_new = np.dot(r_tilde, r)
        beta = rho_new / rho
        p = r + beta * p
        p_tilde = r_tilde + beta * p_tilde
        rho = rho_new

    return x, history, "maxiter"


def main():
    A = csr_matrix([
        [4, -1,  0,  0, 0],
        [2,  5, -1,  0, 0],
        [0,  1,  3,  1, 0],
        [0,  0, -1,  4, 1],
        [0,  0,  0, -2, 3],
    ], dtype=float)
    b = np.array([2, 13, 2, 15, 0])
    x_exact = np.array([1, 2, -1, 3, 2], dtype=float)

    x, history, status = bicg(A, b)

    print("Решение BiCG:", x)
    print("Эталонное решение:", x_exact)
    print("Число итераций:", len(history) - 1)
    print(f"Норма невязки ‖b − Ax‖: {history[-1]:.2e}")
    print(f"Норма ошибки ‖x − x*‖: {norm(x - x_exact):.2e}")


if __name__ == "__main__":
    main()
