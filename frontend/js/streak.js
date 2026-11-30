/*
 * 스트릭(연속 출석) — 출석 기록은 js/progress.js 하나에 둔다 (보상의 스트릭 계수 · 스트릭 정지권 · 홈 잔디와 같은 기록).
 *   출석 기준은 Progress.ATTENDANCE: "explain" = 그날 설명을 한 번이라도 제출 (기본) / "open" = 앱을 연 날.
 *   정지권으로 메운 날은 연속을 이어 주되 일수에 더하지 않는다.
 *
 *   Streak.touch()        "open"일 때만 오늘 출석 표시 (화면을 옮길 때마다 불러도 하루 한 번)
 *   Streak.count()        오늘(또는 어제)까지 이어진 연속 출석 일수
 *   Streak.best()         지금까지 가장 길었던 연속 일수
 *   Streak.week(offset)   이번 주(월~일) 기준 offset주 전후의 7일 [{date, key, on, frozen, today, future}]
 *   Streak.flameButton(lit) 누르면 불씨 · 불똥이 우수수 튀는 불꽃 버튼 (연달아 누를수록 더 많이) — 홈 스트릭 카드 · 오른쪽 패널
 */
(function () {
  const pad = (n) => String(n).padStart(2, "0");
  const dayKey = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const today = () => { const d = new Date(); d.setHours(0, 0, 0, 0); return d; };
  const byExplain = () => Progress.ATTENDANCE === "explain";

  function touch() {
    if (byExplain()) return false;
    const was = Progress.dayInfo(Progress.today()).active;
    Progress.markActive();
    return !was;
  }
  const count = () => Progress.streak();
  const best = () => Progress.best();

  function week(offset = 0) {
    const t = today();
    const monday = addDays(t, -((t.getDay() + 6) % 7) + offset * 7);
    return Array.from({ length: 7 }, (_, i) => {
      const d = addDays(monday, i);
      const k = dayKey(d);
      const x = Progress.dayInfo(k);
      return { date: d, key: k, on: x.active, frozen: x.frozen, today: k === dayKey(t), future: d > t };
    });
  }

  const WEEKDAY = ["일", "월", "화", "수", "목", "금", "토"];

  // 불꽃 그림 (오리지널). 코드에 고정된 문자열이라 innerHTML로 넣는다. lit=false면 회색(아직 출석 전)
  const FLAME = `
<svg viewBox="0 0 120 132" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <circle class="flame__spark flame__spark--1" cx="22" cy="30" r="8"/>
  <circle class="flame__spark flame__spark--2" cx="34" cy="12" r="5"/>
  <circle class="flame__spark flame__spark--3" cx="100" cy="46" r="10"/>
  <g class="flame__body">
    <path class="flame__outer" d="M62 10c6 18 20 26 28 40 6 10 10 22 8 36-3 26-22 42-40 42S20 114 18 90c-2-18 6-32 16-42 2 10 6 16 12 20-2-22 4-42 16-58z"/>
    <path class="flame__core" d="M58 66c8 10 20 18 20 34 0 13-9 20-20 20s-20-7-20-20c0-14 12-22 20-34z"/>
  </g>
</svg>`;
  function flame(lit = true) {
    const el = document.createElement("span");
    el.className = "flame" + (lit ? " is-lit" : "");
    el.innerHTML = FLAME;
    return el;
  }

  const reduce = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /**
   * 누르면: 불꽃은 살짝 일렁이기만 하고, 불씨(작고 밝은 점) · 불똥(길게 튀는 조각)이 위로 우수수 흩어진다.
   * 1.2초 안에 연달아 누르면 한 번에 튀는 양이 늘어난다 (최대 3배). 꺼진 불꽃도 잠깐 붙는다
   */
  function ignite(host) {
    const f = host.querySelector(".flame");
    if (!f) return;
    f.classList.remove("is-whoosh");
    void f.offsetWidth;   // 연달아 눌러도 처음부터 다시
    f.classList.add("is-whoosh");
    clearTimeout(host._whoosh);
    host._whoosh = setTimeout(() => f.classList.remove("is-whoosh"), 1000);
    if (navigator.vibrate) try { navigator.vibrate(15); } catch { /* 지원 안 함 */ }
    if (reduce()) return;
    const now = Date.now();
    host._combo = now - (host._last || 0) < 1200 ? Math.min(3, (host._combo || 1) + 0.5) : 1;
    host._last = now;
    const glow = document.createElement("span");
    glow.className = "flame-glow";
    host.append(glow);
    setTimeout(() => glow.remove(), 700);
    const n = Math.round(24 * host._combo);
    for (let i = 0; i < n; i++) {
      const streak = Math.random() < 0.3;   // 30%는 길게 튀는 불똥, 나머지는 작은 불씨
      const e = document.createElement("span");
      e.className = streak ? "flame-ember flame-ember--streak" : "flame-ember";
      const a = (-90 + (Math.random() - 0.5) * 150) * (Math.PI / 180);   // 위쪽 넓은 부채꼴
      const d = (streak ? 60 : 28) + Math.random() * (streak ? 70 : 60);
      const dx = Math.cos(a) * d, dy = Math.sin(a) * d;
      e.style.setProperty("--dx", dx.toFixed(1) + "px");
      e.style.setProperty("--dy", dy.toFixed(1) + "px");
      e.style.setProperty("--fall", (10 + Math.random() * 24).toFixed(1) + "px");   // 끝에서 살짝 떨어짐
      e.style.setProperty("--rot", (Math.atan2(dy, dx) * 180 / Math.PI + 90).toFixed(0) + "deg");
      e.style.setProperty("--s", (streak ? 2.5 + Math.random() * 1.5 : 2.5 + Math.random() * 4.5).toFixed(1) + "px");
      e.style.setProperty("--t", (0.7 + Math.random() * 0.6).toFixed(2) + "s");
      e.style.left = 50 + (Math.random() - 0.5) * 30 + "%";
      e.style.animationDelay = (Math.random() * 0.18).toFixed(2) + "s";
      host.append(e);
      setTimeout(() => e.remove(), 1600);
    }
  }
  function flameButton(lit = true, label = "불꽃 키우기") {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "flame-btn";
    b.setAttribute("aria-label", label);
    b.append(flame(lit));
    b.addEventListener("click", (e) => { e.stopPropagation(); ignite(b); });
    return b;
  }

  /** 연속 일수에 맞춘 응원 한마디. short = 모바일 홈 스트릭 카드 제목 옆 한 줄용 (10자 안팎) */
  function cheer(n, short) {
    if (short) {
      if (!n) return byExplain() ? "설명하면 켜져요" : "오늘 열면 켜져요";
      if (n === 1) return "내일도 이어 가요!";
      if (n < 3) return "불씨를 지켜 주세요";
      if (n < 7) return "불붙었어요! 계속!";
      if (n < 14) return "일주일 넘게 활활!";
      return "꺼지지 않는 불꽃!";
    }
    if (!n) return byExplain() ? "오늘 개념 하나를 설명하면 불꽃이 켜져요!" : "오늘 한 번 열면 불꽃이 켜져요!";
    if (n === 1) return "첫 불꽃이 켜졌어요! 내일도 이어 가요.";
    if (n < 3) return "불씨가 살아나고 있어요. 내일도 꼭 지켜 주세요!";
    if (n < 7) return "불붙었어요! 매일 조금씩 불꽃을 지켜 주세요.";
    if (n < 14) return "일주일 넘게 활활! 이 기세 그대로 가요.";
    return "꺼지지 않는 불꽃이에요. 정말 대단해요!";
  }

  // 잔디 칸은 어디서나 16px 정사각형 (css/reward.css --cell과 같은 값). 카드 너비에 들어가는 만큼의 주를 보여 주고,
  // 남는 폭은 칸 사이(가로 · 세로 같게)에 나눠 오른쪽 끝까지 맞춘다. 기록은 최근 400일만 받아서 최대 1년(53주)
  const CELL = 16, GAP = 4, MAX_WEEKS = 53;

  /**
   * 출석 잔디 카드 (홈 · 프로필, 모바일 · 데스크탑 공용). 진하기 = 그날 통과한 개념 수 (js/progress.js)
   *   title   카드 제목
   */
  function grassCard({ title = "출석 잔디" } = {}) {
    const { h, icon } = UI;
    const months = h("div.grass__months");
    const colsEl = h("div.grass__cols");
    const grass = h("div.grass", { role: "img" },
      h("div.grass__dow", WEEKDAY.map((d, i) => h("span", i % 2 ? d : ""))),
      h("div.grass__body", months, colsEl));
    const cell = (c) => h("span.grass__c" + (c.future ? ".is-future" : c.frozen ? ".is-frozen" : ".l" + c.level), {
      title: c.future ? "" : `${c.day} · ${c.frozen ? "정지권으로 쉼" : c.active ? `출석 · 통과 ${c.passed}개` : "쉼"}`,
    });
    const draw = (n) => {
      const cols = Progress.grass(n);
      const starts = cols.map((col) => col.find((c) => c.day.endsWith("-01")));
      // 달이 시작하는 주에 이름을 쓴다. 첫 주에도 쓰되, 바로 다음 주에 새 달이 시작하면 글자가 겹치니 뺀다
      months.replaceChildren(...cols.map((col, i) => {
        const first = starts[i] || (i === 0 && !starts[1] ? col[0] : null);
        return h("span.grass__m", first ? Number(first.day.slice(5, 7)) + "월" : "");
      }));
      colsEl.replaceChildren(...cols.map((col) => h("div.grass__col", col.map(cell))));
      const active = cols.flat().filter((c) => c.active).length;
      grass.setAttribute("aria-label", `최근 ${n}주 출석 ${active}일`);
    };
    const card = h("section.card.grass-card", { "aria-label": "출석 잔디" },
      h("div.grass-card__head",
        h("div.grass-streak", h("p", h("strong", title)),
          Progress.freezes ? h("span.chip.chip--freeze", { title: "스트릭 정지권" }, "❄ " + Progress.freezes) : null),
        h("a.points", { href: "#/shop", "aria-label": "상점 가기" }, h("strong", Progress.points.toLocaleString()), h("span", "P"), icon("arrow", 16))),
      grass,
      h("div.grass-card__foot",
        h("span.grass__legend", "적음", [1, 2, 3, 4].map((l) => h("span.grass__c.l" + l)), "많음",
          h("span.grass__c.is-frozen", { style: { marginLeft: "10px" } }), "정지권")));
    let shown = 0;
    // 높이가 변하지 않는 달 이름 줄의 너비를 잰다 (칸을 다시 그려도 관찰이 되풀이되지 않음)
    new ResizeObserver(() => {
      const w = months.clientWidth;
      if (!w) return;
      const n = Math.max(2, Math.min(MAX_WEEKS, Math.floor((w + GAP) / (CELL + GAP))));
      card.style.setProperty("--gap", Math.floor(((w - n * CELL) / (n - 1)) * 100) / 100 + "px");
      if (n !== shown) draw((shown = n));
    }).observe(months);
    return card;
  }

  window.Streak = { touch, count, best, week, WEEKDAY, flame, flameButton, ignite, cheer, grassCard };
})();
