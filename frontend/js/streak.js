/*
 * 스트릭(연속 출석) — 출석 기록은 js/progress.js 하나에 둔다 (보상의 스트릭 계수 · 스트릭 정지권 · 홈 잔디와 같은 기록).
 *   출석 기준은 Progress.ATTENDANCE: "explain" = 그날 설명을 한 번이라도 제출 (기본) / "open" = 앱을 연 날.
 *   정지권으로 메운 날은 연속을 이어 주되 일수에 더하지 않는다.
 *
 *   Streak.touch()        "open"일 때만 오늘 출석 표시 (화면을 옮길 때마다 불러도 하루 한 번)
 *   Streak.count()        오늘(또는 어제)까지 이어진 연속 출석 일수
 *   Streak.best()         지금까지 가장 길었던 연속 일수
 *   Streak.week(offset)   이번 주(월~일) 기준 offset주 전후의 7일 [{date, key, on, frozen, today, future}]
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

  window.Streak = { touch, count, best, week, WEEKDAY, flame, cheer };
})();
