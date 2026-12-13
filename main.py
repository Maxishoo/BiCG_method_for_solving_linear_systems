import csv
import json
import platform
from pathlib import Path
from time import perf_counter

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import scipy
from scipy.sparse import diags


def bicg(A, b, x0=None, rtol=1e-8, atol=0.0, maxiter=5000):
    x = np.zeros_like(b) if x0 is None else x0.copy()
    norm_b = np.linalg.norm(b)
    if norm_b == 0:
        x = np.zeros_like(b)
    threshold = max(rtol * norm_b, atol)
    residual = b - A.dot(x)
    history = [np.linalg.norm(residual)]
    if history[-1] <= threshold:
        return x, history, "converged"

    shadow_residual = residual.copy()
    p = residual.copy()
    shadow_p = shadow_residual.copy()
    transpose = A.T.tocsr()
    eps = np.finfo(float).eps

    for _ in range(maxiter):
        rho = np.dot(shadow_residual, residual)
        if not np.isfinite(rho):
            return x, history, "nonfinite"
        if abs(rho) <= eps * np.linalg.norm(shadow_residual) * np.linalg.norm(residual):
            return x, history, "breakdown_rho"
        q = A.dot(p)
        shadow_q = transpose.dot(shadow_p)
        denominator = np.dot(shadow_p, q)
        if not np.isfinite(denominator):
            return x, history, "nonfinite"
        if abs(denominator) <= eps * np.linalg.norm(shadow_p) * np.linalg.norm(q):
            return x, history, "breakdown_denominator"

        alpha = rho / denominator
        next_x = x + alpha * p
        next_residual = residual - alpha * q
        next_shadow = shadow_residual - alpha * shadow_q
        true_norm = np.linalg.norm(b - A.dot(next_x))
        if (not np.isfinite(true_norm) or not np.all(np.isfinite(next_x))
                or not np.all(np.isfinite(next_residual)) or not np.all(np.isfinite(next_shadow))):
            return x, history, "nonfinite"
        x, residual, shadow_residual = next_x, next_residual, next_shadow
        history.append(true_norm)
        if true_norm <= threshold:
            return x, history, "converged"

        beta = np.dot(shadow_residual, residual) / rho
        p = residual + beta * p
        shadow_p = shadow_residual + beta * shadow_p
    return x, history, "maxiter"


def build_system(side, vx=2.0, vy=1.0):
    h = 1 / (side + 1)
    size = side * side
    west = np.full(size - 1, -1 / h**2 - vx / h)
    east = np.full(size - 1, -1 / h**2)
    # Между концом строки сетки и началом следующей связи нет.
    west[side - 1::side] = 0
    east[side - 1::side] = 0
    south = np.full(size - side, -1 / h**2 - vy / h)
    north = np.full(size - side, -1 / h**2)
    diagonal = np.full(size, 4 / h**2 + (vx + vy) / h + 1)
    A = diags([south, west, diagonal, east, north], [-side, -1, 0, 1, side], format="csr")
    A.eliminate_zeros()
    coordinates = np.arange(1, side + 1) * h
    sine = np.sin(np.pi * coordinates)
    exact = (np.outer(sine, sine)
             + 0.2 * np.outer(np.sin(2 * np.pi * coordinates), np.sin(3 * np.pi * coordinates))).ravel()
    return A, A.dot(exact), exact


