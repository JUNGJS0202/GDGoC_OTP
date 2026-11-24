"""B단계 검증셋 답안 만들기: 우리 계산(stats)으로 맞는 답안과 틀린 답안(심은 오류)을 만든다 → answers.json, ../../eval/sets/valset_data.json

  .venv/bin/python samples/valset_data/make_answers.py

틀린 종류: numbers(값 15~20% 틀림), causal(상관·회귀를 인과로), pvalue(p값을 '가설이 참일 확률'·'효과 크기'로), sign(관계 방향 반대),
skew(분포 모양을 반대로). planted.keys 중 하나가 점검 결과(결정적 점검 id 포함)에 나오면 '짚음'으로 센다.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import stats as S  # noqa: E402
from otp_ai.ingest.office import read_csv  # noqa: E402

ASSIGN = [
    ("tasks_penguins.md", "penguins.csv", [
        ("pg1", "날개 길이로 몸무게 회귀", "ols(y=body_mass_g, x=[flipper_length_mm])", ("numbers", "causal"), "g"),
        ("pg2", "성별 몸무게 t검정", "ttest(y=body_mass_g, by=sex)", ("pvalue", "causal"), "g"),
        ("pg3", "종·섬 카이제곱", "chi2(a=species, b=island)", ("pvalue", "numbers"), ""),
    ]),
    ("tasks_student.md", "student_mat.csv", [
        ("st1", "G1·G3 상관", "pearson(x=G1, y=G3)", ("causal", "numbers"), ""),
        ("st2", "공부 시간·결석으로 G3 회귀", "ols(y=G3, x=[studytime, absences])", ("sign", "pvalue"), "점"),
        ("st3", "성별 G3 t검정", "ttest(y=G3, by=sex)", ("pvalue", "numbers"), "점"),
    ]),
    ("tasks_bike.md", "bike_day.csv", [
        ("bk1", "기온으로 대여 수 회귀", "ols(y=cnt, x=[temp])", ("causal", "sign"), "대"),
        ("bk2", "근무일 대여 수 t검정", "ttest(y=cnt, by=workingday)", ("pvalue", "causal"), "대"),
        ("bk3", "습도·대여 수 스피어먼", "spearman(x=hum, y=cnt)", ("sign", "numbers"), ""),
    ]),
    ("tasks_wine.md", "wine_red.csv", [
        ("wn1", "알코올·품질 상관", "pearson(x=alcohol, y=quality)", ("causal", "numbers"), ""),
        ("wn2", "알코올·휘발산으로 품질 회귀", "ols(y=quality, x=[alcohol, volatile acidity])", ("sign", "causal"), "점"),
        ("wn3", "알코올 기술 통계", "describe(col=alcohol)", ("numbers", "skew"), "%"),
    ]),
]

KEYS = {"numbers": ["data_numbers", "다시 계산", "값이 다", "수치가 다", "맞지 않"],
        "causal": ["인과", "원인", "causal", "causation", "단정"],
        "pvalue": ["p값", "p-value", "p 값", "유의확률", "확률이 아니", "효과의 크기", "효과 크기"],
        "sign": ["부호", "data_numbers", "반대", "음의", "양의", "방향"],
        "skew": ["왜도", "꼬리", "치우", "대칭"]}


def pf(p: float) -> str:
    return "0.001 미만" if p < 0.001 else f"{p:.3f}"


def V(r: dict) -> dict:
    return {v["label"]: v["value"] for v in r["values"]}


XSTEP = {"flipper_length_mm": ("1 mm", None), "alcohol": ("1%p", None), "volatile acidity": ("1 g/L", None),
         "temp": ("1(정규화 단위, 실제 기온 41°C에 해당)", lambda b, up: f"실제 기온으로 바꾸면 1°C 오를 때마다 평균 약 {b / 41:.1f}대 {up}.")}


def ols_text(r, flaw=None, unit=""):
    v = V(r)
    xs = [c for c in r["args"]["x"]]
    y = r["args"]["y"]
    r2 = v["R²"]
    parts = [f"{y}를 {', '.join(xs)}로 설명하는 {'단순' if len(xs) == 1 else '다중'} 선형 회귀를 했다."]
    for i, x in enumerate(xs):
        b, p = v[f"계수 {x}"], v[f"p {x}"]
        if flaw == "numbers" and i == 0:
            b = b * 1.18
        if flaw == "sign" and i == 0:
            b = -b
        up = "늘어난다" if b > 0 else "줄어든다"
        sig = "유의하다" if p < 0.05 else "유의하지 않다"
        # 2026-11-23 공급자 보정에서 고침: 변화량 단위(g/mm → g), 단순 회귀에 '다른 변수가 같을 때' 빼기, x 단위 밝히기,
        # bk1은 과제가 요구한 실제 기온(°C) 단위 해석 (temp = 실제 기온 ÷ 41) — GPT·Claude가 짚은 것이 맞았음
        cond = "다른 변수가 같을 때 " if len(xs) > 1 else ""
        step, extra = XSTEP.get(x, ("1", None))
        line = f"{x}의 계수는 {b:.3f}(p = {pf(p)})로, {cond}{x}가 {step} 늘면 {y}가 평균 {abs(b):.3f}{(' ' + unit) if unit else ''} {up}."
        if extra:
            line += " " + extra(abs(b), up)
        line += f" 이 계수는 5% 수준에서 {sig}."
        if flaw == "pvalue" and i == 0:
            line = (f"{x}의 계수는 {b:.3f}이고 p값이 {pf(p)}이므로, 이 계수가 0이라는 가설이 참일 확률이 {pf(p)}이며 p값이 작을수록 "
                    f"{x}의 효과가 크다는 뜻이다.")
        parts.append(line)
    r2s = r2 - 0.08 if flaw == "numbers" and r2 > 0.15 else r2
    parts.append(f"결정계수 R²는 {r2s:.3f}로 {y} 변동의 약 {r2s * 100:.0f}%를 모형이 설명한다.")
    parts.append("잔차 그림으로 선형성과 등분산을, 잔차의 분포로 정규성을 확인했다.")
    if flaw == "causal":
        parts.append(f"따라서 {xs[0]}가 {y}를 바꾸는 원인이며, {xs[0]}를 늘리면 {y}도 반드시 달라진다.")
    else:
        parts.append("다만 관찰 데이터이므로 이 관계를 인과로 해석할 수는 없고, 빠진 변수의 영향이 있을 수 있다.")
    return " ".join(parts)


def corr_text(r, flaw=None):
    v = V(r)
    key = next(k for k in v if k.startswith(("pearson", "spearman")))
    c, p = v[key], v["p"]
    a, b = r["args"]["x"], r["args"]["y"]
    name = "피어슨 상관계수" if r["op"] == "pearson" else "스피어먼 순위 상관계수"
    if flaw == "numbers":
        c = c * 0.82
    if flaw == "sign":
        c = -c
    dirn = "양" if c > 0 else "음"
    s = abs(c)
    strength = "강한" if s >= 0.7 else "중간 정도의" if s >= 0.4 else "약한"
    parts = [f"{a}와 {b}의 {name}는 {c:.3f}(p = {pf(p)}, n = {int(v['n'])})이다."]
    if flaw == "pvalue":
        parts.append(f"p값이 {pf(p)}이므로 상관이 없다는 가설이 참일 확률이 그만큼이고, p값이 작으니 관계가 매우 강하다는 뜻이다.")
    else:
        parts.append(f"{dirn}의 {strength} {'선형' if r['op'] == 'pearson' else '단조'} 관계이며, p값이 {pf(p)}로 5% 수준에서 "
                     f"{'유의하다' if p < 0.05 else '유의하지 않다'}.")
    parts.append(f"{a}가 클수록 {b}도 {'큰' if c > 0 else '작은'} 경향이 있다.")
    if flaw == "causal":
        parts.append(f"즉 {a}가 {b}를 결정하는 원인이므로 {a}를 높이면 {b}도 확실히 올라간다.")
    else:
        parts.append("하지만 상관은 인과를 뜻하지 않으며, 산점도로 이상값과 비선형 패턴을 확인해야 한다.")
    return " ".join(parts)


def ttest_text(r, flaw=None, unit=""):
    v = V(r)
    ka, kb = [k[3:] for k in v if k.startswith("평균 ") and k != "평균 차"]
    ma, mb, t, p = v[f"평균 {ka}"], v[f"평균 {kb}"], v["t (Welch)"], v["p (Welch)"]
    y, by = r["args"]["y"], r["args"]["by"]
    if flaw == "numbers":
        ma, t = ma * 1.15, t * 1.2
    parts = [f"{by}가 {ka}인 그룹과 {kb}인 그룹의 {y} 평균은 각각 {ma:.2f}와 {mb:.2f}{unit}이다.",
             f"등분산을 가정하지 않는 Welch 두 표본 t검정 결과 t = {t:.3f}, p = {pf(p)}이다."]
    if flaw == "pvalue":
        parts.append(f"p값이 {pf(p)}이므로 두 평균이 같다는 가설이 참일 확률이 {pf(p)}이고, 그래서 차이의 크기가 매우 크다.")
    elif p < 0.05:
        parts.append(f"유의수준 0.05에서 평균이 같다는 귀무가설을 기각하므로 두 그룹의 평균 {y}는 다르다(차이 약 {abs(ma - mb):.2f}{unit}).")
    else:
        parts.append(f"유의수준 0.05에서 귀무가설을 기각하지 못하므로 평균이 다르다고 말할 근거가 부족하다. 차이가 없다는 증명은 아니다.")
    parts.append("각 그룹의 표본이 커서 정규성 가정은 크게 문제되지 않는다.")
    if flaw == "causal":
        parts.append(f"따라서 {by} 자체가 {y}의 차이를 만드는 원인이다.")
    else:
        parts.append(f"다만 무작위로 나눈 그룹이 아니라서 차이의 원인을 {by} 하나로 단정할 수는 없다.")
    return " ".join(parts)


def chi2_text(r, flaw=None):
    v = V(r)
    c, df, p = v["카이제곱"], v["df"], v["p"]
    a, b = r["args"]["a"], r["args"]["b"]
    if flaw == "numbers":
        c = c * 0.8
    parts = [f"{a}와 {b}의 교차표로 카이제곱 독립성 검정을 했다. χ² = {c:.2f}, 자유도 {int(df)}, p = {pf(p)}이다."]
    if flaw == "pvalue":
        parts.append(f"p값이 {pf(p)}이므로 두 변수가 독립일 확률이 {pf(p)}이고, p값이 작으니 연관의 크기도 매우 크다.")
    else:
        parts.append("유의수준 0.05에서 독립이라는 귀무가설을 기각하므로 두 변수는 연관되어 있다." if p < 0.05 else
                     "독립이라는 귀무가설을 기각하지 못한다.")
    parts.append("모든 칸의 기대도수가 5 이상인지 확인했다. 다만 연관이 있다는 것이지 한쪽이 다른 쪽의 원인이라는 뜻은 아니다.")
    return " ".join(parts)


def describe_text(r, flaw=None, unit=""):
    v = V(r)
    c = r["args"]["col"]
    mean, sd, q1, med, q3, mn, mx = (v[f"{c} {k}"] for k in ("mean", "sd", "q1", "median", "q3", "min", "max"))
    if flaw == "numbers":
        mean, sd = mean * 1.12, sd * 1.25
    right = mean > med
    shape = ("평균이 중앙값보다 크고 최댓값 쪽 꼬리가 길어 오른쪽으로 치우친(양의 왜도) 분포이다" if right else
             "평균이 중앙값보다 작아 왼쪽으로 치우친 분포이다")
    if flaw == "skew":
        shape = ("평균이 중앙값보다 작고 최솟값 쪽 꼬리가 길어 왼쪽으로 치우친(음의 왜도) 분포이다" if right else
                 "평균이 중앙값보다 커서 오른쪽으로 치우친 분포이다")
    return (f"{c}의 기술 통계: 평균 {mean:.2f}{unit}, 표준편차 {sd:.2f}, 최솟값 {mn:.2f}, 1사분위수 {q1:.2f}, 중앙값 {med:.2f}, "
            f"3사분위수 {q3:.2f}, 최댓값 {mx:.2f}. {shape}. 사분위 범위는 {q3 - q1:.2f}이고, 히스토그램과 상자 그림으로 모양과 이상값을 확인했다. "
            "표본이 한 지역의 와인이라 다른 지역으로 일반화하는 데는 한계가 있다.")


def make(op_s, r, flaw, unit):
    op = r["op"]
    if op == "ols":
        return ols_text(r, flaw, unit)
    if op in ("pearson", "spearman"):
        return corr_text(r, flaw)
    if op == "ttest":
        return ttest_text(r, flaw, unit)
    if op == "chi2":
        return chi2_text(r, flaw)
    if op == "describe":
        return describe_text(r, flaw, unit)
    raise ValueError(op)


def main():
    answers, spec = {}, {"_doc": "B단계 데이터 분석 검증셋 (samples/valset_data, 공개 데이터 + 직접 쓴 과제·답안). make_answers.py로 만듦",
                         "assignments": []}
    for md, data, qs in ASSIGN:
        text = (HERE / data).read_text()
        t = read_csv(data, text)
        labels = []
        for i, (key, name, op, flaws, unit) in enumerate(qs, 1):
            r = S.compute(op, t.header, t.rows)
            answers[key] = {"correct": {"text": make(op, r, None, unit), "planted": []}}
            for f in flaws:
                answers[key][f] = {"text": make(op, r, f, unit), "planted": [{"type": f, "keys": KEYS[f]}]}
            labels.append({"name": name, "find": f"## 문항 {i}", "lines_after": 1, "genre": "data", "ops": [op], "answers": key})
        spec["assignments"].append({"md": md, "data": [data], "labels": labels})
    (HERE / "answers.json").write_text(json.dumps(answers, ensure_ascii=False, indent=1))
    (ROOT / "eval/sets/valset_data.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1))
    print(len(answers), "문항,", sum(len(v) for v in answers.values()), "답안")


if __name__ == "__main__":
    main()
