"""Локальный калькулятор. Метод BiCG импортируем из main.py."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
from scipy.sparse import csr_matrix

from experiments import build_system
from main import bicg


WEB = Path(__file__).parent / "frontend"
PAGES = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}
MAX_BYTES = 8 * 1024 * 1024


def number(value, name, low=-1e30, high=1e30):
    try:
        v = float(str(value).strip().replace(",", ".").replace("−", "-"))
    except ValueError:
        raise ValueError(f"{name} — введите число.") from None
    if not low <= v <= high or 0 < abs(v) < 1e-100:
        raise ValueError(f"{name} — проверьте диапазон от {low} до {high} и порядок числа.")
    return v


def integer(value, name, low, high):
    v = number(value, name, low, high)
    if not v.is_integer():
        raise ValueError(f"{name} должно быть целым.")
    return int(v)


def read_system(text, sparse):
    # В каждой строке расширенной матрицы последний столбец соответствует b.
    lines = [line.strip() for line in text.strip().lstrip("\ufeff").splitlines() if line.strip()]
    if not lines:
        raise ValueError("Введите коэффициенты системы или выберите файл.")
    if sparse:
        n = integer(lines.pop(0), "Число неизвестных в первой строке", 1, 40000)
        if not 1 <= len(lines) <= 300000:
            raise ValueError("После размера укажите от 1 до 300 000 троек i j значение.")
    else:
        n = len(lines)
        if n > 500:
            raise ValueError("Для систем больше 500 × 500 выберите координатную запись.")

    rows, cols, values = [], [], []
    b = np.zeros(n)
    for i, line in enumerate(lines):
        parts = line.replace(";", " ").replace(",", " ").replace("|", " ").split()
        if sparse:
            if len(parts) != 3:
                raise ValueError(f"Строка {i+2} — нужны номер строки, номер столбца и значение.")
            row = integer(parts[0], f"Номер строки в записи {i+1}", 1, n) - 1
            col = integer(parts[1], f"Номер столбца в записи {i+1}", 1, n+1) - 1
            v = number(parts[2], f"Значение в записи {i+1}")
            if col == n:
                b[row] += v
            else:
                rows.append(row)
                cols.append(col)
                values.append(v)
        else:
            if len(parts) != n + 1:
                raise ValueError(f"Строка {i+1} содержит {len(parts)} чисел. Нужно {n} коэффициентов и одно значение b.")
            for j, part in enumerate(parts[:-1]):
                v = number(part, f"A[{i+1}, {j+1}]")
                if v:
                    rows.append(i)
                    cols.append(j)
                    values.append(v)
            b[i] = number(parts[-1], f"b[{i+1}]")

    A = csr_matrix((values, (rows, cols)), shape=(n, n))
    A.eliminate_zeros()
    return A, b


def calculate(params):
    tol = number(params["tol"], "Допуск", 1e-14, 1)
    limit = integer(params["limit"], "Ограничение итераций", 1, 5000)
    exact = None
    if params["mode"] == "grid":
        side = integer(params["side"], "Число узлов по стороне", 2, 200)
        vx = number(params["vx"], "Коэффициент переноса по x", 0, 1000)
        vy = number(params["vy"], "Коэффициент переноса по y", 0, 1000)
        A, b, exact = build_system(side, vx, vy)
    elif params["mode"] in ("text", "sparse") and isinstance(params["text"], str):
        A, b = read_system(params["text"], params["mode"] == "sparse")
    else:
        raise ValueError("Неизвестный формат системы.")

    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        x, history, status = bicg(A, b, rtol=tol, maxiter=limit)
        product = A.dot(x)
        norm_b = np.linalg.norm(b)
        if not np.all(np.isfinite(product)) or not np.isfinite(history[-1]):
            raise ValueError("Переполнение при расчёте. Проверьте масштаб коэффициентов.")
        # Невязку для нулевой правой части показываем только в абсолютном виде.
        result = {
            "status": status, "tol": tol, "n": len(b), "nnz": A.nnz,
            "symmetric": (A != A.T).nnz == 0,
            "bytes": A.data.nbytes + A.indices.nbytes + A.indptr.nbytes,
            "x": x.tolist(), "b": b.tolist(), "ax": product.tolist(),
            "history": list(map(float, history)), "normB": float(norm_b),
        }
        if exact is not None:
            result["error"] = float(np.linalg.norm(x - exact) / np.linalg.norm(exact))
        return result


class Calculator(BaseHTTPRequestHandler):
    def send_data(self, data, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path not in PAGES:
            self.send_error(404)
            return
        file = WEB / PAGES[path]
        self.send_data(file.read_bytes(), TYPES[file.suffix])

    def do_POST(self):
        if self.path != "/solve" or self.headers.get_content_type() != "application/json":
            self.send_error(400)
            return
        try:
            length = integer(self.headers.get("Content-Length"), "Число байтов", 1, MAX_BYTES)
            params = json.loads(self.rfile.read(length))
            if not isinstance(params, dict):
                raise ValueError("Нужны параметры системы.")
            result = calculate(params)
            data = json.dumps(result, allow_nan=False).encode()
        except (KeyError, ValueError) as error:
            self.send_data(json.dumps({"error": str(error)}).encode(), "application/json", 400)
            return
        self.send_data(data, "application/json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8770)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Calculator) as server:
        print(f"Калькулятор BiCG — http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
