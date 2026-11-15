# frontend

OTP 프론트엔드. 지금은 **홈 화면**만 있다. 빌드 도구 없이 순수 HTML/CSS/JS로 만든다.

## 실행

`index.html`을 브라우저로 바로 열면 된다. 서버가 필요 없다.

```
frontend/index.html  → 더블클릭 또는 VS Code Live Server
```

모바일 화면(최대 430px)을 기준으로 만들었고, PC에서는 가운데에 폰 너비로 보인다.

## 폴더 구조

```
frontend/
├── index.html        홈 화면 마크업
├── css/
│   ├── tokens.css    디자인 토큰 (색, 반경, 그림자, 글꼴)
│   └── home.css      홈 화면 스타일
└── js/
    ├── mock.js       가짜 데이터 (schemas/models.py 필드 이름 사용)
    ├── pet.js        펫 "오티" SVG, 표정, 쓰다듬기 반응
    └── home.js       mock 데이터로 카드 채우기, 탭바, 친밀도
```

스크립트는 `<script>` 순서(mock → pet → home)대로 읽히며 `window.MOCK`, `window.Pet`을 전역으로 쓴다. `file://`에서도 동작하도록 ES 모듈을 쓰지 않았다.

## 화면 구조 (홈)

```
Header           메뉴 · 로고 · 알림 · 프로필
Hero             "과제, 펫에게 설명해볼까?" + 상태 칩
PetCard          펫(눌린 원형 무대 위) + 말풍선 + 친밀도 바
StatCard ×2      평균 이해도(%) / 통과한 개념 수
AssignmentCard   학습 중인 과제, 개념별 진행 막대 (줄무늬 카드)
ExplainCTA       다음 설명 과제 바로가기 (블루 카드)
FloatingTabBar   홈 / 업로드 / 기록 / 프로필 (하단 고정)
```

## 컴포넌트와 데이터

데이터 양식은 `schemas/models.py`의 ③ `GenerationResult`, ④ `GradeResult`를 따른다.

| 컴포넌트 | 쓰는 데이터 | 계산 |
|---|---|---|
| `PetCard` 말풍선 | `GradeResult.follow_up`, `concepts[].title` | 다음 개념에 되묻는 질문이 있으면 그걸, 없으면 인사 |
| `StatCard` 평균 이해도 | `GradeResult.score` | 채점된 개념들의 평균 × 100 |
| `StatCard` 통과한 개념 | `GradeResult.passed`, `concepts` | 통과 수 / 전체 개념 수 |
| `AssignmentCard` | `artifact_id`, `concepts[].title`, `order` | 막대: 통과(진한 파랑) / 시도함(연한 파랑) / 안 함(흰색) |
| `ExplainCTA` | `concepts[].explain_task.prompt` | `order`순으로 아직 통과 못 한 첫 개념 |

API가 생기면 `home.js`의 `loadHome()`만 fetch로 바꾸면 된다. `MOCK`과 같은 모양을 돌려주면 나머지는 그대로 동작한다.

## 디자인: 약한 뉴모피즘

레퍼런스의 밝은 블루 카드 UI에 뉴모피즘 입체감을 살짝 더한 절충안이다.

- **바탕과 카드**: 연한 회청색 바탕 위쪽에 블루 블러를 깔고, 카드는 바탕보다 조금 밝은 색(`--c-surface`)으로 둔다.
- **raised (튀어나옴)**: 오른쪽 아래에 옅고 넓게 퍼진 그림자, 왼쪽 위에 짧은 흰 그림자를 준다. 카드, 헤더 버튼, 아이콘 원에 쓴다.
- **inset (눌림)**: 아주 얕게만 쓴다. 펫 무대, 친밀도 바, 진행 막대 빈칸, "진행 중" 칩에 쓴다.
- **탭바**: 레퍼런스와 같은 밝은 블루 유리 바(`backdrop-filter` 블러). 선택 안 된 탭은 바보다 한 톤 어두운 반투명 블루 원(자체 블러, 그라데이션 없음)이라 뒤 카드가 비치고, 선택된 탭은 검정 원이다. 탭은 바 너비를 4등분해 꽉 채운다(최대 84px).
- 헤더 버튼과 ↗ 버튼은 누르는 동안(`:active`) 눌린 모양으로 바뀐다.

새 요소를 만들 때는 그림자를 직접 쓰지 말고 `--nm-*` 토큰을 쓴다.

## 디자인 토큰 (`css/tokens.css`)

| 토큰 | 값 | 용도 |
|---|---|---|
| `--c-bg` / `--c-bg-glow` | `#eaeef6` / `#c3cdf0` | 화면 바탕 / 상단 블루 블러 |
| `--c-surface` | `#f6f8fc` | 카드 (바탕보다 살짝 밝게) |
| `--c-primary` | `#4363c8` | 메인 버튼, 칩, CTA 카드 (채도를 살짝 낮춘 블루) |
| `--c-primary-soft` | `#b4c0e3` | 연한 블루 카드 |
| `--c-stripe` / `--c-stripe-bg` | `#eceff9` / `#d9e0f4` | 과제 카드 줄무늬 선 (primary 10%) / 바탕 (primary 20%) |
| `--c-black` | `#111318` | 선택된 탭 |
| `--nm-raised`, `--nm-raised-sm` | 옅은 어두운 그림자 + 짧은 흰 그림자 | 튀어나온 요소 (큰 것 / 작은 것) |
| `--nm-inset`, `--nm-inset-sm` | 얕은 안쪽 그림자 | 눌린 요소 |
| `--nm-blue` | 블루 톤 그림자 + 얇은 하이라이트 | 블루 카드 |
| `--r-card` | `28px` | 카드 모서리 |
| `--r-btn` | `999px` | 버튼, 칩, 탭바 (완전 둥글게) |
| `--pet-body` / `--pet-line` / `--pet-blush` | `#fffdf8` / `#5a3e36` / `#f2b8c2` | 펫 몸, 외곽선, 볼 |

글꼴은 Pretendard(CDN)를 쓰고, 불러오지 못하면 시스템 한글 글꼴로 대체한다.

## 펫 "오티"

- 오리지널 캐릭터: 둥근 찹쌀떡 몸, 머리 위 새싹(이해가 자라는 느낌), 파란 과제 노트. 기존 캐릭터를 따라 그리지 않는다.
- SVG는 `pet.js` 안에 문자열로 들어 있다. 색은 `tokens.css`의 `--pet-*` 변수를 쓴다. SVG 속성(`fill="var(...)"`)에서는 변수가 동작하지 않으니 `style="fill:var(...)"`로 쓴다.
- 표정: `idle`(기본) / `happy`(쓰다듬을 때) / `blink`(2.5~5초마다 깜빡임). `data-mood` 속성으로 전환한다.
- 쓰다듬기(탭): 점프, 하트, 랜덤 대사, 친밀도 +1. 친밀도는 10마다 레벨업하고 `localStorage`(`otp.bond`)에만 저장한다. 서버 저장은 아직 없다.
- `prefers-reduced-motion`이면 애니메이션을 끈다.

## 아직 안 된 것

- 업로드, 기록, 프로필 탭: 선택 표시만 되고 화면은 없다.
- 과제 열기(↗), 설명 시작(→) 버튼: 링크만 있다(`#`).
- 알림, 메뉴 버튼: 동작 없음.
