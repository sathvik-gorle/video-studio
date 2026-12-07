"""Safe math-expression evaluator for template args (no Python eval/exec, no manim import).

Template args come from the spec, which may be written by an LLM from untrusted documents, so an
expression like "x**2 - 3*sin(x)" is parsed with `ast` and interpreted by walking a whitelist of node types:
numbers, the declared variables, + - * / // % ** (and unary +/-), and calls of whitelisted math functions
with positional args. Anything else (attributes, subscripts, lambdas, comprehensions, strings, keywords,
names outside the whitelist) is refused at parse time. All numbers are floats, so `9**9**9` overflows to
inf/raises instead of building a huge integer.
"""
import ast
import math
import operator

import numpy as np

MAX_LEN = 300
MAX_NODES = 200

FUNCS = {k: getattr(np, k) for k in ("sin", "cos", "tan", "exp", "log", "sqrt", "abs", "tanh", "arctan", "sinh",
                                      "cosh", "floor", "ceil", "sign", "log2", "log10", "arcsin", "arccos")}
FUNCS.update({"ln": np.log, "relu": lambda x: np.maximum(0.0, x), "sigmoid": lambda x: 1 / (1 + np.exp(-x)),
              "max": np.maximum, "min": np.minimum, "maximum": np.maximum, "minimum": np.minimum})
CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}

_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
_UN = {ast.USub: operator.neg, ast.UAdd: operator.pos}


class MathError(ValueError):
    pass


def parse(expr, vars=("x",)):
    """Validate and return the AST body of expr; raises MathError for anything outside plain math."""
    if not isinstance(expr, (str, int, float)) or isinstance(expr, bool):
        raise MathError(f"expression must be a string, got {type(expr).__name__}")
    s = str(expr).replace("^", "**").strip()
    if not s or len(s) > MAX_LEN:
        raise MathError(f"expression empty or longer than {MAX_LEN} chars")
    try:
        tree = ast.parse(s, mode="eval")
    except SyntaxError as e:
        raise MathError(f"not a math expression: {s[:80]!r} ({e.msg})") from None
    n = 0
    for node in ast.walk(tree):
        n += 1
        if n > MAX_NODES:
            raise MathError("expression too complex")
        if isinstance(node, (ast.Expression, ast.Load)) or type(node) in _BIN or type(node) in _UN:
            continue
        if isinstance(node, ast.BinOp) or isinstance(node, ast.UnaryOp):
            if type(node.op) not in _BIN and type(node.op) not in _UN:
                raise MathError(f"operator {type(node.op).__name__} not allowed")
            continue
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise MathError(f"only numbers allowed, got {node.value!r:.40}")
            continue
        if isinstance(node, ast.Name):
            if node.id not in vars and node.id not in CONSTS and node.id not in FUNCS:
                raise MathError(f"unknown name '{node.id}' (allowed: {', '.join(list(vars) + sorted(CONSTS) + sorted(FUNCS))})")
            continue
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in FUNCS or node.keywords:
                raise MathError("only calls like sin(x) to whitelisted math functions are allowed")
            continue
        raise MathError(f"'{type(node).__name__}' not allowed in a math expression")
    return tree.body


def _ev(node, env):
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.Name):
        return env[node.id] if node.id in env else CONSTS[node.id]
    if isinstance(node, ast.BinOp):
        return _BIN[type(node.op)](_ev(node.left, env), _ev(node.right, env))
    if isinstance(node, ast.UnaryOp):
        return _UN[type(node.op)](_ev(node.operand, env))
    if isinstance(node, ast.Call):
        return FUNCS[node.func.id](*[_ev(a, env) for a in node.args])
    raise MathError(f"cannot evaluate {type(node).__name__}")   # unreachable after parse()


def make_fn(expr, vars=("x",)):
    """Compile expr into f(*values) -> float, interpreting the validated AST (no eval)."""
    vars = tuple(vars)
    body = parse(expr, vars)

    def f(*a):
        with np.errstate(all="ignore"):
            try:
                return float(_ev(body, dict(zip(vars, (float(v) for v in a)))))
            except (OverflowError, ZeroDivisionError, ValueError):
                return float("nan")
    return f
