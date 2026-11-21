# 3단계 PDF 검증셋 원본

`hw_graph.pdf`, `paper_2col.pdf`, `../edge_pdf/long_35p.pdf`는 이 폴더의 HTML을 헤드리스 Chromium으로 인쇄해 만들었다.

    chrome-headless-shell --no-sandbox --no-pdf-header-footer --print-to-pdf=hw_graph.pdf file://$PWD/hw_graph.html

- `hw_graph`: 한글, 2쪽, 모든 쪽에 머리말·꼬리말, 고정폭 코드(파이썬 함수 틀), 표, 본문 속 "문제 3의 그래프" 언급
- `paper_2col`: 영문 2단 편집, 줄 끝 하이픈 나눔(hyphens: auto), 제목은 두 단을 가로지름
- `../edge_pdf/scanned.pdf`: hw_graph 화면을 PNG로 찍어 0.8° 기울이고 흐리게 한 뒤 이미지 PDF로 (텍스트 레이어 없음 → E_PDF_NO_TEXT)
- `../edge_pdf/broken.pdf`: PDF가 아닌 바이트 (→ E_PDF_INVALID), `long_35p.pdf`: 35쪽 채움 문장 (70쪽 제한 안이라 쪽수로는 거부되지 않고, 외부 API면 로컬로만. 과제 내용이 없어 결과는 E_NO_CONCEPTS), `long_75p.pdf`: 75쪽 (→ E_TOO_LARGE)
