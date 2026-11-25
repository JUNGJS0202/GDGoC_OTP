/*
 * 번들 보상 계산 — 순수 함수만 (저장은 progress.js). 「펫 및 보상 계획.md」의 초안 공식.
 *
 *   번들별 보상 = 기본 × 목표 계수 × 개념 종류 계수 × 스트릭 계수 × 질문 계수   (개념 설명이 학습 목표의 통과 기준을 넘을 때)
 *   스트릭 계수 = 1 + α_t,  α_t = α_max (1 − e^(−t/τ1))          t = 연속 출석 일수 (오늘 포함)
 *   질문 계수   = 1 − β_t,  β_t = 0 (t < 3),  β_max (1 − e^(−(t−2)/τ2)) (t ≥ 3)   t = 통과한 설명의 시도 번호(try_no)
 *   완주 보너스 = Σ 번들 보상 × 완주 비율 (과제의 모든 개념을 통과했을 때 한 번)
 *   오류 신고 보너스 = 번들 보상 × 오류 신고 계수 (하루 상한 있음)
 *
 * 브라우저에서는 window.Reward, node 테스트에서는 module.exports.
 * 계수는 CONFIG 한 곳에서만 바꾼다. 서버로 옮길 때 같은 식·같은 값을 쓰면 된다.
 */
(function (root) {
  const CONFIG = {
    base: 500,
    goal: { flow: 1.0, explain: 1.2, exam: 1.2 },          // 흐름만 이해 / 설명할 수 있게 / 시험 대비
    kind: { prereq: 0.6, todo: 1.0 },                      // 선행(이론·이미 있는 코드) / TODO(과제가 요구하는 것)
    streak: { alphaMax: 0.2, tau: 4.7 },                   // 14일쯤 1.19
    attempt: { betaMax: 0.1, tau: 2.17, free: 2 },          // 2번까지는 감점 없음, 7번째 0.09
    reportRatio: 0.2,
    completionRatio: 0.4,
    dailyBundleCap: 30,
    dailyReportCap: 5,
  };

  /** 개념 종류 계수의 구분: TODO(kind todo·question 또는 solve 모드 role task) / 그 밖은 선행 */
  function kindClass(concept) {
    const c = concept || {};
    return c.role === "task" || c.kind === "todo" || c.kind === "question" ? "todo" : "prereq";
  }

  function streakCoef(days, cfg = CONFIG) {
    const t = Math.max(0, Number(days) || 0);
    return 1 + cfg.streak.alphaMax * (1 - Math.exp(-t / cfg.streak.tau));
  }

  function attemptCoef(tryNo, cfg = CONFIG) {
    const t = Math.max(1, Number(tryNo) || 1);
    if (t <= cfg.attempt.free) return 1;
    return 1 - cfg.attempt.betaMax * (1 - Math.exp(-(t - cfg.attempt.free) / cfg.attempt.tau));
  }

  /**
   * 번들 하나의 보상.
   * @param {{goal:string, concept:{kind,role}, streakDays:number, tryNo:number}} p
   * @returns {{points:number, factors:{base,goal,kind,streak,attempt}}}
   */
  function bundleReward(p, cfg = CONFIG) {
    const f = {
      base: cfg.base,
      goal: cfg.goal[p.goal] != null ? cfg.goal[p.goal] : 1,
      kind: cfg.kind[kindClass(p.concept)],
      streak: streakCoef(p.streakDays, cfg),
      attempt: attemptCoef(p.tryNo, cfg),
    };
    return { points: Math.round(f.base * f.goal * f.kind * f.streak * f.attempt), factors: f };
  }

  function completionBonus(bundlePoints, cfg = CONFIG) {
    const sum = (bundlePoints || []).reduce((s, x) => s + (Number(x) || 0), 0);
    return Math.round(sum * cfg.completionRatio);
  }

  function reportBonus(bundlePoints, cfg = CONFIG) {
    return Math.round((Number(bundlePoints) || 0) * cfg.reportRatio);
  }

  /** 보상 설명 한 줄 (토스트·결과 카드용) */
  function describe(factors) {
    const x = (v) => "×" + (Math.round(v * 100) / 100).toFixed(2).replace(/0$/, "").replace(/\.0$/, "");
    return `목표 ${x(factors.goal)} · 개념 ${x(factors.kind)} · 스트릭 ${x(factors.streak)} · 시도 ${x(factors.attempt)}`;
  }

  const api = { CONFIG, kindClass, streakCoef, attemptCoef, bundleReward, completionBonus, reportBonus, describe };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Reward = api;
})(typeof window !== "undefined" ? window : globalThis);
