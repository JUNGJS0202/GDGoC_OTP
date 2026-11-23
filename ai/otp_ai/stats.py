"""B단계: 데이터 분석 과제의 '정해진 연산'을 우리 코드로 계산한다 (모델에게 숫자를 맡기지 않음).

의존성 없음(표준 라이브러리만): 과제 데이터는 작은 표(최대 MAX_DATA_ROWS행)라 numpy 없이도 충분하다.
p값에 필요한 t·F·카이제곱 분포는 정칙화 불완전 베타·감마 함수(연분수·급수)로 계산한다.

연산 문자열(추출 때 문항마다 `ops`로 받음):
  describe(col=x)                 기술 통계 (n, 평균, 표준편차(표본), 최소, Q1, 중앙값, Q3, 최대)
  group_mean(y=x, by=g)           그룹별 n·평균·표준편차
  pearson(x=a, y=b)               피어슨 상관 r, t, p
  spearman(x=a, y=b)              스피어먼 순위 상관 ρ, p (t 근사)
  ols(y=y, x=[a, b])              최소제곱 회귀: 계수·표준오차·t·p, R², 수정 R², F, p
  ttest(y=x, by=g)                독립 두 표본 t검정 (Welch, 등분산 가정 결과도 같이)
  paired_t(a=x1, b=x2)            대응 t검정
  chi2(a=g1, b=g2)                카이제곱 독립성 검정 (기대도수 최소값 포함)
  error(col=x, true=9.81)         실험 보고서: 측정 평균의 표준오차·이론값 대비 절대·상대 오차(%)
결과는 {"op", "args", "values": [{"label", "value"}...], "text"} — values는 채점·점검(학생 수치 대조)에만 쓰고 레슨에는 쓰지 않는다.
"""
from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass

# ------------------------------------------------------------------ 특수 함수


