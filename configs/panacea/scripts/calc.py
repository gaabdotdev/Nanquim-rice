#!/usr/bin/env python3
"""Safe calculator, unit conversion and cached currency rates for Nanquim."""
import ast
import json
import operator
import os
import sys
import time
import urllib.request

CACHE = os.path.expanduser("~/.cache/panacea/currency_rates.json")
OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
UNITS = {
    "temp": None,
    "length": {"m": 1.0, "km": 1000.0, "cm": 0.01, "mm": 0.001, "mi": 1609.344, "ft": 0.3048, "in": 0.0254},
    "mass": {"kg": 1.0, "g": 0.001, "lb": 0.45359237, "oz": 0.028349523125},
}


def fail(message):
    print(json.dumps({"ok": False, "error": message}))
    raise SystemExit(0)


def eval_node(node):
    if isinstance(node, ast.Expression):
        return eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](eval_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        left = eval_node(node.left)
        right = eval_node(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 12 or abs(left) > 1e6):
            raise ValueError("power too large")
        if isinstance(node.op, ast.Div) and right == 0:
            raise ValueError("division by zero")
        return OPS[type(node.op)](left, right)
    raise ValueError("unsupported expression")


def cmd_eval(expr):
    text = (expr or "").strip().replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**")
    if not text or len(text) > 200:
        fail("empty expression")
    try:
        tree = ast.parse(text, mode="eval")
        value = eval_node(tree)
    except Exception as exc:
        fail(str(exc))
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    print(json.dumps({"ok": True, "result": value}))


def convert_temp(value, src, dst):
    src, dst = src.lower(), dst.lower()
    if src == "c":
        celsius = value
    elif src == "f":
        celsius = (value - 32) * 5 / 9
    elif src == "k":
        celsius = value - 273.15
    else:
        raise ValueError("unknown temperature unit")
    if dst == "c":
        return celsius
    if dst == "f":
        return celsius * 9 / 5 + 32
    if dst == "k":
        return celsius + 273.15
    raise ValueError("unknown temperature unit")


def cmd_convert(kind, value, src, dst):
    try:
        number = float(value)
    except Exception:
        fail("invalid number")
    kind = (kind or "").lower()
    try:
        if kind == "temp":
            result = convert_temp(number, src, dst)
        else:
            table = UNITS.get(kind)
            if not table or src not in table or dst not in table:
                fail("unknown unit")
            result = number * table[src] / table[dst]
    except Exception as exc:
        fail(str(exc))
    print(json.dumps({"ok": True, "result": round(result, 6)}))


def load_rates():
    if os.path.exists(CACHE):
        try:
            with open(CACHE, encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data.get("rates"), dict) and data.get("fetched"):
                return data
        except Exception:
            pass
    return None


def fetch_rates():
    url = "https://open.er-api.com/v6/latest/USD"
    with urllib.request.urlopen(url, timeout=8) as response:
        payload = json.loads(response.read().decode("utf-8"))
    rates = payload.get("rates")
    if not isinstance(rates, dict) or "BRL" not in rates:
        raise RuntimeError("rates unavailable")
    data = {"base": "USD", "fetched": int(time.time()), "rates": rates, "source": "open.er-api.com"}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    os.replace(tmp, CACHE)
    return data


def cmd_fx(amount, src, dst):
    try:
        number = float(amount)
    except Exception:
        fail("invalid number")
    src, dst = src.upper(), dst.upper()
    cached = load_rates()
    fresh = cached and (time.time() - int(cached.get("fetched") or 0) < 6 * 3600)
    data = cached if fresh else None
    error = ""
    if data is None:
        try:
            data = fetch_rates()
        except Exception as exc:
            error = str(exc)
            data = cached
    if not data:
        fail(error or "rates unavailable")
    rates = data["rates"]
    if src not in rates or dst not in rates:
        fail("unknown currency")
    usd = number / float(rates[src])
    result = usd * float(rates[dst])
    print(json.dumps({
        "ok": True,
        "result": round(result, 4),
        "fetched": data.get("fetched"),
        "source": data.get("source"),
        "stale": bool(error),
        "warning": error,
    }))


def main():
    if len(sys.argv) < 2:
        fail("usage")
    cmd = sys.argv[1]
    if cmd == "eval" and len(sys.argv) >= 3:
        cmd_eval(sys.argv[2])
    elif cmd == "convert" and len(sys.argv) >= 6:
        cmd_convert(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif cmd == "fx" and len(sys.argv) >= 5:
        cmd_fx(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        fail("usage")


if __name__ == "__main__":
    main()
