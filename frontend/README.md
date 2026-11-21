# frontend

OTP 프론트엔드. 빌드 도구 없이 순수 HTML/CSS/JS로 만들었고, 백엔드(FastAPI)가 이 폴더를 `/`에 그대로 서빙합니다. 해시 라우팅을 쓰는 단일 페이지 앱입니다.

## 실행

```bash
# 실제 백엔드와 함께 (레포 루트에서) → http://localhost:8080
docker compose up --build
```

- **서버 없이 화면만 보기**: `index.html`을 더블클릭(`file://`)하거나 주소에 `?mock=1`을 붙이면 `js/mock.js`의 가짜 서버를 씁니다. 헤더 로고 옆에 "미리보기" 표시가 뜨고, 새로고침하면 예시 과제 하나로 돌아갑니다.
- **펫 A/B 확인**: `?pet=on` / `?pet=off`를 붙이면 그 값으로 새 세션을 만듭니다(그냥 열면 백엔드가 무작위로 정함).

모바일 화면(최대 430px)을 기준으로 만들었고, PC에서는 가운데에 폰 너비로 보입니다.

## 폴더 구조

```
frontend/
├── index.html          앱 틀: 헤더, 화면 자리(#view), 메뉴, 탭바, 스크립트 순서
├── css/
│   ├── tokens.css      디자인 토큰 (색, 상태색, 반경, 그림자, 글꼴)
│   ├── home.css        기본 · 홈 화면 · 펫 · 탭바
│   └── app.css         나머지 화면과 공통 부품 (버튼, 입력, 칩, 코드, 점수 링 …)
└── js/
    ├── ui.js           h()(DOM 만들기), md()(작은 마크다운), 수식(KaTeX 지연 로드), 토스트, 점수 링, 이름표
    ├── api.js          /api/* 클라이언트, 세션(localStorage otp.session), 이벤트 기록
    ├── mock.js         가짜 서버 (file:// 또는 ?mock=1 일 때만)
    ├── pet.js          펫 "오티" SVG, 표정(idle/happy/blink/think/sad), 쓰다듬기
    ├── app.js          해시 라우터, 뒤로/메뉴, 탭바, 알림 점
    └── views/          화면 하나당 파일 하나
        ├── home.js     홈
        ├── upload.js   과제 올리기
        ├── job.js      생성 진행 · 개념 목록
        ├── learn.js    레슨 · 펫에게 설명하기 · 힌트 · 질문 · 구현 점검
        ├── results.js  결과 · 복습
        ├── history.js  학습 기록
        └── me.js       프로필 · 세션 · 서버 상태
```

ES 모듈 없이 `<script>` 순서대로 읽고 `window.UI`, `API`, `Pet`, `Views`, `App`을 전역으로 씁니다(`file://`에서도 동작하도록).

## 화면과 API

| 주소 | 화면 | 쓰는 API |
|---|---|---|
| `#/` | 홈: 펫 말풍선, 평균 이해도, 통과한 개념, 현재 과제, 다음 설명 과제 | `GET /api/jobs?session_id`, `GET /api/jobs/{id}`, `/results`, `/concepts/{cid}` |
| `#/upload` | 파일(.py/.ipynb) 또는 코드 붙여넣기, 학습 목표(50/70/85점), 범위(전체/과제 해결), 안내문 | `POST /api/jobs` |
| `#/job/{id}` | 생성 단계 진행, 대기 순번, 개념 목록(준비되는 대로 열림), 실패·재시도·삭제 | `GET /api/jobs/{id}`, `/results`, `POST /retry`, `DELETE` |
| `#/job/{id}/c/{cid}` | 레슨 블록 10종, 설명 → 채점 → 추가 질문 → 2차 채점, 힌트, 질문하기, 구현 점검(TODO) | `GET …/concepts/{cid}`, `/source`, `POST hint·explain·followup·ask·check` |
| `#/job/{id}/results` | 평균 점수 링, 통과/설명/복습 추천 수, 개념별 점수·빠진 포인트·복습 노트 | `GET /results`, `/source` |
| `#/jobs` | 내 과제 목록 (만드는 중, 새 레슨 표시) | `GET /api/jobs?session_id` |
| `#/me` | 펫 친밀도, 세션(펫 켜짐/꺼짐), 새 세션, 서버 상태 | `GET /api/health`, `POST /api/sessions` |