def _betacf(a: float, b: float, x: float) -> float:
    """정칙화 불완전 베타의 연분수 (Lentz, Numerical Recipes 6.4)."""
    tiny, eps = 1e-300, 3e-16
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """정칙화 불완전 베타 함수 I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * _betacf(b, a, 1 - x) / b


def gammaq(a: float, x: float) -> float:
    """정칙화 위쪽 불완전 감마 Q(a, x) = 1 − P(a, x)."""
    if x <= 0:
        return 1.0
    if x < a + 1:   # 급수
        s = term = 1.0 / a
        n = a
        for _ in range(1000):
            n += 1
            term *= x / n
            s += term
            if abs(term) < abs(s) * 1e-16:
                break
        return 1.0 - s * math.exp(-x + a * math.log(x) - math.lgamma(a))
    tiny = 1e-300   # 연분수
    b = x + 1 - a
    c, d = 1 / tiny, 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        de = d * c
        h *= de
        if abs(de - 1) < 1e-16:
            break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h


def t_pvalue(t: float, df: float) -> float:
    """양측 p값."""
    if df <= 0 or t != t:
        return float("nan")
    return betainc(df / 2, 0.5, df / (df + t * t))


def f_pvalue(f: float, d1: float, d2: float) -> float:
    if f <= 0:
        return 1.0
    return betainc(d2 / 2, d1 / 2, d2 / (d2 + d1 * f))


def chi2_pvalue(x: float, df: float) -> float:
    return gammaq(df / 2, x / 2)


# ------------------------------------------------------------------ 표 → 열


def _num(v: str) -> float | None:
    s = (v or "").strip().replace(",", "")
    if not s or s.upper() in ("NA", "NAN", "NULL", "-"):
        return None
    try:
        x = float(s)
    except ValueError:
        return None
    return x if x == x and abs(x) != float("inf") else None


class StatsError(ValueError):
    pass


def _col_index(header: list[str], name: str) -> int:
    names = [h.strip() for h in header]
    if name in names:
        return names.index(name)
    low = [h.lower() for h in names]
    if name.lower() in low:
        return low.index(name.lower())
    raise StatsError(f"열 '{name}'이(가) 데이터에 없습니다 (열: {', '.join(names[:12])}).")


_EXPR_CHARS = re.compile(r"[-+*/^()]")
_FUNCS = {"sqrt": math.sqrt, "log": math.log, "ln": math.log, "exp": math.exp, "abs": abs}
_CONSTS = {"pi": math.pi, "π": math.pi, "e": math.e}


def expr_columns(expr: str, header: list[str]) -> list[str]:
    """식에 쓰인 열 이름 (상수·함수 이름 제외)."""
    import ast
    try:
        tree = ast.parse(expr.replace("^", "**").replace("π", "pi"), mode="eval")
    except SyntaxError as e:
        raise StatsError(f"식을 읽을 수 없습니다: {expr}") from e
    names = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id not in _FUNCS and n.id not in _CONSTS]
    for n in names:
        _col_index(header, n)
    return names


def _eval_expr(expr: str, env: dict[str, float]) -> float:
    """사칙연산·거듭제곱·sqrt/log/exp/abs·pi만 허용하는 계산기 (eval 안 씀)."""
    import ast
    import operator as o
    ops = {ast.Add: o.add, ast.Sub: o.sub, ast.Mult: o.mul, ast.Div: o.truediv, ast.Pow: o.pow}

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.Name):
            if n.id in _CONSTS:
                return _CONSTS[n.id]
            return env[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ev(n.operand)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and len(n.args) == 1:
            return float(_FUNCS[n.func.id](ev(n.args[0])))
        raise StatsError("식에 쓸 수 없는 요소가 있습니다 (사칙연산·^·sqrt·log·exp·abs·pi만).")
    return ev(ast.parse(expr.replace("^", "**").replace("π", "pi"), mode="eval"))


def numeric(header, rows, name) -> list[float | None]:
    """열 하나의 수. 열 이름이 아니고 연산 기호가 있으면 행마다 계산한 식 (예: 4*pi^2*L/T^2)."""
    try:
        j = _col_index(header, name)
        return [_num(r[j]) for r in rows]
    except StatsError:
        if not _EXPR_CHARS.search(name):
            raise
    cols = expr_columns(name, header)
    idx = {c: _col_index(header, c) for c in cols}
    out: list[float | None] = []
    for r in rows:
        env = {c: _num(r[j]) for c, j in idx.items()}
        if any(v is None for v in env.values()):
            out.append(None)
            continue
        try:
            v = _eval_expr(name, env)
            out.append(v if v == v and abs(v) != float("inf") else None)
        except (ZeroDivisionError, ValueError, OverflowError):
            out.append(None)
    return out


def labels(header, rows, name) -> list[str | None]:
    j = _col_index(header, name)
    return [(r[j].strip() or None) if r[j].strip().upper() not in ("NA", "NAN", "NULL") else None for r in rows]


def _pairs(*cols):
    return [t for t in zip(*cols) if all(v is not None for v in t)]


# ------------------------------------------------------------------ 연산


def _quantile(xs: list[float], q: float) -> float:
    """선형 보간 사분위 (numpy·R 기본 type 7)."""
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo = math.floor(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def describe(xs: list[float | None]) -> dict:
    v = [x for x in xs if x is not None]
    if len(v) < 2:
        raise StatsError("값이 2개보다 적습니다.")
    return {"n": len(v), "missing": len(xs) - len(v), "mean": statistics.fmean(v), "sd": statistics.stdev(v),
            "min": min(v), "q1": _quantile(v, 0.25), "median": statistics.median(v), "q3": _quantile(v, 0.75), "max": max(v)}


def pearson(x, y) -> dict:
    p = _pairs(x, y)
    n = len(p)
    if n < 3:
        raise StatsError("짝지은 값이 3개보다 적습니다.")
    xs, ys = [a for a, _ in p], [b for _, b in p]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxy = sum((a - mx) * (b - my) for a, b in p)
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    if sxx == 0 or syy == 0:
        raise StatsError("한 열의 값이 모두 같아 상관을 계산할 수 없습니다.")
    r = sxy / math.sqrt(sxx * syy)
    t = r * math.sqrt((n - 2) / max(1e-300, 1 - r * r))
    return {"n": n, "r": r, "t": t, "df": n - 2, "p": t_pvalue(t, n - 2)}


def _ranks(v: list[float]) -> list[float]:
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y) -> dict:
    p = _pairs(x, y)
    res = pearson(_ranks([a for a, _ in p]), _ranks([b for _, b in p]))
    return {"n": res["n"], "rho": res["r"], "t": res["t"], "df": res["df"], "p": res["p"]}


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """가우스 소거(부분 피벗)."""
    n = len(a)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[piv][c]) < 1e-12:
            raise StatsError("설명 변수끼리 완전히 겹쳐(다중공선성) 회귀를 풀 수 없습니다.")
        m[c], m[piv] = m[piv], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                for k in range(c, n + 1):
                    m[r][k] -= f * m[c][k]
    return [m[i][n] / m[i][i] for i in range(n)]


def _inverse(a: list[list[float]]) -> list[list[float]]:
    n = len(a)
    cols = [_solve(a, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def ols(y, xs: dict[str, list[float | None]]) -> dict:
    names = list(xs)
    rows = _pairs(y, *[xs[k] for k in names])
    n, k = len(rows), len(names) + 1
    if n <= k:
        raise StatsError("관측 수가 계수 수보다 적습니다.")
    X = [[1.0] + list(r[1:]) for r in rows]
    Y = [r[0] for r in rows]
    xtx = [[sum(X[i][a] * X[i][b] for i in range(n)) for b in range(k)] for a in range(k)]
    xty = [sum(X[i][a] * Y[i] for i in range(n)) for a in range(k)]
    beta = _solve(xtx, xty)
    fit = [sum(b * x for b, x in zip(beta, row)) for row in X]
    sse = sum((yy - f) ** 2 for yy, f in zip(Y, fit))
    my = statistics.fmean(Y)
    sst = sum((yy - my) ** 2 for yy in Y)
    df = n - k
    s2 = sse / df
    inv = _inverse(xtx)
    coefs = []
    for i, nm in enumerate(["(절편)"] + names):
        se = math.sqrt(max(0.0, s2 * inv[i][i]))
        t = beta[i] / se if se else float("inf")
        coefs.append({"name": nm, "b": beta[i], "se": se, "t": t, "p": t_pvalue(t, df) if se else 0.0})
    r2 = 1 - sse / sst if sst else float("nan")
    adj = 1 - (1 - r2) * (n - 1) / df
    f = ((sst - sse) / (k - 1)) / s2 if k > 1 and s2 else float("nan")
    return {"n": n, "coefs": coefs, "r2": r2, "adj_r2": adj, "F": f, "df_model": k - 1, "df_resid": df,
            "p_F": f_pvalue(f, k - 1, df) if f == f else float("nan")}


def ttest_ind(a: list[float], b: list[float]) -> dict:
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        raise StatsError("한 그룹의 값이 2개보다 적습니다.")
    ma, mb = statistics.fmean(a), statistics.fmean(b)
    va, vb = statistics.variance(a), statistics.variance(b)
    se = math.sqrt(va / na + vb / nb)
    tw = (ma - mb) / se
    dfw = (va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    sp = ((na - 1) * va + (nb - 1) * vb) / (na + nb - 2)
    tp = (ma - mb) / math.sqrt(sp * (1 / na + 1 / nb))
    return {"n_a": na, "n_b": nb, "mean_a": ma, "mean_b": mb, "sd_a": math.sqrt(va), "sd_b": math.sqrt(vb), "diff": ma - mb,
            "t": tw, "df": dfw, "p": t_pvalue(tw, dfw), "t_pooled": tp, "df_pooled": na + nb - 2,
            "p_pooled": t_pvalue(tp, na + nb - 2)}


def ttest_paired(a, b) -> dict:
    p = _pairs(a, b)
    d = [x - y for x, y in p]
    n = len(d)
    if n < 2:
        raise StatsError("짝지은 값이 2개보다 적습니다.")
    md, sd = statistics.fmean(d), statistics.stdev(d)
    t = md / (sd / math.sqrt(n)) if sd else float("inf")
    return {"n": n, "mean_diff": md, "sd_diff": sd, "t": t, "df": n - 1, "p": t_pvalue(t, n - 1) if sd else 0.0}


def chi2_indep(a: list[str | None], b: list[str | None]) -> dict:
    p = _pairs(a, b)
    ra, rb = sorted({x for x, _ in p}), sorted({y for _, y in p})
    if len(ra) < 2 or len(rb) < 2:
        raise StatsError("범주가 2개보다 적습니다.")
    obs = {(x, y): 0 for x in ra for y in rb}
    for x, y in p:
        obs[(x, y)] += 1
    n = len(p)
    rs = {x: sum(obs[(x, y)] for y in rb) for x in ra}
    cs = {y: sum(obs[(x, y)] for x in ra) for y in rb}
    chi = 0.0
    emin = float("inf")
    for x in ra:
        for y in rb:
            e = rs[x] * cs[y] / n
            emin = min(emin, e)
            chi += (obs[(x, y)] - e) ** 2 / e
    df = (len(ra) - 1) * (len(rb) - 1)
    return {"n": n, "chi2": chi, "df": df, "p": chi2_pvalue(chi, df), "min_expected": emin, "rows": ra, "cols": rb}


# ------------------------------------------------------------------ 연산 문자열 → 계산 표

OPS = ("describe", "group_mean", "pearson", "spearman", "ols", "ttest", "paired_t", "chi2", "error")
_OP = re.compile(r"^\s*(\w+)\s*\((.*)\)\s*$", re.S)
_ARG = re.compile(r"(\w+)\s*=\s*(\[[^\]]*\]|[^,]+)")


@dataclass
class Op:
    name: str
    args: dict


def parse_op(s: str) -> Op:
    """'ols(y=score, x=[hours, sleep])' → Op('ols', {'y': 'score', 'x': ['hours', 'sleep']})."""
    m = _OP.match(s or "")
    if not m or m.group(1).lower() not in OPS:
        raise StatsError(f"모르는 연산: {s!r}")
    args = {}
    for k, v in _ARG.findall(m.group(2)):
        v = v.strip()
        args[k.lower()] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()] if v.startswith("[") \
            else v.strip("'\"")
    return Op(m.group(1).lower(), args)


def _r(x: float, d: int = 4) -> float:
    return float(f"{x:.{d}g}") if x == x and abs(x) != float("inf") else x


def compute(op: Op | str, header: list[str], rows: list[list[str]]) -> dict:
    """연산 하나 → 계산 표. values: 학생 글의 수치와 대조할 (이름, 값) 목록."""
    if isinstance(op, str):
        op = parse_op(op)
    a = op.args
    V: list[tuple[str, float]] = []
    if op.name == "describe":
        c = a.get("col") or a.get("x") or a.get("y")
        d = describe(numeric(header, rows, c))
        V = [(f"{c} {k}", v) for k, v in d.items() if k != "missing"]
        text = f"{c}: n={d['n']}, 평균 {_r(d['mean'])}, 표준편차 {_r(d['sd'])}, 중앙값 {_r(d['median'])}, 사분위 {_r(d['q1'])}~{_r(d['q3'])}"
    elif op.name == "group_mean":
        y, g = a["y"], a["by"]
        ys, gs = numeric(header, rows, y), labels(header, rows, g)
        groups: dict[str, list[float]] = {}
        for v, k in _pairs(ys, gs):
            groups.setdefault(k, []).append(v)
        parts = []
        for k in sorted(groups):
            vs = groups[k]
            m = statistics.fmean(vs)
            sd = statistics.stdev(vs) if len(vs) > 1 else 0.0
            V += [(f"{y} 평균 ({g}={k})", m), (f"{y} 표준편차 ({g}={k})", sd), (f"n ({g}={k})", len(vs))]
            parts.append(f"{k}: n={len(vs)}, 평균 {_r(m)}, 표준편차 {_r(sd)}")
        text = f"{y}의 {g}별 " + "; ".join(parts)
    elif op.name in ("pearson", "spearman"):
        x, y = a["x"], a["y"]
        d = (pearson if op.name == "pearson" else spearman)(numeric(header, rows, x), numeric(header, rows, y))
        key = "r" if op.name == "pearson" else "rho"
        V = [(f"{op.name} {key}({x}, {y})", d[key]), ("t", d["t"]), ("p", d["p"]), ("n", d["n"])]
        text = f"{op.name}({x}, {y}): {key}={_r(d[key])}, t={_r(d['t'])}, df={d['df']}, p={_r(d['p'], 3)}, n={d['n']}"
    elif op.name == "ols":
        y = a["y"]
        xs = a["x"] if isinstance(a["x"], list) else [a["x"]]
        d = ols(numeric(header, rows, y), {x: numeric(header, rows, x) for x in xs})
        for c in d["coefs"]:
            V += [(f"계수 {c['name']}", c["b"]), (f"표준오차 {c['name']}", c["se"]), (f"t {c['name']}", c["t"]), (f"p {c['name']}", c["p"])]
        V += [("R²", d["r2"]), ("수정 R²", d["adj_r2"]), ("F", d["F"]), ("n", d["n"])]
        text = (f"OLS {y} ~ {' + '.join(xs)} (n={d['n']}): "
                + ", ".join(f"{c['name']} {_r(c['b'])} (SE {_r(c['se'])}, t {_r(c['t'])}, p {_r(c['p'], 3)})" for c in d["coefs"])
                + f"; R² {_r(d['r2'])}, 수정 R² {_r(d['adj_r2'])}, F {_r(d['F'])} (p {_r(d['p_F'], 3)})")
    elif op.name == "ttest":
        y, g = a["y"], a["by"]
        ys, gs = numeric(header, rows, y), labels(header, rows, g)
        groups = {}
        for v, k in _pairs(ys, gs):
            groups.setdefault(k, []).append(v)
        ks = sorted(groups)
        if a.get("groups"):
            ks = [k for k in ks if k in a["groups"]]
        if len(ks) != 2:
            raise StatsError(f"'{g}'의 그룹이 2개가 아닙니다 ({len(ks)}개). groups=[…]로 두 그룹을 고르세요.")
        d = ttest_ind(groups[ks[0]], groups[ks[1]])
        V = [(f"평균 {ks[0]}", d["mean_a"]), (f"평균 {ks[1]}", d["mean_b"]), ("평균 차", d["diff"]), ("t (Welch)", d["t"]),
             ("df (Welch)", d["df"]), ("p (Welch)", d["p"]), ("t (등분산)", d["t_pooled"]), ("p (등분산)", d["p_pooled"])]
        text = (f"t검정 {y} by {g} ({ks[0]} vs {ks[1]}): 평균 {_r(d['mean_a'])} vs {_r(d['mean_b'])}, "
                f"Welch t={_r(d['t'])}, df={_r(d['df'])}, p={_r(d['p'], 3)}; 등분산 t={_r(d['t_pooled'])}, p={_r(d['p_pooled'], 3)}")
    elif op.name == "paired_t":
        x1, x2 = a["a"], a["b"]
        d = ttest_paired(numeric(header, rows, x1), numeric(header, rows, x2))
        V = [("평균 차", d["mean_diff"]), ("t", d["t"]), ("df", d["df"]), ("p", d["p"]), ("n", d["n"])]
        text = f"대응 t검정 {x1} − {x2}: 평균 차 {_r(d['mean_diff'])}, t={_r(d['t'])}, df={d['df']}, p={_r(d['p'], 3)}"
    elif op.name == "chi2":
        g1, g2 = a["a"], a["b"]
        d = chi2_indep(labels(header, rows, g1), labels(header, rows, g2))
        V = [("카이제곱", d["chi2"]), ("df", d["df"]), ("p", d["p"]), ("n", d["n"])]
        text = (f"카이제곱 독립성 {g1} × {g2}: χ²={_r(d['chi2'])}, df={d['df']}, p={_r(d['p'], 3)}, "
                f"최소 기대도수 {_r(d['min_expected'])}")
    elif op.name == "error":   # B단계 실험 보고서: 측정값 평균과 이론값의 차이
        c = a.get("col") or a.get("x")
        try:
            true = float(str(a.get("true", "")).replace("−", "-"))
        except ValueError:
            raise StatsError("error(col=…, true=…)의 true가 수가 아닙니다.")
        d = describe(numeric(header, rows, c))
        se = d["sd"] / math.sqrt(d["n"])
        abs_err = d["mean"] - true
        rel = abs(abs_err) / abs(true) * 100 if true else float("nan")
        V = [(f"{c} 평균", d["mean"]), (f"{c} 표준편차", d["sd"]), (f"{c} 표준오차", se), ("절대 오차", abs_err), ("상대 오차(%)", rel),
             ("n", d["n"])]
        text = (f"{c}: 평균 {_r(d['mean'])} ± {_r(se)}(표준오차, n={d['n']}), 표준편차 {_r(d['sd'])}; 이론값 {true:g} 대비 "
                f"절대 오차 {_r(abs_err)}, 상대 오차 {_r(rel, 3)}%")
    else:   # pragma: no cover
        raise StatsError(op.name)
    return {"op": op.name, "args": op.args, "values": [{"label": k, "value": v} for k, v in V], "text": text}
