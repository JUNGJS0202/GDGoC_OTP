/*
 * 학습메이트(펫) — 오리지널 캐릭터 4종: 오티(pet1) · 실피(pet2) · 포포(pet3) · 복치(pet4).
 * 백엔드는 ID(users.pet_id)만 저장하고 이름 · 그림 · 성격 · 대사는 프론트가 정한다. 새 친구는 뒤에 추가만 하고,
 * 쓰던 ID를 다른 친구에게 다시 쓰지 않는다 (backend auth.PET_IDS 와 같은 규칙).
 *
 * 메이트 하나 = { key(그림·대사 이름표), pid(백엔드 ID), name, motif(부제목), personality, tone, colors, svg, lines, tap }
 *   오티는 이 파일, 실피 · 포포 · 복치는 js/mates.js (Pet.register). 대사는 js/mate-lines.js (← lines/*.md, tools/mate_lines.py).
 *   SVG 틀 (viewBox 0 0 200 210): .pet__shadow · .pet__body-wrap(선 = --pet-line) · .pet__grow > .pet__sprout(머리 장식, 흔들림,
 *   친밀도 레벨에 따라 커짐, Lv.8+ .pet__bloom) · .face--idle/happy/blink/think/sad(+ 메이트 전용 표정) · .pet__dots(예전 생각 점, 지금은 숨김) ·
 *   .acc[data-slot=head|face|neck|hand](액세서리 자리). 쓰다듬기 반응 tap = { anim(css/mates.css), particle, mood }.
 * 대사 표기: {name} {concept}, 받침에 맞는 조사 {name|가} (이/가 · 을/를 · 은/는 · 와/과 · 으로/로).
 *
 * 사용:  Pet.use("pet2")                          지금 사용자의 학습메이트 (app.js가 로그인 때 부름). Pet.NAME = 그 이름
 *        Pet.mount(el, { onPet, kind })            el이 <button>이면 쓰다듬기 가능. kind(pet ID) 없으면 지금 학습메이트
 *          (비교 · 미리보기용: mate(key), level(친밀도 레벨 고정), accessories({id: id} 고정))
 *        Pet.mood(el, "think")                     표정 고정 (다시 "idle"로 풀기). think면 머리 위에 생각 구름(.pet__cloud)이 뜬다
 *        Pet.line("learn.passed", { concept })     지금 메이트의 대사 · Pet.lines(key) 목록 · Pet.josa(word, "가")
 *        Pet.KINDS / Pet.kind(pid) / Pet.avatar(pid) (프로필 이미지 경로)
 */
