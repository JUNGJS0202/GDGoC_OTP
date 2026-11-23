"""v2-0-3 새 입력 형식 샘플 만들기 (직접 만든 내용, 결정적: 같은 seed면 같은 파일).

    .venv/bin/python samples/valset_office/make_office.py

- survey.csv     : 학생 120명 (공부 시간, 수면 시간, 점수). score = 40 + 2.1*hours + 1.5*sleep + 잡음
- lab_data.xlsx  : 시트 2개 (단진자 측정, 옴의 법칙 측정) + 수식 칸 하나
- guide.docx     : 제목 스타일·목록·표·그림(코드 사진)이 있는 과제 안내
- pitch.pptx     : 슬라이드 4장 (제목, 글머리표, 표, 그림, 발표자 노트)
- hw.tex         : LaTeX 과제 (\\section*{문제 N})
"""
from __future__ import annotations

import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHOTO = HERE.parent / "valset_ocr" / "photo_code.jpg"


def survey() -> None:
    rnd = random.Random(7)
    rows = ["student,hours,sleep,score"]
    for i in range(1, 121):
        h = round(rnd.uniform(2, 25), 1)
        s = round(rnd.uniform(4, 9), 1)
        score = 40 + 2.1 * h + 1.5 * s + rnd.gauss(0, 6)
        rows.append(f"S{i:03d},{h},{s},{min(100, round(score, 1))}")
    (HERE / "survey.csv").write_text("\n".join(rows) + "\n")


def lab_xlsx() -> None:
    import openpyxl
    rnd = random.Random(11)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "단진자"
    ws.append(["회차", "줄 길이(m)", "10회 왕복 시간(s)"])
    for k in range(1, 6):
        ws.append([k, 0.5, round(14.19 + rnd.gauss(0, 0.03), 2)])
    ws["E1"], ws["E2"] = "평균", "=AVERAGE(C2:C6)"
    ws2 = wb.create_sheet("옴의 법칙")
    ws2.append(["전압(V)", "전류(mA)"])
    for v in (1, 2, 3, 4, 5, 6):
        ws2.append([v, round(v / 0.47 + rnd.gauss(0, 0.05), 2)])
    wb.save(HERE / "lab_data.xlsx")


def guide_docx() -> None:
    import docx
    from docx.shared import Inches
    d = docx.Document()
    d.add_heading("자료구조 과제 4 안내", level=1)
    d.add_paragraph("제출 기한은 12월 3일 23:59입니다. 보고서와 코드를 함께 제출하세요.")
    d.add_heading("문제 1", level=2)
    d.add_paragraph("이진 힙에 원소를 삽입할 때 sift-up 연산의 시간 복잡도가 O(log n)인 이유를 설명하시오.")
    d.add_heading("문제 2", level=2)
    d.add_paragraph("아래 표의 연산 순서대로 최소 힙을 그려 보시오.")
    t = d.add_table(rows=3, cols=2)
    for r, (a, b) in enumerate([("순서", "연산"), ("1", "insert 5, 3, 8"), ("2", "extract-min")]):
        t.cell(r, 0).text, t.cell(r, 1).text = a, b
    d.add_heading("문제 3", level=2)
    d.add_paragraph("다음 그림의 코드가 출력하는 값을 쓰고 그 이유를 설명하시오.")
    d.add_picture(str(PHOTO), width=Inches(4))
    d.add_paragraph("채점 기준", style="List Bullet")
    d.add_paragraph("풀이 과정이 없으면 감점", style="List Bullet")
    d.save(HERE / "guide.docx")


def pitch_pptx() -> None:
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[0])
    s.shapes.title.text = "교내 중고 교재 거래 플랫폼"
    s.placeholders[1].text = "캡스톤 디자인 1조 기획 발표"
    s.notes_slide.notes_text_frame.text = "인사하고 팀원 소개는 10초 안에."
    s = prs.slides.add_slide(prs.slide_layouts[1])
    s.shapes.title.text = "문제 정의"
    tf = s.placeholders[1].text_frame
    tf.text = "전공 서적 한 권 평균 3만 원"
    p = tf.add_paragraph(); p.text = "학기마다 버려지는 책이 많음"
    p = tf.add_paragraph(); p.text = "학내 커뮤니티 거래는 사기 위험"; p.level = 1
    s = prs.slides.add_slide(prs.slide_layouts[5])
    s.shapes.title.text = "일정"
    tb = s.shapes.add_table(3, 2, Inches(1), Inches(2), Inches(6), Inches(1.5)).table
    for r, (a, b) in enumerate([("기간", "할 일"), ("1~2월", "요구사항·설계"), ("3~6월", "개발·시범 운영")]):
        tb.cell(r, 0).text, tb.cell(r, 1).text = a, b
    s = prs.slides.add_slide(prs.slide_layouts[5])
    s.shapes.title.text = "시제품 화면"
    s.shapes.add_picture(str(PHOTO), Inches(1), Inches(1.8), width=Inches(6))
    s.notes_slide.notes_text_frame.text = "로그인 화면 코드 일부를 보여 준다."
    prs.save(HERE / "pitch.pptx")


def hw_tex() -> None:
    (HERE / "hw.tex").write_text(r"""\documentclass{article}
\usepackage{amsmath}
\begin{document}
\section*{문제 1}
행렬 $A = \begin{pmatrix} 2 & 1 \\ 1 & 2 \end{pmatrix}$의 고윳값과 고유벡터를 구하시오.
\section*{문제 2}
$\sum_{k=1}^{n} k^2 = \frac{n(n+1)(2n+1)}{6}$ 임을 수학적 귀납법으로 증명하시오.
\section*{문제 3}
확률변수 $X \sim \mathrm{Bin}(n, p)$의 기댓값이 $np$임을 지시 확률변수의 합으로 설명하시오.
\end{document}
""")


if __name__ == "__main__":
    survey(); lab_xlsx(); guide_docx(); pitch_pptx(); hw_tex()
    print("ok:", sorted(p.name for p in HERE.iterdir() if p.suffix != ".py"))
