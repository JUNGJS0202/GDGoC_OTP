"""B단계: 데이터 분석 유형 — 계산(stats), 연산 추출(ops), 계산 표(rubric.calc), 계산 값 유출, 학생 수치 대조."""
import asyncio
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import stats as S  # noqa: E402
from otp_ai.checkers import data_numbers, hide_calc  # noqa: E402
from otp_ai.validate import calc_value_leaks, normalize_concepts, numbers_in, validate_bundle  # noqa: E402
from otp_ai.ingest.source import data_tables, ingest_many  # noqa: E402

# y = 2x + 1 + 작은 잡음, 그룹 a/b
CSV = "x,y,g,h\n" + "\n".join(f"{x},{2 * x + 1 + (0.3 if x % 2 else -0.3)},{'a' if x < 6 else 'b'},{'u' if x % 3 else 'v'}"
                              for x in range(1, 13)) + "\n"


def _src():
    return ingest_many([("d.csv", CSV.encode(), False)])


def test_special_functions_match_tables():
    assert round(S.t_pvalue(2.0, 10), 4) == 0.0734
    assert round(S.chi2_pvalue(3.841, 1), 3) == 0.05
    assert round(S.f_pvalue(4.965, 1, 10), 3) == 0.05
    assert S.betainc(2, 3, 0) == 0 and S.betainc(2, 3, 1) == 1


def test_compute_ops_on_table():
    src = _src()
    h, rows = src.tables["d.csv"]
    r = S.compute("ols(y=y, x=[x])", h, rows)
    slope = next(v["value"] for v in r["values"] if v["label"] == "계수 x")
    assert abs(slope - 2) < 0.05 and "R²" in r["text"]
    p = S.compute("pearson(x=x, y=y)", h, rows)
    assert next(v["value"] for v in p["values"] if v["label"].startswith("pearson r")) > 0.99
    t = S.compute("ttest(y=y, by=g)", h, rows)
    assert "Welch" in t["text"]
    c = S.compute("chi2(a=g, b=h)", h, rows)
    assert c["values"][1]["value"] == 1   # df
    d = S.compute("describe(col=x)", h, rows)
    assert dict((v["label"], v["value"]) for v in d["values"])["x median"] == 6.5


def test_parse_op_and_errors():
    op = S.parse_op("ols(y=score, x=[hours, sleep])")
    assert op.name == "ols" and op.args == {"y": "score", "x": ["hours", "sleep"]}
    for bad in ("anova(y=a)", "ols y=a", ""):
        try:
            S.parse_op(bad)
            raise AssertionError(bad)
        except S.StatsError:
            pass
    src = _src()
    try:
        S.compute("pearson(x=x, y=없는열)", *src.tables["d.csv"])
        raise AssertionError
    except S.StatsError as e:
        assert "없는열" in str(e)


def test_extraction_keeps_valid_ops_only():
    obj = {"concepts": [{"name": "회귀", "summary": "s", "kind": "question", "role": "task", "ranges": [[1, 3]],
                         "genre": "data", "ops": ["ols(y=y, x=[x])", "anova(y=y)", "pearson(x=x, y=y)"]}]}
    cs, _, _ = normalize_concepts(obj, 20, 10)
    assert cs[0]["ops"] == ["ols(y=y, x=[x])", "pearson(x=x, y=y)"]


def test_tables_are_not_serialized_and_can_be_reloaded():
    import dataclasses
    src = _src()
    assert "tables" not in dataclasses.asdict(src) and "_table" not in str(src.meta)
    assert data_tables([("d.csv", CSV.encode(), False), ("a.txt", b"x", False)])["d.csv"][0] == ["x", "y", "g", "h"]


def _calc():
    src = _src()
    return [S.compute("ols(y=y, x=[x])", *src.tables["d.csv"])]


def test_calc_value_leak():
    calc = _calc()
    slope = next(v["value"] for v in calc[0]["values"] if v["label"] == "계수 x")
    assert calc_value_leaks([f"기울기는 약 {slope:.3f}이에요."], calc) is not None
    assert calc_value_leaks(["기울기의 부호와 단위를 해석하세요. 12개 행이 있어요."], calc) is None
    # 문제·데이터 요약에 이미 있는 수는 유출이 아님
    assert calc_value_leaks([f"기울기 {slope:.3f}"], calc, problem=f"참고: {slope:.3f}") is None


def test_numbers_in_formats():
    assert numbers_in("β = −2.13, n = 1,234, p = 1.2 × 10^-5, 3e-4") == [-2.13, 1234.0, 1.2e-5, 3e-4]


def test_data_numbers_check():
    calc = _calc()
    vals = {v["label"]: v["value"] for v in calc[0]["values"]}
    b, r2 = vals["계수 x"], vals["R²"]
    ok = data_numbers(f"기울기는 {b:.3f}이고 R²는 {r2:.3f}입니다.", calc)
    assert ok[0]["ok"] is True
    bad = data_numbers(f"기울기는 {b * 1.15:.3f}입니다.", calc)
    assert bad[0]["ok"] is False and "계수 x" in bad[0]["text"] and f"{b:.2f}" not in bad[0]["text"]
    sign = data_numbers(f"기울기는 {-b:.3f}입니다.", calc)
    assert sign[0]["ok"] is False and "부호" in sign[0]["text"]
    assert data_numbers("기울기가 양수라서 x가 크면 y도 커요.", calc)[0]["ok"] is None


