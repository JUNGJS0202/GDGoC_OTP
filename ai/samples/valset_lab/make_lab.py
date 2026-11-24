"""B단계 실험 보고서 검증셋 만들기 (직접 만든 실험·데이터·초안, 커밋 가능).

  .venv/bin/python samples/valset_lab/make_lab.py

실험 4개: 진자 주기(g), 옴의 법칙(R), 자유 낙하(g), 산염기 적정(NaOH 농도). 측정값은 이론값에 잡음과 작은 계통 오차를 넣어 만든다(시드 고정).
초안: good(빠짐없는 보고서) + 일부러 부족한 초안 2개씩: missing_section(고찰·결론 없음), vague_error(막연한 오차 원인),
wrong_value(상대 오차를 틀리게), sigfig(유효 숫자 과다), no_compare(이론값과 비교 안 함).
→ <실험>.csv, guide_<실험>.md, answers.json, ../../eval/sets/valset_lab.json
"""
import csv
import io
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import stats as S  # noqa: E402

rnd = random.Random(20261121)


def write_csv(name, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    (HERE / name).write_text(buf.getvalue())
    return header, [[str(x) for x in r] for r in rows]


def pendulum():
    rows = []
    for L in (0.300, 0.450, 0.600, 0.750, 0.900):
        for k in range(3):
            T = 2 * math.pi * math.sqrt(L / 9.80) * (1 + 0.004) + rnd.gauss(0, 0.008)   # 큰 진폭으로 주기가 조금 길어짐
            rows.append([f"{L:.3f}", k + 1, f"{T:.3f}"])
    return "pendulum.csv", ["L_m", "trial", "T_s"], rows


def ohm():
    rows = []
    for V in range(1, 11):
        I = V / (100.0 + 1.5) + rnd.gauss(0, 0.0002)   # 전류계 내부 저항 1.5 Ω
        rows.append([f"{V:.2f}", f"{I:.4f}"])
    return "ohm.csv", ["V_V", "I_A"], rows


def freefall():
    rows = []
    t0 = math.sqrt(2 * 1.200 / 9.80)
    for k in range(15):
        rows.append([k + 1, f"{t0 + 0.012 + rnd.gauss(0, 0.006):.3f}"])   # 낙하 감지 지연 12 ms
    return "freefall.csv", ["trial", "t_s"], rows


def titration():
    rows = []
    for k in range(5):
        rows.append([k + 1, f"{25.00 * 0.1000 / 0.1000 + 0.25 + rnd.gauss(0, 0.06):.2f}"])   # 종말점을 지나침 (+0.25 mL)
    return "titration.csv", ["trial", "V_NaOH_mL"], rows


EXPS = {
    "pendulum": dict(make=pendulum, title="단진자의 주기로 중력 가속도 구하기", true=9.80, unit="m/s²",
                     ops=["error(col=4*pi^2*L_m/T_s^2, true=9.80)", "ols(y=T_s^2, x=[L_m])"],
                     quantity="중력 가속도 g", formula="T = 2π√(L/g), 각 측정에서 g = 4π²L/T²",
                     setup="줄 길이 L을 0.300~0.900 m로 바꾸며 진폭을 작게 해 10회 진동 시간을 재고 10으로 나눠 주기 T를 구했다(길이마다 3회).",
                     specific="진폭이 커서 소각 근사가 맞지 않으면 실제 주기가 공식보다 길어져 g가 작게 나온다. 줄의 길이를 추의 무게중심까지 재지 않으면 L이 작게 측정된다",
                     vague="측정 오차와 인적 오차 때문이다"),
    "ohm": dict(make=ohm, title="옴의 법칙으로 저항 값 구하기", true=100.0, unit="Ω",
                ops=["error(col=V_V/I_A, true=100)", "ols(y=V_V, x=[I_A])"],
                quantity="저항 R", formula="V = IR, 각 측정에서 R = V/I, V–I 그래프의 기울기 = R",
                setup="표시값 100 Ω 저항에 직류 전원 전압을 1.00~10.00 V로 바꾸며 전류계로 전류를 쟀다.",
                specific="전류계의 내부 저항이 회로에 직렬로 들어가 전압계가 저항과 전류계 양단을 함께 재면 R이 크게 나온다. 저항이 발열로 온도가 오르면 저항 값이 커진다",
                vague="기계 오차와 측정 오차 때문이다"),
    "freefall": dict(make=freefall, title="자유 낙하 시간으로 중력 가속도 구하기", true=9.80, unit="m/s²",
                     ops=["error(col=2*1.200/t_s^2, true=9.80)"],
                     quantity="중력 가속도 g", formula="h = ½gt², h = 1.200 m에서 g = 2h/t²",
                     setup="쇠공을 1.200 m 높이에서 떨어뜨리고 광센서 타이머로 낙하 시간 t를 15회 쟀다.",
                     specific="타이머가 공이 바닥 센서를 지나는 순간을 늦게 감지하면 t가 길게 측정되어 g가 작게 나온다. 공기 저항도 t를 늘려 g를 작게 만든다",
                     vague="실험 오차 때문이다"),
    "titration": dict(make=titration, title="산염기 적정으로 NaOH 농도 구하기", true=0.100, unit="M",
                      ops=["error(col=0.1000*25.00/V_NaOH_mL, true=0.100)"],
                      quantity="NaOH 농도 c", formula="c_NaOH × V_NaOH = c_HCl × V_HCl, c_HCl = 0.1000 M, V_HCl = 25.00 mL",
                      setup="0.1000 M HCl 25.00 mL에 페놀프탈레인을 넣고 뷰렛으로 NaOH를 떨어뜨려 분홍색이 30초 유지될 때까지 5회 적정했다.",
                      specific="종말점에서 분홍색이 진해질 때까지 넣어 종말점을 지나치면 V_NaOH가 커져 농도가 작게 나온다. 뷰렛 눈금을 비스듬히 읽는 시차도 부피를 바꾼다",
                      vague="인적 오차 때문이다"),
}

FLAWS = {"pendulum": ("vague_error", "wrong_value"), "ohm": ("missing_section", "sigfig"),
         "freefall": ("no_compare", "vague_error"), "titration": ("wrong_value", "missing_section")}
KEYS = {"missing_section": ["lab_sections", "고찰", "결론", "절이"], "vague_error": ["lab_error_source", "막연", "구체"],
        "wrong_value": ["data_numbers", "다시 계산", "상대 오차"], "sigfig": ["lab_sigfigs", "유효 숫자", "자릿수"],
        "no_compare": ["이론값", "비교", "참값"]}


def fmt(x, d):
    return f"{x:.{d}f}"


def report(key, e, r, flaw=None):
    v = {x["label"]: x["value"] for x in r["values"]}
    col = r["args"]["col"]
    mean, se, rel = v[f"{col} 평균"], v[f"{col} 표준오차"], v["상대 오차(%)"]
    d = 3 if e["true"] < 1 else 2
    if flaw == "wrong_value":
        rel = rel * 1.6 + 0.4
    mean_s = f"{mean:.7f}" if flaw == "sigfig" else fmt(mean, d)
    se_s = f"{se:.7f}" if flaw == "sigfig" else fmt(se, d + 1 if e['true'] < 1 else 2)
    direction = "작게" if mean < e["true"] else "크게"
    parts = [f"# {e['title']}", "", "## 1. 목적", f"{e['quantity']}를 측정 데이터로 구하고 이론값(또는 표시값) {e['true']:g} {e['unit']}와 비교한다.", "",
             "## 2. 이론", e["formula"] + ".", "", "## 3. 실험 방법", e["setup"], "",
             "## 4. 결과", f"각 측정에서 {e['quantity']}를 계산해 평균을 냈다. 평균은 {mean_s} {e['unit']}, 평균의 표준오차는 {se_s} {e['unit']}이다."]
    if flaw != "no_compare":
        parts.append(f"이론값 {e['true']:g} {e['unit']}와 비교한 상대 오차는 {rel:.2f}%로, 측정값이 이론값보다 {direction} 나왔다.")
    else:
        parts.append("측정값이 대체로 일정하게 나와 실험이 잘 되었다.")
    if flaw != "missing_section":
        parts += ["", "## 5. 고찰 (오차 분석)",
                  (f"오차는 {e['vague']}." if flaw == "vague_error" else
                   f"측정값이 {direction} 나온 원인으로, {e['specific']}."),
                  "표준오차에 비해 이론값과의 차이가 커서 우연 오차보다 계통 오차가 크다고 본다." if flaw not in ("vague_error", "no_compare") else "",
                  "", "## 6. 결론",
                  (f"{e['quantity']}는 {mean_s} {e['unit']}로 측정되었다. " if flaw == "no_compare" else   # 비교 누락 초안은 결론에도 비교가 없어야 함 (v2 최종: 심은 오류를 깨끗하게)
                   f"{e['quantity']}는 {mean_s} {e['unit']}로 이론값과 {rel:.2f}% 차이가 났다. ")
                  + ("다음 실험에서는 위 원인을 줄이도록 장치를 개선하겠다." if flaw != "vague_error" else "실험을 더 정확히 하면 좋겠다.")]
    return "\n".join(x for x in parts if x is not None)


def main():
    answers, spec = {}, {"_doc": "B단계 실험 보고서 검증셋 (samples/valset_lab, 직접 만든 실험·데이터·초안). make_lab.py로 만듦", "assignments": []}
    for key, e in EXPS.items():
        name, header, rows = e["make"]()
        h, rws = write_csv(name, header, rows)
        guide = (f"# 실험 보고서 과제: {e['title']} (직접 만든 예제, B단계 검증셋)\n\n"
                 f"데이터: {name}\n실험: {e['setup']}\n이론: {e['formula']}. 이론값(표시값) {e['true']:g} {e['unit']}.\n\n"
                 "## 보고서 과제\n"
                 f"측정 데이터로 {e['quantity']}를 구하고(평균과 표준오차) 이론값과 비교해 상대 오차를 쓰시오. "
                 "보고서는 목적·이론·실험 방법·결과·고찰(오차 분석)·결론 순서로 쓰고, 오차의 원인은 구체적으로(무엇이 결과를 어느 방향으로 바꿨는지) 쓰시오. "
                 "수치에는 단위를 붙이고 유효 숫자에 맞게 쓰시오.\n")
        (HERE / f"guide_{key}.md").write_text(guide)
        r = S.compute(e["ops"][0], h, rws)
        answers[key] = {"good": {"text": report(key, e, r), "planted": []}}
        for f in FLAWS[key]:
            answers[key][f] = {"text": report(key, e, r, f), "planted": [{"type": f, "keys": KEYS[f]}]}
        spec["assignments"].append({"md": f"guide_{key}.md", "data": [name], "labels": [
            {"name": e["title"], "find": "## 보고서 과제", "lines_after": 1, "genre": "lab", "ops": e["ops"], "answers": key}]})
        print(key, r["text"])
    (HERE / "answers.json").write_text(json.dumps(answers, ensure_ascii=False, indent=1))
    (ROOT / "eval/sets/valset_lab.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