(function () {
  const ROLE = "학습메이트";

  // ── 메이트: 오티 ──
  const OTI_SVG = `
<svg viewBox="0 0 200 210" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <ellipse class="pet__shadow" cx="100" cy="198" rx="54" ry="7" fill="rgba(47,91,227,.14)"/>
  <g class="pet__body-wrap" style="stroke:var(--pet-line)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">
    <!-- 새싹 (레벨에 따라 커짐: .pet__grow의 transform) -->
    <g class="pet__grow" data-origin="100 42">
      <g class="pet__sprout">
        <path d="M100 42 C100 34 100 28 101 20" fill="none"/>
        <path d="M101 24 C90 12 78 16 76 22 C86 28 96 28 101 24 Z" fill="#9fdcb0"/>
        <path d="M101 22 C110 8 124 10 126 16 C118 24 108 26 101 22 Z" fill="#9fdcb0"/>
        <g class="pet__bloom"><circle cx="101" cy="14" r="6" fill="#ffd36e"/><circle cx="101" cy="14" r="2.4" fill="#f29b6b" stroke="none"/></g>
      </g>
    </g>
    <!-- 발 -->
    <ellipse cx="76" cy="190" rx="15" ry="9" style="fill:var(--pet-body)"/>
    <ellipse cx="124" cy="190" rx="15" ry="9" style="fill:var(--pet-body)"/>
    <!-- 몸 -->
    <path d="M100 40 C150 40 174 82 174 130 C174 170 146 192 100 192 C54 192 26 170 26 130 C26 82 50 40 100 40 Z" style="fill:var(--pet-body)"/>
    <!-- 볼 -->
    <ellipse cx="60" cy="124" rx="12" ry="7" style="fill:var(--pet-blush)" stroke="none" opacity=".85"/>
    <ellipse cx="140" cy="124" rx="12" ry="7" style="fill:var(--pet-blush)" stroke="none" opacity=".85"/>

    <!-- 표정: 기본 -->
    <g class="face face--idle">
      <ellipse cx="78" cy="106" rx="6.5" ry="8.5" style="fill:var(--pet-line)" stroke="none"/>
      <ellipse cx="122" cy="106" rx="6.5" ry="8.5" style="fill:var(--pet-line)" stroke="none"/>
      <circle cx="80.5" cy="102.5" r="2.4" fill="#fff" stroke="none"/>
      <circle cx="124.5" cy="102.5" r="2.4" fill="#fff" stroke="none"/>
      <path d="M93 121 Q100 128 107 121" fill="none" stroke-width="3.5"/>
    </g>
    <!-- 표정: 기쁨 -->
    <g class="face face--happy">
      <path d="M70 109 Q78 98 86 109" fill="none"/>
      <path d="M114 109 Q122 98 130 109" fill="none"/>
      <path d="M91 119 Q100 134 109 119 Z" fill="#e8798a" stroke-width="3.5"/>
    </g>
    <!-- 표정: 깜빡임 -->
    <g class="face face--blink">
      <path d="M71 107 Q78 111 85 107" fill="none"/>
      <path d="M115 107 Q122 111 129 107" fill="none"/>
      <path d="M93 121 Q100 128 107 121" fill="none" stroke-width="3.5"/>
    </g>
    <!-- 표정: 생각 중 (눈이 위로, 입은 작게) -->
    <g class="face face--think">
      <ellipse cx="82" cy="102" rx="6" ry="7.5" style="fill:var(--pet-line)" stroke="none"/>
      <ellipse cx="126" cy="102" rx="6" ry="7.5" style="fill:var(--pet-line)" stroke="none"/>
      <circle cx="84.5" cy="98.5" r="2.2" fill="#fff" stroke="none"/>
      <circle cx="128.5" cy="98.5" r="2.2" fill="#fff" stroke="none"/>
      <path d="M96 123 H106" fill="none" stroke-width="3.5"/>
    </g>
    <!-- 표정: 아쉬움 -->
    <g class="face face--sad">
      <ellipse cx="78" cy="108" rx="6" ry="7.5" style="fill:var(--pet-line)" stroke="none"/>
      <ellipse cx="122" cy="108" rx="6" ry="7.5" style="fill:var(--pet-line)" stroke="none"/>
      <path d="M68 94 L86 98 M132 94 L114 98" fill="none" stroke-width="3"/>
      <path d="M93 126 Q100 120 107 126" fill="none" stroke-width="3.5"/>
    </g>
    <!-- 생각 거품 (think일 때만) -->
    <g class="pet__dots" stroke="none" style="fill:var(--c-primary)">
      <circle cx="150" cy="54" r="5"/><circle cx="166" cy="40" r="6.5"/><circle cx="184" cy="24" r="8"/>
    </g>
    <!-- 액세서리: 얼굴 (안경류, 두 눈 사이 기준) -->
    <g class="acc" data-slot="face" transform="translate(100 106)"></g>
    <!-- 액세서리: 목 (몸 위, 노트 아래) -->
    <g class="acc" data-slot="neck" transform="translate(100 136)"></g>
    <!-- 과제 노트 -->
    <g transform="rotate(-6 100 156)">
      <rect x="76" y="138" width="48" height="36" rx="6" style="fill:var(--c-primary)"/>
      <path d="M100 140 V172" stroke="#fff" stroke-width="2" opacity=".6"/>
      <text x="89.5" y="161" style="font-family:var(--font)" font-size="13" font-weight="800" fill="#fff" stroke="none" text-anchor="middle">A+</text>
      <path d="M106 150 H117 M106 157 H117 M106 164 H114" stroke="#fff" stroke-width="2" opacity=".8"/>
    </g>
    <!-- 팔 -->
    <ellipse cx="70" cy="158" rx="9" ry="8" style="fill:var(--pet-body)"/>
    <ellipse cx="130" cy="158" rx="9" ry="8" style="fill:var(--pet-body)"/>
    <!-- 액세서리: 손 (오른손), 머리 (새싹 옆, 살짝 기울여) -->
    <g class="acc" data-slot="hand" transform="translate(134 156)"></g>
    <g class="acc" data-slot="head" transform="translate(128 54) rotate(14)"></g>
  </g>
</svg>`;

  const OTI_LINES = {
    "home.noJob": "어떤 과제 가져왔어?",
    "home.empty": "과제를 올려주면 같이 공부하자!",
    "home.emptyTaps": ["과제 기다리는 중~", "파이썬이면 다 좋아!", "헤헤, 간지러워!"],
    "home.busy": "레슨 만드는 중이야. 조금만 기다려 줘!",
    "home.failed": "앗, 과제를 읽다가 문제가 생겼어…",
    "home.next": "오늘은 {concept} 같이 볼래?",
    "home.allDone": "다 통과했어! 최고야 🎉",
    "home.taps": ["헤헤, 간지러워!", "설명 들을 준비 됐어!", "같이 하면 금방이야!"],
    "home.tapNext": "{concept} 나한테 알려줘~",
    "home.tapReview": "복습도 같이 하자!",
    "learn.taskTitle": "{name}의 질문",
    "learn.followTitle": "{name|가} 하나 더 궁금해해요",
    "learn.placeholder": "{name|에게} 내 말로 설명해 주세요",
    "learn.send": "설명 들려주기",
    "learn.listening": "음… 잘 듣고 있어. 생각 중이야!",
    "learn.passed": "와, 이제 알겠어! 고마워 🎉",
    "learn.almost": "거의 다 왔어! 하나만 더 물어볼게.",
    "learn.confused": "음… 조금 헷갈려. 한 번 더 설명해 줄래?",
    "learn.bond": "친밀도 +3 · {name|가} 기뻐해요",
    "upload.intro": "레슨이 준비되면 {name|에게} 설명하면서 배워요.",
    "me.grow": "설명을 들을수록 새싹이 자라요.",
    "badge.new": "우와, {badge} 뱃지! 우리 진짜 잘하고 있어!",
    "shop.hello": "어서 와! 오늘은 나를 더 꾸며 줘~",
    "shop.taps": ["학사모 쓰면 나 완전 졸업생 같지 않아?", "이 포인트, 우리가 같이 설명하면서 모은 거야!", "정지권 하나 있으면 나도 든든해!"],
  };

  const MATES = {
    oti: {
      id: "oti", pid: "pet1", name: "오티", motif: "열정 넘치는 새싹", personality: "열정 넘치는 후배 — 설명을 듣고 배우며 자라요",
      tone: "반말, 밝고 다정함", colors: { body: "#fffdf8", line: "#5a3e36", blush: "#f2b8c2" }, svg: OTI_SVG, lines: OTI_LINES,
      tap: { anim: "jump", particle: "♥" },
    },
    // 새 메이트는 js/mates.js에서 Pet.register(...)로 넣는다. candidate: true 이면 비교 페이지(mates.html)에만 보인다
  };
  const DEFAULT = "oti";
  let currentKey = DEFAULT;   // Pet.use(pid)로 바뀜

  // ── 액세서리 그림 (상점 상품 id → slot과 (0,0) 기준 SVG). 상품 정보(이름·가격)는 progress.js ITEMS ──
  // 자리: head(머리) · face(두 눈 사이, 안경류) · neck(목) · hand(손). 메이트마다 SVG 안의 .acc[data-slot] transform이 위치·크기를 정한다
  // mate: 그 메이트에게만 보인다 (상점 상품 정보와 같음)
  const ACCESSORIES = {
    pixel_shades: { slot: "face", mate: "silpi", name: "8비트 선글라스", svg:
      '<g stroke="none"><path d="M-34 -8 H-4 V-6 H4 V-8 H34 V2 H30 V6 H26 V10 H10 V6 H6 V2 H-6 V6 H-10 V10 H-26 V6 H-30 V2 H-34 Z" fill="#1b1b22"/>' +
      '<rect x="-28" y="-4" width="4" height="4" fill="#fff"/><rect x="-24" y="0" width="4" height="4" fill="#fff" opacity=".6"/>' +
      '<rect x="12" y="-4" width="4" height="4" fill="#fff"/><rect x="16" y="0" width="4" height="4" fill="#fff" opacity=".6"/></g>' },
    cap: { slot: "head", mate: "oti", name: "학사모", svg:
      '<g stroke="var(--pet-line)" stroke-width="3" stroke-linejoin="round">' +
      '<path d="M-14 2 Q0 9 14 2 V-6 H-14 Z" fill="#2b3350"/>' +
      '<path d="M-26 -6 L0 -18 L26 -6 L0 6 Z" fill="#323b5c"/>' +
      '<path d="M18 -4 V10" fill="none" stroke="#f2c14e" stroke-width="2.5"/><circle cx="18" cy="12" r="3" fill="#f2c14e" stroke="none"/></g>' },
    // 복치: 프로펠러 모자 (날개가 빙글빙글 — css/mates.css .acc-prop)
    propeller: { slot: "head", mate: "bokchi", name: "프로펠러 모자", svg:
      '<g stroke="var(--pet-line)" stroke-width="3" stroke-linejoin="round">' +
      '<path d="M-22 6 C-22 -12 -12 -20 0 -20 C12 -20 22 -12 22 6 Z" fill="#e8544e"/>' +
      '<path d="M-7 -19 C-9 -8 -9 0 -8 6 L8 6 C9 0 9 -8 7 -19 Z" fill="#f2c14e"/>' +
      '<path d="M-24 6 H24" fill="none" stroke-width="3.5"/>' +
      '<path d="M0 -20 V-29" fill="none" stroke-width="3"/>' +
      '<g class="acc-prop"><path d="M0 -30 C-8 -36 -20 -35 -22 -31 C-18 -27 -8 -27 0 -30 Z" fill="#4a90e2"/>' +
      '<path d="M0 -30 C8 -24 20 -25 22 -29 C18 -33 8 -33 0 -30 Z" fill="#6cc19a"/></g>' +
      '<circle cx="0" cy="-30" r="3.2" fill="#f2c14e"/></g>' },
    // 포포: 하트 리본 핀 (무뚝뚝한 얼굴과 대비되는 외강내유)
    ribbon: { slot: "head", mate: "popo", name: "하트 리본 핀", svg:
      '<g stroke="var(--pet-line)" stroke-width="2.8" stroke-linejoin="round">' +
      '<path d="M0 0 C-6 -10 -20 -12 -22 -4 C-24 4 -12 8 0 0 Z" fill="#f59bb8"/>' +
      '<path d="M0 0 C6 -10 20 -12 22 -4 C24 4 12 8 0 0 Z" fill="#f59bb8"/>' +
      '<path d="M-3 2 L-8 14 M3 2 L8 14" fill="none" stroke="#e57b9a" stroke-width="3"/>' +
      '<path d="M0 6 C-6 0 -6 -6 -2 -7 C0 -7 0 -5 0 -4 C0 -5 0 -7 2 -7 C6 -6 6 0 0 6 Z" fill="#ff5c8a" stroke-width="2"/></g>' },
        // ── 크리스마스 액세서리 ──
    // 맨 앞 rotate/translate는 mates.js(오티는 pet.js)의 슬롯 transform을 상쇄한다 → 안쪽은 캐릭터 SVG 좌표 그대로.
    // 슬롯 transform을 바꾸면 여기도 같이 바꿔야 한다.

    // 오티: 머리 오른쪽에 눌러쓴 산타 모자
    santa_hat: { slot: "head", mate: "oti", name: "산타 모자", svg:
      '<g transform="translate(2 7) rotate(8) scale(1.12)" stroke="var(--pet-line)" stroke-width="2.8" stroke-linejoin="round">' +
      '<path d="M-25 -7 Q-16 -30 8 -32 Q23 -30 28 -14 L34 -5" fill="#e8544e"/>' +
      '<path d="M31 -7 Q39 -9 41 -1 Q42 7 34 9 Q26 7 28 0 Z" fill="#fff8ef"/>' +
      '<path d="M-27 -7 Q-2 -13 25 -8 Q31 -4 27 3 Q0 -1 -27 5 Q-32 0 -27 -7 Z" fill="#fff8ef"/>' +
      '<path d="M-9 -24 Q-1 -29 9 -27" fill="none" stroke="#ff9990" stroke-width="2"/></g>' },

    // 실피: 머리선에 붙는 복슬복슬한 겨울 귀마개
    winter_earmuffs: { slot: "head", mate: "silpi", name: "겨울 귀마개", svg:
      '<g transform="translate(-100 -58)" stroke="var(--pet-line)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">' +
      '<path d="M49 122 C55 94 74 55 100 55 C126 55 145 94 151 122" fill="none" stroke-width="9"/>' +
      '<path d="M49 122 C55 94 74 55 100 55 C126 55 145 94 151 122" fill="none" stroke="#e8767d" stroke-width="4.5"/>' +
      '<g fill="#f59aa0"><circle cx="60.0" cy="130.0" r="6"/><circle cx="57.7" cy="138.8" r="6"/><circle cx="51.7" cy="144.3" r="6"/><circle cx="44.3" cy="144.3" r="6"/><circle cx="38.3" cy="138.8" r="6"/><circle cx="36.0" cy="130.0" r="6"/><circle cx="38.3" cy="121.2" r="6"/><circle cx="44.3" cy="115.7" r="6"/><circle cx="51.7" cy="115.7" r="6"/><circle cx="57.7" cy="121.2" r="6"/></g>' +
      '<ellipse cx="48" cy="130" rx="13" ry="16" fill="#f59aa0" stroke="none"/>' +
      '<g fill="#f59aa0"><circle cx="164.0" cy="130.0" r="6"/><circle cx="161.7" cy="138.8" r="6"/><circle cx="155.7" cy="144.3" r="6"/><circle cx="148.3" cy="144.3" r="6"/><circle cx="142.3" cy="138.8" r="6"/><circle cx="140.0" cy="130.0" r="6"/><circle cx="142.3" cy="121.2" r="6"/><circle cx="148.3" cy="115.7" r="6"/><circle cx="155.7" cy="115.7" r="6"/><circle cx="161.7" cy="121.2" r="6"/></g>' +
      '<ellipse cx="152" cy="130" rx="13" ry="16" fill="#f59aa0" stroke="none"/>' +
      '<path d="M43 124 Q47 120 52 123 M148 123 Q153 120 157 124" fill="none" stroke="#ffd3d6" stroke-width="3"/></g>' },
    
      // 포포: 입 아래로 몸을 감싸는 겨울 목도리 (몸 기울기 -14도에 맞춤)
    winter_scarf: { slot: "neck", mate: "popo", name: "겨울 목도리", svg:
      '<g transform="rotate(14) translate(-108 -150) rotate(-14 104 128)" stroke="var(--pet-line)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">' +
      '<path d="M42 147 Q104 176 167 153 L160 169 Q104 200 49 167 Z" fill="#d9636b"/>' +
      '<path d="M62 156 L59 171 M86 163 L85 180 M111 165 L112 182 M151 161 L154 172" fill="none" stroke="#fff0df" stroke-width="2.5"/>' +
      '<path d="M127 164 L145 160 L152 187 L134 191 Z" fill="#d9636b"/>' +
      '<path d="M132 178 L149 174" fill="none" stroke="#fff0df" stroke-width="2.5"/>' +
      '<path d="M136 192 L137 196 M143 190 L144 194 M150 189 L151 193" fill="none" stroke="#d9636b" stroke-width="2.5"/></g>' },

    // 복치: 등지느러미 양옆으로 뿔이 벌어진 루돌프 머리띠
    reindeer_band: { slot: "head", mate: "bokchi", name: "루돌프 머리띠", svg:
      '<g transform="rotate(18) translate(-84 -64)" stroke="var(--pet-line)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">' +
      '<path d="M56 84 Q101 48 150 80" fill="none" stroke-width="10"/>' +
      '<path d="M56 84 Q101 48 150 80" fill="none" stroke="#d95c60" stroke-width="5"/>' +
      '<path d="M71 73 C70 61 66 55 58 50 L45 49 C40 48 41 41 46 42 L54 43 L50 32 C48 27 55 25 57 30 L62 42 L66 34 C68 29 75 32 72 37 L68 47 C76 53 80 61 81 69 Z" fill="#a87046"/>' +
      '<path d="M131 68 C132 58 136 51 144 46 L140 36 C138 31 145 28 147 33 L151 42 L154 26 C155 21 162 22 161 28 L158 42 L166 39 C171 37 173 44 168 46 L156 51 C147 56 142 63 141 72 Z" fill="#a87046"/></g>' },

    // ── 개성 액세서리 ──

    // 오티: 머리를 덮는 새싹 니트 비니 (원래 새싹이 위로 보임)
    sprout_beanie: { slot: "head", mate: "oti", name: "새싹 니트 비니", svg:
      '<g transform="rotate(-14) translate(-128 -54)" stroke="var(--pet-line)" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round">' +
      '<path d="M52 66 C54 43 74 33 100 33 C126 33 146 43 148 66 Z" fill="#a8dba4"/>' +
      '<path d="M74 49 L72 59 M87 45 L86 57 M100 44 V56 M113 45 L114 57 M126 49 L128 59" fill="none" stroke="#629d5c" stroke-width="2.5"/>' +
      '<path d="M50 62 Q100 50 150 62 L156 76 Q100 62 44 76 Z" fill="#88c987"/></g>' },

    // 실피: 이마를 가로지르는 꽃 니트 머리띠
    flower_headband: { slot: "head", mate: "silpi", name: "꽃 니트 머리띠", svg:
      '<g transform="translate(-100 -58)" stroke="var(--pet-line)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">' +
      '<path d="M58 94 Q100 76 142 94 L148 105 Q100 87 52 105 Z" fill="#f4a7bf"/>' +
      '<path d="M63 100 Q100 85 137 100" fill="none" stroke="#ffd7e4" stroke-dasharray="3 6"/>' +
      '<g transform="translate(124 90) scale(1.15)" stroke-width="2.2">' +
      '<ellipse cx="0" cy="-7" rx="5" ry="7" fill="#ffbad0"/>' +
      '<ellipse cx="7" cy="0" rx="7" ry="5" fill="#ffbad0"/>' +
      '<ellipse cx="0" cy="7" rx="5" ry="7" fill="#ffbad0"/>' +
      '<ellipse cx="-7" cy="0" rx="7" ry="5" fill="#ffbad0"/>' +
      '<circle cx="0" cy="0" r="4" fill="#ffd36e"/></g></g>' },

    // 포포: 오른쪽 이마의 반창고
    bandage: { slot: "face", mate: "popo", name: "반창고 밴드", svg:
      '<g transform="translate(30 -29) rotate(-22) scale(1.4)" stroke="var(--pet-line)" stroke-width="1.8" stroke-linejoin="round">' +
      '<rect x="-15" y="-6" width="30" height="12" rx="5" fill="#f6d2b0"/>' +
      '<rect x="-5" y="-6" width="10" height="12" rx="2" fill="#fff0db" stroke="none"/>' +
      '<g fill="#bb8d6c" stroke="none">' +
      '<circle cx="-10" cy="-2" r="1"/><circle cx="-10" cy="2" r="1"/>' +
      '<circle cx="10" cy="-2" r="1"/><circle cx="10" cy="2" r="1"/></g></g>' },

    // 복치: 이마 오른쪽 위에 꽂은 물고기 머리핀
    fish_pin: { slot: "head", mate: "bokchi", name: "물고기 머리핀", svg:
      '<g transform="rotate(18) translate(-84 -64) translate(135 78) rotate(24) scale(0.95)" stroke="var(--pet-line)" stroke-width="2.4" stroke-linejoin="round">' +
      '<path d="M15 0 L27 -9 L27 9 Z" fill="#75b8e8"/>' +
      '<path d="M-4 -9 L2 -16 L8 -8" fill="#75b8e8"/>' +
      '<ellipse cx="-1" cy="0" rx="18" ry="10" fill="#92c9f0"/>' +
      '<circle cx="-10" cy="-2" r="2.3" fill="#303c52" stroke="none"/>' +
      '<path d="M-12 4 Q-7 7 -2 4" fill="none" stroke="#5c97c7" stroke-width="1.4"/></g>' },
  };

  // 친밀도(Bond)는 views/home.js. 여기서는 레벨(10마다 1)만 읽어 머리 장식 크기에 쓴다
  const bondLevel = () => (window.Bond ? Math.floor(Bond.get() / 10) + 1 : 3);

  // ── 조사: 받침 있으면 앞, 없으면 뒤 (ㄹ 받침 + 으로/로는 '로') ──
  const JOSA = { "가": ["이", "가"], "이": ["이", "가"], "는": ["은", "는"], "은": ["은", "는"], "를": ["을", "를"], "을": ["을", "를"],
                 "와": ["과", "와"], "과": ["과", "와"], "야": ["아", "야"], "아": ["아", "야"], "로": ["으로", "로"], "으로": ["으로", "로"],
                 "에게": ["에게", "에게"], "의": ["의", "의"] };
  function josa(word, j) {
    const pair = JOSA[j];
    if (!pair) return word + j;
    const ch = String(word).replace(/\s*\([^)]*\)\s*$/, "").trim().slice(-1);   // 끝의 괄호 설명은 빼고 읽음 ("학사모 (예시)" → 모)
    const code = ch.charCodeAt(0) - 0xac00;
    const hangul = code >= 0 && code <= 11171;
    const jong = hangul ? code % 28 : 0;
    const batchim = hangul ? jong !== 0 : /[0-9lmnLMN]$/.test(ch);   // 숫자·영문은 대충 읽는 소리로
    if (pair[0] === "으로" && jong === 8) return word + "로";        // ㄹ 받침
    return word + (batchim ? pair[0] : pair[1]);
  }
  function fill(s, vars) {
    return s.replace(/\{(\w+)(?:[|:]([가-힣]+))?\}/g, (_, k, j) => {
      const v = vars[k] != null ? String(vars[k]) : "";
      return j ? josa(v, j) : v;
    });
  }

  // ── 지금 메이트 (로그인 사용자의 pet_id → Pet.use) ──
  const byPid = (pid) => Object.values(MATES).find((m) => m.pid === pid && !m.candidate);
  function current() { return MATES[currentKey] || MATES[DEFAULT]; }
  function raw(m, key) {
    const md = (window.MATE_LINES || {})[m.id] || {};   // 메이트 대사/*.md → js/mate-lines.js
    return md[key] != null ? md[key] : m.lines && m.lines[key] != null ? m.lines[key] : OTI_LINES[key];
  }
  function lineOf(m, key, vars = {}) {
    let s = raw(m, key);
    if (Array.isArray(s)) s = s[Math.floor(Math.random() * s.length)];
    return s == null ? "" : fill(s, { name: m.name, ...vars });
  }
  const line = (key, vars = {}) => lineOf(current(), key, vars);
  function lines(key, vars = {}) {
    const m = current();
    const s = raw(m, key);
    return (Array.isArray(s) ? s : [s]).map((x) => fill(x, { name: m.name, ...vars }));
  }
  // ── 그리기 ──
  function grow(el) {
    const g = el.querySelector(".pet__grow");
    if (!g) return;
    const lv = el.dataset.level ? Number(el.dataset.level) : bondLevel();
    const s = lv <= 2 ? 0.8 : lv <= 4 ? 1 : lv <= 7 ? 1.2 : 1.35;   // Lv1-2 작게, 3-4 보통, 5-7 크게, 8+ 더 크게 + 꽃
    const [ox, oy] = (g.dataset.origin || "100 42").split(" ").map(Number);
    g.setAttribute("transform", `translate(${ox} ${oy}) scale(${s}) translate(${-ox} ${-oy})`);
    el.dataset.bloom = lv >= 8 ? "1" : "";
  }
  /** 입은 액세서리 그리기. el._acc({자리: 상품}, 미리보기·비교 페이지) 또는 Progress.equipped({상품: true}).
   *  메이트 전용(mate)이면 그 메이트일 때만 */
  function dress(el) {
    const ids = el._acc ? Object.values(el._acc) : Object.keys((window.Progress && Progress.equipped) || {});
    el.querySelectorAll(".acc").forEach((slot) => {
      const id = ids.find((x) => ACCESSORIES[x] && ACCESSORIES[x].slot === slot.dataset.slot &&
                                  (!ACCESSORIES[x].mate || ACCESSORIES[x].mate === el.dataset.mate));
      slot.innerHTML = id ? ACCESSORIES[id].svg : "";   // 코드에 고정된 SVG 문자열만 넣는다
    });
  }
  function apply(el, m, variant) {
    const c = { ...m.colors, ...((m.variants || {})[variant] || {}) };
    for (const [k, v] of Object.entries(c)) if (typeof v === "string") el.style.setProperty("--pet-" + k, v);
  }

  // 생각 구름 — think 표정일 때 머리 오른쪽 위에 뜬다 (css/app.css .pet__cloud). 메이트 SVG 밖에 겹쳐서 4종 모두 같은 구름.
  // 작은 원 → 중간 원 → 구름 순서로 피어오르고, 구름 안에서 점 세 개가 차례로 깜빡인다. 선 색은 메이트 선(--pet-line)
  const CLOUD = `<span class="pet__cloud" aria-hidden="true"><svg viewBox="0 0 112 100" xmlns="http://www.w3.org/2000/svg">
  <circle class="pet__cloud-tail pet__cloud-tail--1" cx="9" cy="91" r="3.6"/>
  <circle class="pet__cloud-tail pet__cloud-tail--2" cx="22" cy="79" r="5.6"/>
  <g class="pet__cloud-body">
    <path d="M30 60 a14 14 0 0 1 -4 -27 a20 20 0 0 1 30 -20 a18 18 0 0 1 30 4 a16 16 0 0 1 10 30 a13 13 0 0 1 -14 13 a16 16 0 0 1 -26 2 a14 14 0 0 1 -26 -2 Z"/>
    <g class="pet__cloud-dots"><circle cx="47" cy="39" r="4"/><circle cx="61" cy="39" r="4"/><circle cx="75" cy="39" r="4"/></g>
  </g>
</svg></span>`;

  /** opts: onPet, kind(pet ID), mate(key, 비교 페이지), variant(색 변형), level(친밀도 레벨 고정), accessories({id: id} 고정) */
  function mount(el, { onPet, kind, mate, variant, level, accessories } = {}) {
    const m = (mate && MATES[mate]) || (kind && byPid(kind)) || current();
    el.innerHTML = m.svg + CLOUD; // 코드에 고정된 SVG 문자열만 넣는다
    el.dataset.mood = "idle";
    el.dataset.petMounted = m.id;
    el.dataset.mate = m.id;
    el.dataset.pet = m.pid || "";
    el.dataset.anim = (m.tap && m.tap.anim) || "jump";
    if (level) el.dataset.level = level; else delete el.dataset.level;
    el._acc = accessories || null;
    apply(el, m, variant);
    grow(el);
    dress(el);
    let busy = false;
    const interactive = el.tagName === "BUTTON";

    // 가끔 눈 깜빡임
    (function blinkLoop() {
      setTimeout(() => {
        if (el.dataset.mood === "idle") {
          el.dataset.mood = "blink";
          setTimeout(() => { if (el.dataset.mood === "blink") el.dataset.mood = "idle"; }, 140);
        }
        if (el.isConnected) blinkLoop(); // 화면을 떠난 펫은 멈춘다
      }, 2500 + Math.random() * 2500);
    })();

    if (!interactive) return;
    el.addEventListener("click", () => {
      if (busy || el.dataset.lock) return;
      busy = true;
      el.dataset.mood = (m.tap && m.tap.mood) || "happy";   // 메이트마다 쓰다듬을 때 표정 (복치: shy)
      el.classList.remove("is-jumping");
      void el.offsetWidth; // 애니메이션 재시작
      el.classList.add("is-jumping");
      spawnHearts(el);   // 쓰다듬기는 반응만 (친밀도는 개념을 통과해야 오른다)
      onPet && onPet(m);
      setTimeout(() => {
        el.dataset.mood = "idle";
        el.classList.remove("is-jumping");
        busy = false;
      }, 900);
    });
  }

  /**
   * 쓰다듬기 반응: 하트(메이트마다 다른 글자)가 머리 위에서 퍼지며 떠오른다.
   * 크기 · 퍼짐 · 높이는 펫 크기에 맞춘다 (홈 큰 캐릭터에서도 잘 보이게). 기준이 되는 부모에 position이 없으면 relative를 준다
   * (없으면 하트가 엉뚱한 조상 기준으로 그려져 화면 위쪽에 작게 뜬다).
   */
  function spawnHearts(el) {
    const host = el.parentElement;
    if (getComputedStyle(host).position === "static") host.style.position = "relative";
    const m = MATES[el.dataset.mate] || MATES[DEFAULT];
    const ch = (m.tap && m.tap.particle) || "♥";
    const petBox = el.getBoundingClientRect();
    const hostBox = host.getBoundingClientRect();
    const size = Math.max(18, Math.min(38, petBox.width * 0.16));
    const cx = petBox.left - hostBox.left + petBox.width / 2;
    const top = petBox.top - hostBox.top + petBox.height * 0.3;
    for (let i = 0; i < 5; i++) {
      const h = document.createElement("span");
      h.className = "heart heart--" + m.id;
      h.textContent = ch;
      h.style.left = cx + "px";
      h.style.top = top + "px";
      h.style.fontSize = size * (i === 2 ? 1.25 : 0.85 + Math.random() * 0.25) + "px";
      h.style.setProperty("--dx", ((i - 2) * petBox.width * 0.2).toFixed(0) + "px");
      h.style.setProperty("--rise", -(petBox.height * 0.2 + 16).toFixed(0) + "px");
      h.style.animationDelay = Math.abs(i - 2) * 0.06 + "s";
      host.appendChild(h);
      setTimeout(() => h.remove(), 1400);
    }
  }

  /** 표정 고정. "idle"이면 고정을 풀고 기본 표정으로 */
  function mood(el, m) {
    if (!el) return;
    // 생각 구름은 화면에 있던 펫이 생각을 '시작'할 때만 피어오른다. 다시 그린 화면(생성 진행 2.5초 폴링 등)에서는 그냥 떠 있게
    const cloud = el.querySelector(".pet__cloud");
    if (cloud) cloud.classList.toggle("is-pop", m === "think" && el.isConnected && el.dataset.mood !== "think");
    if (m === "idle") delete el.dataset.lock;
    else el.dataset.lock = "1";
    el.dataset.mood = m;
    if (m === "happy") {
      el.classList.remove("is-jumping");
      void el.offsetWidth;
      el.classList.add("is-jumping");
      if (el.parentElement) spawnHearts(el);
    }
  }

  /** 장착이 바뀐 뒤 화면의 모든 메이트에 다시 입힘 */
  function redress() { document.querySelectorAll("[data-pet-mounted]").forEach(dress); }

  /** 새 메이트 등록 (js/mates.js). candidate: true면 고르기 화면에는 안 나오고 비교 페이지(mates.html)에만 */
  function register(m) { MATES[m.id] = m; }
  const kindOf = (m) => ({ id: m.pid, key: m.id, name: m.name, desc: m.motif, personality: m.personality });

  window.Pet = {
    mount, mood, line, lines, lineOf, josa, current, redress, register, ROLE, ACCESSORIES,
    /** 고를 수 있는 학습메이트 [{id: pet ID, key, name, desc(부제목), personality}] (pet ID 순) */
    get KINDS() { return Object.values(MATES).filter((m) => m.pid && !m.candidate).sort((a, b) => a.pid.localeCompare(b.pid)).map(kindOf); },
    /** 사용자의 학습메이트 ID ("none"·null이면 기본 모양만 유지 — 화면은 ctx.pet 으로 펫을 숨긴다) */
    use(pid) { const m = byPid(pid); currentKey = m ? m.id : DEFAULT; },
    kind: (pid) => { const m = byPid(pid); return m ? kindOf(m) : null; },
    /** 프로필 이미지 (img/avatars/<key>.svg) */
    avatar: (pid) => { const m = (pid && byPid(pid)) || current(); return `img/avatars/${m.id}.svg`; },
    /** all=true면 후보까지 (비교 페이지) */
    list: (all) => Object.values(MATES).filter((m) => all || !m.candidate),
    get: (key) => MATES[key],
    get ID() { return current().pid; },
    get NAME() { return current().name; },
  };
})();
