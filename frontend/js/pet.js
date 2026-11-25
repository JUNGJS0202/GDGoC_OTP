/*
 * 학습메이트(펫) — 오리지널 캐릭터.
 * 둥근 찹쌀떡 몸 + 머리 위 새싹(이해가 자라는 느낌) + 파란 과제 노트.
 * 표정: idle(기본) / happy(쓰다듬을 때·통과) / blink(눈 깜빡임) / think(채점 기다릴 때) / sad(아쉬울 때)
 *
 * 세 친구(pet1~pet3) 중 하나를 고른다 (백엔드 users.pet_id, PATCH /api/auth/me). 백엔드는 ID만 저장하고
 * 이름 · 색 · 성격은 여기 KINDS가 정한다. 그림이 정해지기 전까지는 같은 몸에 색만 다르다 (css/home.css .pet[data-pet]).
 * 새 친구는 KINDS 뒤에 추가만 하고, 쓰던 ID를 다른 친구에게 다시 쓰지 않는다 (backend auth.PET_IDS 와 같은 규칙).
 *
 * 사용:  Pet.use("pet2")                         지금 사용자의 학습메이트 (app.js가 로그인 때 부름). Pet.NAME = 그 이름
 *        Pet.mount(el, { onPet, kind })           el이 <button>이면 쓰다듬기 가능. kind 없으면 지금 학습메이트
 *        Pet.mood(el, "think")                    표정 고정 (다시 "idle"로 풀기)
 */
(function () {
  const KINDS = [
    { id: "pet1", name: "오티", desc: "차분하게 끝까지 들어 주는 친구" },
    { id: "pet2", name: "모모", desc: "궁금한 게 많은 질문 대장" },
    { id: "pet3", name: "소다", desc: "하나하나 꼼꼼히 짚어 보는 친구" },
  ];
  let current = KINDS[0];
  const SVG = `
<svg viewBox="0 0 200 210" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <ellipse class="pet__shadow" cx="100" cy="198" rx="54" ry="7" fill="rgba(47,91,227,.14)"/>
  <g class="pet__body-wrap" style="stroke:var(--pet-line)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">
    <!-- 새싹 -->
    <g class="pet__sprout">
      <path d="M100 42 C100 34 100 28 101 20" fill="none"/>
      <path d="M101 24 C90 12 78 16 76 22 C86 28 96 28 101 24 Z" style="fill:var(--pet-leaf)"/>
      <path d="M101 22 C110 8 124 10 126 16 C118 24 108 26 101 22 Z" style="fill:var(--pet-leaf)"/>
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
  </g>
</svg>`;

  function mount(el, { onPet, kind } = {}) {
    el.innerHTML = SVG; // 코드에 고정된 SVG 문자열만 넣는다
    el.dataset.mood = "idle";
    el.dataset.pet = kind || current.id;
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
      el.dataset.mood = "happy";
      el.classList.remove("is-jumping");
      void el.offsetWidth; // 애니메이션 재시작
      el.classList.add("is-jumping");
      spawnHearts(el);
      onPet && onPet();
      setTimeout(() => {
        el.dataset.mood = "idle";
        el.classList.remove("is-jumping");
        busy = false;
      }, 900);
    });
  }

  function spawnHearts(el) {
    const host = el.parentElement;
    const petBox = el.getBoundingClientRect();
    const hostBox = host.getBoundingClientRect();
    for (let i = 0; i < 3; i++) {
      const h = document.createElement("span");
      h.className = "heart";
      h.textContent = "♥";
      h.style.left = petBox.left - hostBox.left + petBox.width / 2 + "px";
      h.style.top = petBox.top - hostBox.top + 40 + "px";
      h.style.setProperty("--dx", (i - 1) * 34 + "px");
      h.style.animationDelay = i * 0.08 + "s";
      host.appendChild(h);
      setTimeout(() => h.remove(), 1300);
    }
  }

  /** 표정 고정. "idle"이면 고정을 풀고 기본 표정으로 */
  function mood(el, m) {
    if (!el) return;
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

  window.Pet = {
    mount, mood, KINDS,
    /** 사용자의 학습메이트 ID ("none"·null이면 기본 모양만 유지 — 화면은 ctx.pet 으로 펫을 숨긴다) */
    use(id) { current = KINDS.find((k) => k.id === id) || KINDS[0]; },
    kind: (id) => KINDS.find((k) => k.id === id) || null,
    get ID() { return current.id; },
    get NAME() { return current.name; },
  };
})();