def main():
    results = Path(__file__).resolve().parent / "results"
    results.mkdir(exist_ok=True)
    cases = [("baseline", 80, 2.0, 1.0, 1e-8)]
    for velocity in (0.5, 2.0, 10.0):
        cases.append(("convection", 80, velocity, velocity / 2, 1e-8))
    for side in (20, 40, 80, 120, 160, 200):
        cases.append(("size", side, 2.0, 1.0, 1e-8))
    for tolerance in (1e-4, 1e-6, 1e-8, 1e-10):
        cases.append(("tolerance", 80, 2.0, 1.0, tolerance))

    rows, curves, convergence_rows = [], [], []
    for experiment, side, vx, vy, tolerance in cases:
        A, b, exact = build_system(side, vx, vy)
        start = perf_counter()
        solution, history, status = bicg(A, b, rtol=tolerance)
        seconds = perf_counter() - start
        if status != "converged":
            raise RuntimeError(f"{experiment}, N={A.shape[0]}: {status}")
        norm_b = np.linalg.norm(b)
        row = {
            "experiment": experiment, "side": side, "unknowns": A.shape[0],
            "vx": vx, "vy": vy, "rtol": tolerance, "atol": 0.0, "maxiter": 5000,
            "iterations": len(history) - 1, "true_residual": history[-1],
            "relative_residual": history[-1] / norm_b,
            "relative_error": np.linalg.norm(solution - exact) / np.linalg.norm(exact),
            "nnz": A.nnz,
            "csr_bytes": A.data.nbytes + A.indices.nbytes + A.indptr.nbytes,
            "dense_bytes": 8 * A.shape[0]**2, "seconds": seconds, "status": status,
        }
        rows.append(row)
        if experiment == "baseline":
            baseline_exact = exact.reshape(side, side)
            baseline_solution = solution.reshape(side, side)
        if experiment == "convection":
            curves.append((f"v=({vx:g}, {vy:g})", np.asarray(history) / norm_b))
            for iteration, residual in enumerate(history):
                convergence_rows.append([f"v{vx:g}", vx, vy, iteration, residual, residual / norm_b])

    with (results / "summary.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (results / "convergence.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["case", "vx", "vy", "iteration", "true_residual", "relative_residual"])
        writer.writerows(convergence_rows)
    metadata = {
        "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
        "matplotlib": matplotlib.__version__, "machine": platform.machine(),
        "time_measurement": "One solve, including A.T and true residual checks; excludes matrix construction and plots.",
    }
    (results / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    # Для точного и численного полей используем общую цветовую шкалу.
    figure, axes = plt.subplots(1, 3, figsize=(12, 4), layout="constrained")
    fields = [baseline_exact, baseline_solution, np.abs(baseline_solution - baseline_exact)]
    for axis, field, title in zip(axes, fields, ["Точное решение", "BiCG", "Абсолютная ошибка"]):
        h = 1 / (baseline_exact.shape[0] + 1)
        image = axis.imshow(field, origin="lower", extent=(h / 2, 1 - h / 2, h / 2, 1 - h / 2))
        if title != "Абсолютная ошибка":
            image.set_clim(min(baseline_exact.min(), baseline_solution.min()),
                           max(baseline_exact.max(), baseline_solution.max()))
        axis.set(xlabel="x", ylabel="y", title=title)
        figure.colorbar(image, ax=axis, shrink=0.8)
    figure.savefig(results / "baseline_solution.png", dpi=160)
    plt.close(figure)

    figure, axis = plt.subplots(figsize=(7, 4.5), layout="constrained")
    for label, residuals in curves:
        axis.semilogy(np.maximum(residuals, np.finfo(float).tiny), label=label)
    axis.axhline(1e-8, color="black", linestyle="--", label="rtol = 10⁻⁸")
    axis.set(xlabel="Итерации", ylabel="‖b − Ax‖₂ / ‖b‖₂", title="Истинная относительная невязка")
    axis.grid(alpha=0.3)
    axis.legend()
    figure.savefig(results / "convergence.png", dpi=160)
    plt.close(figure)

    sizes = [row for row in rows if row["experiment"] == "size"]
    unknowns = [row["unknowns"] for row in sizes]
    figure, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    axes[0].loglog(unknowns, [row["seconds"] for row in sizes], "o-")
    axes[0].set(xlabel="Число неизвестных N", ylabel="Время, с", title="Время решения")
    axes[1].loglog(unknowns, [row["csr_bytes"] / 2**20 for row in sizes], "o-", label="CSR")
    axes[1].loglog(unknowns, [row["dense_bytes"] / 2**20 for row in sizes], "s--", label="Плотная float64")
    axes[1].set(xlabel="Число неизвестных N", ylabel="Память, МиБ", title="Хранение одной матрицы")
    axes[1].legend()
    for axis in axes:
        axis.grid(alpha=0.3)
    figure.savefig(results / "size_scaling.png", dpi=160)
    plt.close(figure)

    tolerances = [row for row in rows if row["experiment"] == "tolerance"]
    requested = [row["rtol"] for row in tolerances]
    figure, axis = plt.subplots(figsize=(7, 4.5), layout="constrained")
    axis.loglog(requested, [row["relative_error"] for row in tolerances], "o-", label="Ошибка решения")
    axis.loglog(requested, [row["relative_residual"] for row in tolerances], "s-", label="Невязка")
    axis.loglog(requested, requested, "k--", label="rtol")
    axis.invert_xaxis()
    axis.set(xlabel="Запрошенный rtol", ylabel="Относительная величина", title="Влияние допуска")
    axis.grid(alpha=0.3)
    axis.legend()
    figure.savefig(results / "tolerance_errors.png", dpi=160)
    plt.close(figure)

    print("Серия         N      Шаги   Отн. невязка   Отн. ошибка")
    for row in rows:
        print(f"{row['experiment']:11s} {row['unknowns']:6d} {row['iterations']:5d} "
              f"{row['relative_residual']:14.4e} {row['relative_error']:13.4e}")
    print(f"Результаты сохранены: {results}")


if __name__ == "__main__":
    main()