def test_hide_calc_in_feedback():
    calc = _calc()
    b = next(v["value"] for v in calc[0]["values"] if v["label"] == "계수 x")
    out = hide_calc(f"기울기는 {b:.3f}가 맞아요. 다시 계산해 보세요.", calc, "기울기는 2.5")
    assert f"{b:.3f}" not in out and "(직접 계산한 값)" in out
    assert hide_calc(f"쓰신 {b:.3f}는 맞아요.", calc, f"기울기 {b:.3f}") == f"쓰신 {b:.3f}는 맞아요."


def _concept(src):
    d = src.documents[0]
    return {"id": "c1", "name": "회귀 분석", "summary": "y를 x로 설명", "kind": "question", "role": "task",
            "ranges": [[d.start, d.end]], "genre": "data", "ops": ["ols(y=y, x=[x])"], "needs": [], "used_by": []}


def test_bundle_gets_calc_and_rejects_value_leak():
    from otp_ai.generate import concept_calc, generate_bundle
    from otp_ai.llm import LLM, use_provider
    src = _src()
    c = _concept(src)
    calc = concept_calc(src, c)
    assert calc and calc[0]["op"] == "ols" and calc[0]["table"] == "d.csv"
    with use_provider("fake"):
        b, reasons, n = asyncio.run(generate_bundle(LLM(None), src, c, [c], "explain", None, [], "t"))
    assert b is not None and b["rubric"]["calc"][0]["op"] == "ols"
    assert {p["category"] for p in b["rubric"]["points"]} == {"method", "assumption", "interpret", "limit"}
    # 레슨에 계산한 기울기를 쓰면 반려
    from otp_ai.fake import _data_bundle
    leaky = _data_bundle(c)
    slope = next(v["value"] for v in calc[0]["values"] if v["label"] == "계수 x")
    leaky["lesson"]["blocks"][0]["text"] += f" 기울기는 {slope:.3f}예요."
    v = validate_bundle(leaky, c, src.n_lines, "normal", mode="task", calc=calc)
    assert not v.ok and any("계산한 결과 값" in r for r in v.reasons)


def test_check_submission_compares_numbers():
    from otp_ai.grading import check_submission
    from otp_ai.llm import LLM, use_provider
    from otp_ai.generate import generate_bundle
    src = _src()
    c = _concept(src)
    with use_provider("fake"):
        rubric = asyncio.run(generate_bundle(LLM(None), src, c, [c], "explain", None, [], "t"))[0]["rubric"]
    b = next(v["value"] for v in rubric["calc"][0]["values"] if v["label"] == "계수 x")
    with use_provider("fake"):
        r = asyncio.run(check_submission(LLM(None), src, c, rubric, f"회귀로 분석했고 기울기는 {b * 1.2:.2f}로 x가 늘면 y가 늘어난다.",
                                         job_id="t"))
    d = {x["id"]: x["ok"] for x in r["deterministic"]}
    assert d["data_numbers"] is False and r["verdict"] != "looks_correct"
    assert math.isfinite(b)


def test_expression_columns_are_safe():
    h, rows = ["L_m", "T_s"], [["0.5", "1.42"], ["0.8", "1.79"], ["1.0", "2.01"]]
    r = S.compute("error(col=4*pi^2*L_m/T_s^2, true=9.80)", h, rows)
    vals = {v["label"]: v["value"] for v in r["values"]}
    assert abs(vals["4*pi^2*L_m/T_s^2 평균"] - 9.8) < 0.1 and "상대 오차(%)" in vals
    for bad in ('__import__("os")', "L_m.__class__", "open(L_m)"):
        try:
            S.numeric(h, rows, bad)
            raise AssertionError(bad)
        except S.StatsError:
            pass


def test_data_numbers_ignores_given_and_unrelated_numbers():
    calc = _calc()
    b = next(v["value"] for v in calc[0]["values"] if v["label"] == "계수 x")
    # 과제 글에 주어진 수(given)와 값 이름이 앞에 없는 수는 '틀림'으로 보지 않음
    assert data_numbers(f"x를 0.95까지 바꿨고 기울기는 {b:.3f}이다.", calc)[0]["ok"] is True
    assert data_numbers(f"이론값 {b * 1.1:.3f}와 비교했다. 기울기 {b:.3f}.", calc, given={round(b * 1.1, 3)})[0]["ok"] is True


def test_lab_report_checks():
    from otp_ai.checkers import lab_report
    full = ("## 목적\n중력 가속도를 구한다.\n## 이론\nT = 2π√(L/g)\n## 방법\n진폭을 작게 해서 쟀다.\n## 결과\n"
            "g = 9.6934127 m/s², 상대 오차 1.09%.\n## 고찰\n오차는 측정 오차 때문이다.\n## 결론\n" + "g를 구했다. " * 30)
    d = {x["id"]: x["ok"] for x in lab_report(None, {}, full)}
    assert d["lab_sections"] is True and d["lab_sigfigs"] is False and d["lab_error_source"] is False   # 방법 절의 '진폭'은 오차 원인이 아님
    no_disc = full.replace("## 고찰\n오차는 측정 오차 때문이다.\n", "")
    assert {x["id"]: x["ok"] for x in lab_report(None, {}, no_disc)}["lab_sections"] is False
    spec = full.replace("측정 오차 때문이다", "진폭이 커서 주기가 길어져 g가 작게 나왔다")
    assert {x["id"]: x["ok"] for x in lab_report(None, {}, spec)}["lab_error_source"] is True
