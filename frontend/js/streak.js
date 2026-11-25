/*
 * 스트릭(연속 출석) — 앱을 연 날을 브라우저에 기록한다 (localStorage otp.days, 사용자별 · 서버에는 아직 없음).
 *
 *   Streak.touch()        오늘 출석 표시 (화면을 열 때마다 불러도 하루 한 번만 기록)
 *   Streak.count()        오늘(또는 어제)까지 이어진 연속 출석 일수. 하루라도 비면 다시 1부터
 *   Streak.best()         지금까지 가장 길었던 연속 일수
 *   Streak.week(offset)   이번 주(월~일) 기준 offset주 전후의 7일 [{date, key, on, today, future}]
 *
 * 보상 정책 초안의 스트릭 계수(1 + α_t)는 아직 쓰지 않는다. 화면에는 일수만 보여 준다.
 */
(function () {
  const KEY = "otp.days";
  const KEEP = 400; // 최근 400일만 보관
  const pad = (n) => String(n).padStart(2, "0");
  const dayKey = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const today = () => { const d = new Date(); d.setHours(0, 0, 0, 0); return d; };

  const days = () => new Set(UI.store.get(KEY, []));

  function touch() {
    const set = days();
    const k = dayKey(today());
    if (set.has(k)) return false;
    set.add(k);
    UI.store.set(KEY, [...set].sort().slice(-KEEP));
    return true;
  }

  function runFrom(set, start) {
    let n = 0;
    for (let d = start; set.has(dayKey(d)); d = addDays(d, -1)) n++;
    return n;
  }

  function count() {
    const set = days();
    const t = today();
    // 오늘 아직 안 열었어도(자정 직후 등) 어제까지 이어졌으면 끊긴 것으로 보지 않는다
    return set.has(dayKey(t)) ? runFrom(set, t) : runFrom(set, addDays(t, -1));
  }

  function best() {
    const list = [...days()].sort();
    let max = 0, run = 0, prev = null;
    for (const k of list) {
      const d = new Date(k + "T00:00:00");
      run = prev && dayKey(addDays(prev, 1)) === k ? run + 1 : 1;
      max = Math.max(max, run);
      prev = d;
    }
    return max;
  }

  function week(offset = 0) {
    const set = days();
    const t = today();
    const monday = addDays(t, -((t.getDay() + 6) % 7) + offset * 7);
    return Array.from({ length: 7 }, (_, i) => {
      const d = addDays(monday, i);
      const k = dayKey(d);
      return { date: d, key: k, on: set.has(k), today: k === dayKey(t), future: d > t };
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
      if (!n) return "오늘 열면 켜져요";
      if (n === 1) return "내일도 이어 가요!";
      if (n < 3) return "불씨를 지켜 주세요";
      if (n < 7) return "불붙었어요! 계속!";
      if (n < 14) return "일주일 넘게 활활!";
      return "꺼지지 않는 불꽃!";
    }
    if (!n) return "오늘 한 번 열면 불꽃이 켜져요!";
    if (n === 1) return "첫 불꽃이 켜졌어요! 내일도 와서 이어 가요.";
    if (n < 3) return "불씨가 살아나고 있어요. 내일도 꼭 지켜 주세요!";
    if (n < 7) return "불붙었어요! 매일 와서 불꽃을 지켜 주세요.";
    if (n < 14) return "일주일 넘게 활활! 이 기세 그대로 가요.";
    return "꺼지지 않는 불꽃이에요. 정말 대단해요!";
  }

  window.Streak = { touch, count, best, week, WEEKDAY, flame, cheer };
})();