- 생성 중인 화면(홈, 과제, 기록, 준비 안 된 개념)은 몇 초마다 확인해서 **바뀐 게 있을 때만** 조용히 다시 그립니다(`App.rerender(true)`: 스크롤 유지).
- 화면 이벤트는 `POST /api/events`로 남깁니다: `screen_view`, `pet_tap`, `explain_submit`, `followup_submit`, `impl_check`.
- 오류는 서버가 준 한국어 `error.message`를 토스트로 보여 줍니다.

### 응답 이름 (옛 mock.js → 백엔드)

`concept_id`→`id`, `title`→`name`, `explain_task.prompt`→`GET …/concepts/{cid}`의 `task`, `artifact_id`→`job.title`. **점수는 0~100이라 화면에서 ×100 하지 않습니다.** 자세한 대응은 [ai/README.md](../ai/README.md#프론트-화면--ai-출력-대응), 응답 모양은 [backend/README.md](../backend/README.md#api).

### 보안: LLM 글은 textContent로만

개념 이름, 레슨, 피드백, 추가 질문, 답변은 사용자가 올린 파일을 읽은 LLM이 만든 글이라 프롬프트 주입이 가능합니다. 그래서 **`innerHTML`을 쓰지 않고** `UI.h()` / `UI.md()`로 노드를 만들어 텍스트로 넣습니다. `md()`는 문단, 목록, ``` 코드, `코드`, **굵게**, `$수식$`만 지원합니다. 수식은 KaTeX(`trust:false`)를 처음 필요할 때만 jsDelivr에서 불러오고, 못 불러오면 원문을 보여 줍니다. `innerHTML`은 코드에 고정된 SVG 아이콘에만 씁니다.

## 디자인: 약한 뉴모피즘

레퍼런스의 밝은 블루 카드 UI에 뉴모피즘 입체감을 살짝 더한 절충안입니다.

- **raised (튀어나옴)**: 카드, 버튼, 선택지, 개념 번호. 누를 수 있는 것은 누르는 동안 inset으로 바뀝니다.
- **inset (눌림)**: 입력칸, 진행 막대 빈칸, 칩, 점수 링 안쪽, 펫 무대.
- **블루 카드**: 강조할 곳만(CTA, 선택된 학습 목표, 펫 말풍선, 통과 점수).
- **상태색**: met/partial/missing, 구현 점검 결과는 `--c-ok` / `--c-warn` / `--c-bad`와 `-soft` 바탕을 씁니다.
- **코드**: 어두운 카드(`--c-code-bg`)에 줄 번호, 개념 범위는 왼쪽 파란 선으로 강조.
- **탭바**: 밝은 블루 유리 바 + 반투명 블루 원, 선택된 탭은 검정 원.

새 요소에 그림자를 직접 쓰지 말고 `--nm-*` 토큰을 씁니다.

## 펫 "오티"

- 오리지널 캐릭터: 둥근 찹쌀떡 몸, 머리 위 새싹, 파란 과제 노트. SVG는 `pet.js` 안에 있고 색은 `--pet-*` 변수.
- 표정: `idle` / `happy`(쓰다듬기, 통과) / `blink` / `think`(생성·채점 기다릴 때, 생각 거품) / `sad`(아쉬울 때). `Pet.mood(el, "think")`로 고정하고 `"idle"`로 풉니다.
- 학습 화면에서 설명 과제와 추가 질문을 펫이 말풍선으로 묻고, 채점 결과에 표정으로 반응합니다.
- 친밀도: 쓰다듬기 +1, 개념 처음 통과 +3, 10마다 레벨업. `localStorage`(`otp.bond`)에만 저장합니다.
- **펫 꺼진 세션(A/B)**: 펫 카드를 숨기고 "직접 설명해볼까?", 말풍선 대신 아이콘 + "설명 과제"로 바뀝니다.
- `prefers-reduced-motion`이면 애니메이션을 끕니다.

## 브라우저 저장 (localStorage)

| 키 | 내용 |
|---|---|
| `otp.session` | `{session_id, pet_enabled}` |
| `otp.job` | 마지막으로 연 과제 (홈에 표시) |
| `otp.bond` | 친밀도 |
| `otp.seen` | 다 만들어진 걸 확인한 과제 (알림 점) |
| `otp.passed` | 친밀도 보너스를 받은 개념 |
| `otp.hints.{job}.{cid}` | 받은 힌트 글 (서버는 개수만 돌려줌) |

## 아직 안 된 것

- 사용자 계정: 세션 = 브라우저. 다른 기기에서는 기록이 안 보입니다.
- 친밀도·받은 힌트 글은 서버에 저장하지 않습니다.
- `.ipynb` 원문은 셀 머리줄(`# %% [cell N]`)이 들어간 정규화된 줄로 보입니다.
