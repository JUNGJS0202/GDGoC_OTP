/*
 * 가짜 서버 — 백엔드 없이 화면을 볼 때만 쓴다 (file:// 로 열거나 ?mock=1).
 * 응답 모양은 backend/app/main.py 와 같다. 실제 서버를 쓸 때는 이 파일이 아무 일도 하지 않는다.
 * 과제 데이터는 메모리에만 있어서 새로고침하면 처음 상태(demo 계정의 예시 과제 하나)로 돌아간다.
 * 계정 · 로그인 상태만 localStorage(otp.mock.auth)에 남는다. 미리보기 계정: demo / demo1234
 * 포인트 · 출석 · 상점 · 친밀도 · 뱃지(backend progress.py · shop.py 흉내)는 js/progress.js의 엔진(createProgress)이
 * 브라우저에 사용자별로 저장한다 (otp.mock.progress · otp.mock.bond · otp.mock.badges, 처음 한 번 예시 기록).
 * (미리보기 전용 가짜 값이다. 실제 서버의 계정과는 상관없다)
 */
(function () {
  const now = () => Date.now() / 1000;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const STAGES = ["queued", "validating", "parsing", "chunking", "extracting", "generating", "ready"];
  const THRESHOLD = { flow: 50, explain: 65, exam: 80 };
  const GOAL_LABEL = { flow: "흐름만 이해", explain: "설명할 수 있게", exam: "시험 대비" };
  const SCOPE_LABEL = { solve: "과제 해결에 필요한 것만", full: "파일 전체" };

  const SAMPLE = [
    "def fact(n):",
    '    """n! 을 재귀로 계산한다."""',
    "    if n == 0:",
    "        return 1",
    "    return n * fact(n - 1)",
    "",
    "",
    "def fib(n, memo=None):",
    "    # TODO: memo 딕셔너리로 중복 계산을 없애 보세요",
    "    if memo is None:",
    "        memo = {}",
    "    raise NotImplementedError",
    "",
    "",
    "print(fact(5))",
  ];

  function concept(id, order, name, summary, kind, ranges, extra = {}) {
    return { id, order, name, summary, kind, ranges, role: null, needs: [], used_by: [], origin: null, ...extra };
  }
  function bundleFor(c) {
    const pts = {
      c1: ["n이 0이면 더 부르지 않고 1을 돌려준다", "종료 조건이 없으면 호출이 끝없이 이어진다"],
      c2: ["fact는 자기 자신을 n-1로 다시 부른다", "돌아온 값에 n을 곱해 결과를 만든다", "입력이 작아지다가 종료 조건에 닿는다"],
      c3: ["이미 계산한 값을 memo에 저장한다", "memo에 있으면 다시 계산하지 않고 꺼내 쓴다", "fib(n-1)+fib(n-2)를 memo와 함께 넘긴다"],
    }[c.id] || ["핵심 동작을 설명한다", "입력과 출력을 말한다"];
    const lessons = {
      c1: [
        { type: "explain", text: "재귀 함수는 **언제 멈출지**를 먼저 정해야 해요. `fact`에서는 `n == 0`일 때 `1`을 돌려주고 끝납니다.\n수학에서도 $0! = 1$ 로 정의해요." },
        { type: "code_ref", file: null, lines: [3, 4], note: "여기가 종료 조건이에요" },
        { type: "pitfall", text: "종료 조건을 빼먹으면 `RecursionError`가 나요." },
        { type: "check", text: "fact(-1)을 부르면 어떻게 될까요?" },
      ],
      c2: [
        { type: "explain", text: "`fact(n)`은 `fact(n - 1)`의 결과에 `n`을 곱해요.\n- fact(3) = 3 × fact(2)\n- fact(2) = 2 × fact(1)\n- fact(1) = 1 × fact(0)" },
        { type: "code_ref", file: null, lines: [5, 5], note: "자기 자신을 더 작은 입력으로 불러요" },
        { type: "math", latex: "n! = n \\times (n-1)!" },
        { type: "check", text: "fact(3)은 몇 번 호출될까요?" },
      ],
      c3: [
        { type: "requirement", text: "`fib(n)`이 같은 값을 두 번 계산하지 않도록 `memo`를 써서 완성해야 해요." },
        { type: "io", inputs: [{ name: "n", type: "int", shape: "", desc: "0 이상" }, { name: "memo", type: "dict", shape: "", desc: "계산해 둔 값" }],
          outputs: [{ name: "반환값", type: "int", shape: "", desc: "n번째 피보나치 수" }], note: "fib(0)=0, fib(1)=1" },
        { type: "tools", items: [{ name: "dict", why: "n → 결과 저장" }, { name: "in 연산자", why: "이미 계산했는지 확인" }], text: "" },
        { type: "approach", steps: ["memo에 n이 있으면 바로 돌려준다", "종료 조건(n < 2)을 처리한다", "두 하위 문제를 memo와 함께 부르고 결과를 저장한다"] },
        { type: "code_ref", file: null, lines: [8, 12], note: "TODO 위치" },
      ],
    }[c.id];
    return {
      status: "ok", attempts: 1, ready_at: now(),
      lesson: { concept_id: c.id, title: c.name, blocks: lessons || [{ type: "explain", text: c.summary }] },
      rubric: {
        concept_id: c.id,
        task: { c1: "fact(0)은 왜 바로 1을 돌려줄까?", c2: "fact(3)이 어떻게 끝나는지 설명해 줄래?", c3: "fib를 memo로 어떻게 완성할지 설명해 줄래?" }[c.id] || `${c.name}을 설명해 줘`,
        points: pts.map((t, i) => ({ id: "p" + (i + 1), text: t, core: i === 0, lines: c.ranges[0], category: c.role === "task" ? ["requirement", "steps", "io"][i % 3] : null })),
        misconceptions: [],
      },
      hints: c.kind === "todo" ? ["memo를 먼저 확인하세요", "dict의 in 연산자를 써 보세요", "if n in memo: return memo[n] → 계산 → memo[n] = 값"] : [],
    };
  }

  const db = { jobs: {}, hints: {}, attempts: {}, checks: {} };

  /** sample: 알림 예시용 {title, ago(초 전), stage(여기서 멈춤), error} */
  function makeJob({ id, filename, lines, goal, scope, user_id, instant, sample }) {
    const t = now() - ((sample && sample.ago) || 0);
    const cs = [
      concept("c1", 1, "종료 조건", "n이 0이면 1을 돌려주고 멈춘다", "done", [[3, 4]]),
      concept("c2", 2, "재귀 호출", "함수가 자기 자신을 더 작은 입력으로 부른다", "done", [[1, 5]]),
      concept("c3", 3, "메모이제이션", "계산한 값을 저장해 다시 쓰기", "todo", [[8, 12]]),
    ];
    if (scope === "solve") {
      cs[1].role = "prereq"; cs[1].used_by = ["c3"];
      cs[2].role = "task"; cs[2].needs = ["c2"];
      cs[0].role = "prereq"; cs[0].used_by = ["c3"];
    }
    const job = {
      id, user_id, filename, title: filename, goal, scope, created_at: t, finished_at: null,
      lines, concepts: cs, bundles: {}, stageIdx: instant ? 6 : 0, stage_times: {}, notes: [], error: null,
    };
    if (sample && sample.stage) {
      job.title = sample.title;
      job.stageIdx = STAGES.indexOf(sample.stage);
      job.error = sample.error || null;
    } else if (instant) {
      job.title = (sample && sample.title) || "팩토리얼과 피보나치";
      cs.forEach((c) => (job.bundles[c.id] = bundleFor(c)));
      job.finished_at = t;
    } else run(job);
    db.jobs[id] = job;
    return job;
  }
  /** 단계가 1.2초마다 넘어가고, generating에서 개념이 하나씩 준비된다 */
  function run(job) {
    const cs = job.concepts;
    const tick = setInterval(() => {
      job.stage_times[STAGES[job.stageIdx]] = now();
      if (job.stageIdx < 5) job.stageIdx++;
      else {
        job.title = "팩토리얼과 피보나치";
        const next = cs.find((c) => !job.bundles[c.id] || job.bundles[c.id].status !== "ok");
        if (next) {
          const b = job.bundles[next.id];
          job.bundles[next.id] = b && b.status === "generating" ? bundleFor(next) : { status: "generating", attempts: 1 };
        } else {
          job.stageIdx = 6;
          job.finished_at = now();
          clearInterval(tick);
        }
      }
    }, 1200);
  }
  // 미리보기 계정 demo 의 과제. 첫 과제가 홈에 보이고, 나머지는 알림 예시 (새 레슨 · 만드는 중 · 실패)
  const DEMO = { lines: SAMPLE, goal: "explain", scope: "full", user_id: 1 };
  makeJob({ ...DEMO, id: "demo00000001", filename: "hw1_fact.py", instant: true });
  makeJob({ ...DEMO, id: "demo00000002", filename: "recursion_review.py", goal: "exam", instant: true, sample: { title: "재귀 함수 복습", ago: 2 * 3600 } });
  makeJob({ ...DEMO, id: "demo00000003", filename: "kmeans.ipynb", sample: { title: "K-평균 군집화 실습", ago: 5 * 60, stage: "extracting" } });   // 이 단계에 멈춰 있음
  makeJob({ ...DEMO, id: "demo00000004", filename: "linked_list.py", sample: { title: "연결 리스트 구현", ago: 26 * 3600, stage: "extracting",
    error: { code: "E_LLM_UNAVAILABLE", message: "AI 서버에 연결하지 못했어요. 다시 시도해 주세요." } } });   // 다시 시도하면 처음부터 만들어짐

  const err = (status, code, message, field) => Object.assign(new Error(message), { status, code, field });
  const key = (j, c) => j + "/" + c;
  const status = (j) => (j.error ? "failed" : STAGES[j.stageIdx]);

  function jobView(j) {
    const cur = status(j);
    return {
      job_id: j.id, title: j.title, status: cur, stage: STAGES[j.stageIdx], error: j.error,
      goal: j.goal, goal_label: GOAL_LABEL[j.goal], pass_threshold: THRESHOLD[j.goal],
      scope: j.scope, scope_effective: j.scope, scope_label: SCOPE_LABEL[j.scope], scope_note: null,
      n_todo_sites: 1, notes: j.notes, created_at: j.created_at, finished_at: j.finished_at,
      progress: { stages: STAGES.map((s, i) => ({ id: s, state: i < j.stageIdx || cur === "ready" ? "done" : i === j.stageIdx ? (j.error ? "failed" : "active") : "todo", started_at: j.stage_times[s] || null })) },
      queue_position: null, processing: cur !== "ready" && cur !== "failed",
      concepts: j.stageIdx >= 5 ? j.concepts.map((c) => ({ ...c, status: (j.bundles[c.id] || {}).status || "pending", attempts: (j.bundles[c.id] || {}).attempts || 0, ready_at: (j.bundles[c.id] || {}).ready_at || null })) : [],
    };
  }

  function pointsView(res, rubric) {
    return res.map((r) => {
      const p = rubric.points.find((x) => x.id === r.id);
      return { ...r, text: p.text, lines: p.lines, category: p.category };
    });
  }
  function attemptView(a, rubric, goal) {
    const fin = a.round2 || a.round1;
    return {
      attempt_id: a.id, try_no: a.try_no, round: a.round2 ? 2 : 1, round1_text: a.round1_text, round2_text: a.round2_text || null,
      points: pointsView(fin, rubric), round1_points: pointsView(a.round1, rubric), followup: a.followup,
      score: a.score, passed: a.passed, feedback: a.feedback, misconceptions: [], hints_used: a.hints_used, threshold: THRESHOLD[goal],
    };
  }
  // 가짜 채점: 설명에 포인트 문장의 단어가 얼마나 들어 있는지
  function fakeGrade(text, rubric) {
    return rubric.points.map((p) => {
      const words = p.text.split(/\s+/).filter((w) => w.length > 1);
      const hit = words.filter((w) => text.includes(w.replace(/[을를이가은는에의로]$/, ""))).length / words.length;
      const result = hit > 0.45 ? "met" : hit > 0.2 ? "partial" : "missing";
      return { id: p.id, core: p.core, result, reason: result === "met" ? "핵심을 정확히 말했어요." : result === "partial" ? "방향은 맞지만 조금 더 구체적이면 좋아요." : "이 부분은 설명에 없었어요." };
    });
  }
  function scoreOf(pts, hints) {
    const mean = (group) => group.reduce((sum, p) => sum + ({ met: 1, partial: 0.5, missing: 0 })[p.result], 0) / group.length;
    const core = pts.filter((p) => p.core);
    const details = pts.filter((p) => !p.core);
    const base = core.length && details.length ? 0.9 * mean(core) + 0.1 * mean(details) : mean(pts);
    return Math.max(0, Math.round((base * 100 - hints * 10) * 10) / 10);
  }
  function feedbackOf(pts, ok) {
    const met = pts.filter((p) => p.result === "met").length;
    return ok ? `${met}개를 잘 짚었어! 통과야.` : `${met}개는 잘 짚었어. 빠진 부분을 조금만 더 채워 볼까?`;
  }

  // ── 로그인 (backend/app/auth.py 흉내) ──
  // 계정 · 로그인 상태는 새로고침해도 남도록 localStorage에 둔다 (과제는 메모리라 새로 만든 계정의 과제는 사라짐).
  // 처음부터 있는 미리보기 계정: demo / demo1234 (학습메이트 pet1, 예시 과제 하나)
  const AUTH_KEY = "otp.mock.auth";
  const PET_CHOICES = ["pet1", "pet2", "pet3", "pet4", "none"];
  const auth = (() => {
    try { const v = JSON.parse(localStorage.getItem(AUTH_KEY)); if (v && v.users) return v; } catch { /* 처음 */ }
    return { users: [{ user_id: 1, username: "demo", password: "demo1234", pet_id: "pet1" }], me: null };
  })();
  const saveAuth = () => { try { localStorage.setItem(AUTH_KEY, JSON.stringify(auth)); } catch { /* 저장 불가 */ } };
  const userView = (u) => ({ user_id: u.user_id, username: u.username, pet_id: u.pet_id, pet_enabled: ["pet1", "pet2", "pet3", "pet4"].includes(u.pet_id) });
  const currentUser = () => auth.users.find((u) => u.user_id === auth.me) || null;

  function authRoute(method, what, body) {
    const me = currentUser();
    if (what === "me" && method === "GET") {
      if (!me) throw err(401, "E_AUTH_REQUIRED", "로그인이 필요해요.");
      return userView(me);
    }
    if (what === "me" && method === "PATCH") {
      if (!me) throw err(401, "E_AUTH_REQUIRED", "로그인이 필요해요.");
      if (!PET_CHOICES.includes(body.pet_id)) throw err(400, "E_BAD_PET", "학습 메이트는 pet1, pet2, pet3, pet4, none 중 하나예요.");
      me.pet_id = body.pet_id;
      saveAuth();
      return userView(me);
    }
    if (what === "logout") { auth.me = null; saveAuth(); return { ok: true }; }
    if (what === "password") {   // backend auth.change_password 흉내
      if (!me) throw err(401, "E_AUTH_REQUIRED", "로그인이 필요해요.");
      const cur = String(body.current_password || ""), nw = String(body.new_password || "");
      if (!cur) throw err(400, "E_BAD_PASSWORD", "지금 비밀번호를 입력해 주세요.", "current_password");
      if (cur !== me.password) throw err(400, "E_WRONG_PASSWORD", "지금 비밀번호가 맞지 않아요.", "current_password");
      const bad = !nw ? "비밀번호를 입력해 주세요." : nw.length < 8 ? "비밀번호는 8자 이상 입력해 주세요." : nw.length > 128 ? "비밀번호는 128자 이하로 입력해 주세요." : "";
      if (bad) throw err(400, "E_BAD_PASSWORD", bad, "new_password");
      if (nw === cur) throw err(400, "E_SAME_PASSWORD", "지금 비밀번호와 다른 비밀번호를 입력해 주세요.", "new_password");
      me.password = nw;
      saveAuth();
      return { ok: true };
    }
    const username = String(body.username || "").trim().toLowerCase();
    const password = String(body.password || "");
    if (what === "login") {
      const u = auth.users.find((x) => x.username === username && x.password === password);
      if (!u) throw err(401, "E_LOGIN_FAILED", "아이디 또는 비밀번호가 맞지 않아요.", "password");
      auth.me = u.user_id;
      saveAuth();
      return userView(u);
    }
    if (what === "signup") {
      // 문구는 backend auth.username_problem · password_problem 과 같다
      const badName = !username ? "아이디를 입력해 주세요."
        : !/^[a-z0-9_.-]*$/.test(username) ? "영문 소문자, 숫자, _ . - 만 쓸 수 있어요."
        : username.length < 3 || username.length > 32 ? "아이디는 3~32자로 입력해 주세요." : "";
      if (badName) throw err(400, "E_BAD_USERNAME", badName, "username");
      const badPw = !password ? "비밀번호를 입력해 주세요."
        : password.length < 8 ? "비밀번호는 8자 이상 입력해 주세요."
        : password.length > 128 ? "비밀번호는 128자 이하로 입력해 주세요." : "";
      if (badPw) throw err(400, "E_BAD_PASSWORD", badPw, "password");
      if (auth.users.some((x) => x.username === username)) throw err(409, "E_USERNAME_TAKEN", "이미 가입된 아이디라 쓸 수 없어요.", "username");
      const u = { user_id: Math.max(...auth.users.map((x) => x.user_id)) + 1, username, password, pet_id: null };
      auth.users.push(u);
      auth.me = u.user_id;
      saveAuth();
      return userView(u);
    }
    throw err(404, "E_NOT_FOUND", "not found");
  }

  // ── 학습 진행 · 보상 · 상점 (backend/app/progress.py · shop.py 흉내) ──
  const BADGES = [["newbie", 1], ["three", 3], ["month", 30], ["d100", 100], ["half", 183], ["year", 365]];   // progress.py BADGES
  const BUNDLE_BADGES = [["brain_wake", 10], ["brain_walk", 50], ["brain_run", 100], ["brain_spark", 250], ["brain_fresh", 500], ["brain_goat", 1000]];
  const SHOP_BADGES = ["shop_oti", "shop_oti_crossed", "shop_bokchi"];
  /** 마지막 출석(오늘 전) 뒤로 쉰 날 수, 정지권으로 메운 날 빼고 (progress.py rest_days) */
  function restDays(p) {
    const st = p._state();
    const t = p.today();
    const past = Object.keys(st.days).filter((k) => st.days[k].active && k < t).sort();
    if (!past.length) return 0;
    let n = 0;
    for (let d = window.ProgressEngine.addDays(past[past.length - 1], 1); d < t; d = window.ProgressEngine.addDays(d, 1)) {
      const x = st.days[d];
      if (!(x && (x.active || x.frozen))) n++;
    }
    return n;
  }
  const PET_IDS = ["pet1", "pet2", "pet3", "pet4"];
  let eng = null;
  let engUser = null;
  /** 이 사용자의 엔진 (UI.store는 app.js가 로그인한 사용자 범위로 맞춰 둔다) */
  function engine(me) {
    if (!eng || engUser !== me.user_id) {
      const E = window.ProgressEngine;
      eng = E.createProgress(UI.store, { key: "otp.mock.progress" });
      engUser = me.user_id;
      if (!UI.store.get("otp.mock.progress", null)) E.seedDemo(eng);
    }
    return eng;
  }
  const badgeLog = () => UI.store.get("otp.mock.badges", {});
  function awardBadges(p, extra = []) {
    const got = badgeLog();
    const reach = Math.max(p.best(), p.streak());
    const solved = Object.keys(p._state().rewarded).length;
    const fresh = [...BADGES.filter(([, n]) => reach >= n).map(([id]) => id),
      ...BUNDLE_BADGES.filter(([, n]) => solved >= n).map(([id]) => id), ...extra].filter((id) => !got[id]);
    fresh.forEach((id) => { got[id] = now(); });
    if (fresh.length) UI.store.set("otp.mock.badges", got);
    return fresh;
  }
  function progressView(me) {
    const p = engine(me);
    const frozen = p.settle();
    const st = p._state();
    const got = badgeLog();
    const t = p.today();
    return {
      balance: st.points, freezes: st.freezes, freeze_max: 2, boosts: st.boosts || 0, bond: UI.store.get("otp.mock.bond", 0),
      avatar: st.avatar, owned: Object.keys(st.inventory), equipped: Object.keys(st.equipped), today: t,
      streak: { current: p.streak(), best: p.best() },
      days: Object.keys(st.days).sort().filter((k) => st.days[k].active || st.days[k].frozen)
        .map((k) => ({ day: k, status: st.days[k].active ? "active" : "frozen", passed: st.days[k].passed || 0 })),
      frozen_now: frozen,
      badges: [...BADGES.map(([id, n]) => ({ id, group: "streak", days: n, earned_at: got[id] || null })),
        ...BUNDLE_BADGES.map(([id, n]) => ({ id, group: "bundle", need: n, earned_at: got[id] || null })),
        { id: "sunbath", group: "return", rest_days: 3, earned_at: got.sunbath || null },
        ...SHOP_BADGES.map((id) => ({ id, group: "shop", earned_at: st.inventory[id] ? 1 : null }))],
      bundles_solved: Object.keys(st.rewarded).length,
      today_counts: { bundles: (st.days[t] || {}).bundles || 0, bundle_cap: 30, reports: (st.days[t] || {}).reports || 0, report_cap: 5 },
    };
  }
  /** 설명 · 추가 답변 뒤 (backend progress.on_explain): 출석 → 뱃지 → 통과면 개념 보상 · 완주 · 친밀도 */
  function rewardFor(me, j, c, a) {
    const p = engine(me);
    p.settle();
    const returned = !p.dayInfo(p.today()).active && restDays(p) >= 3;   // 오늘 첫 제출 + 3일 이상 쉼
    p.markActive();
    const out = { streak_days: p.streak(), bundle: null, completion: null, job_summary: null, new_badges: awardBadges(p, returned ? ["sunbath"] : []), bond: null };
    if (a.passed) {
      const ids = j.concepts.filter((x) => (j.bundles[x.id] || {}).status !== "failed").map((x) => x.id);
      const g = p.grantBundle({ job: j.id, cid: c.id, goal: j.goal, concept: c, tryNo: a.try_no, conceptIds: ids });
      if (g) {
        out.bundle = { points: g.points, capped: g.capped, factors: g.factors };
        out.completion = g.completion;
        if (g.completion) out.job_summary = p.jobSummary(j.id);
        out.new_badges.push(...awardBadges(p));            // 번들 해결 뱃지
        if (PET_IDS.includes(me.pet_id)) {
          const boosted = p.useBoost();
          const from = UI.store.get("otp.mock.bond", 0);
          const to = from + (boosted ? 6 : 3);
          UI.store.set("otp.mock.bond", to);
          out.bond = { from, to, boosted, boosts_left: p.boosts };
        }
      }
    }
    out.balance = p.points;
    return out;
  }
  function shopView(me) {
    const p = engine(me);
    const st = p._state();
    const why = (it) => (it.id === "freeze" && st.freezes >= it.max ? `최대 ${it.max}개까지 가질 수 있어요.`
      : it.id === "booster" && st.boosts > 0 ? `아직 부스터가 ${st.boosts}회 남았어요.`
      : (it.kind === "accessory" || it.kind === "avatar" || it.kind === "badge") && st.inventory[it.id] ? "이미 가지고 있어요."
      : st.points < it.price ? `포인트가 ${(it.price - st.points).toLocaleString()}P 모자라요.` : null);
    return {
      balance: st.points, freezes: st.freezes, freeze_max: 2, boosts: st.boosts || 0, avatar: st.avatar,
      items: Object.values(p.ITEMS).map((it) => ({
        id: it.id, kind: it.kind, price: it.price, mate: it.mate || null, slot: it.slot || null, max: it.max, charges: it.charges,
        count: it.id === "freeze" ? st.freezes : it.id === "booster" ? st.boosts || 0 : st.inventory[it.id] ? 1 : 0,
        equipped: !!st.equipped[it.id], can_buy: !why(it), reason: why(it),
      })),
    };
  }
  function shopRoute(me, method, what, body) {
    const p = engine(me);
    if (!what && method === "GET") return shopView(me);
    const it = body && body.item_id != null ? p.ITEMS[body.item_id] : null;
    if (what === "buy") {
      if (!it) throw err(400, "E_BAD_ITEM", "없는 상품이에요.", "item_id");
      const r = p.buy(it.id);
      if (!r.ok) throw err(409, "E_SHOP", r.reason);
    } else if (what === "equip") {
      if (!it || it.kind !== "accessory") throw err(400, "E_BAD_ITEM", "이 상품은 그렇게 쓸 수 없어요.", "item_id");
      if (!p.inventory[it.id]) throw err(409, "E_NOT_OWNED", "아직 가지고 있지 않은 상품이에요.", "item_id");
      p.equip(it.id, body.on !== false);
    } else if (what === "avatar") {
      if (body.item_id != null && (!it || it.kind !== "avatar")) throw err(400, "E_BAD_ITEM", "이 상품은 그렇게 쓸 수 없어요.", "item_id");
      if (!p.setAvatar(body.item_id)) throw err(409, "E_NOT_OWNED", "아직 가지고 있지 않은 프로필 이미지예요.", "item_id");
    } else throw err(404, "E_NOT_FOUND", "not found");
    return shopView(me);
  }

  async function handle(method, path, body) {
    await wait(method === "GET" ? 120 : 500);
    const [p] = path.split("?");
    const seg = p.split("/").filter(Boolean).slice(1).map(decodeURIComponent); // api 뒤
    const m = (...pat) => pat.length === seg.length && pat.every((x, i) => x === "*" || x === seg[i]);

    if (m("health")) return { app: "ok", db: true, llm: { ok: true, provider: "mock" }, worker: "running", queue: 0, llm_waiters: 0 };
    if (seg[0] === "auth") return authRoute(method, seg[1], body);

    // 여기부터는 로그인 필수 (backend: Depends(current_user))
    const me = currentUser();
    if (!me) throw err(401, "E_AUTH_REQUIRED", "로그인이 필요해요.");
    if (m("events")) return { ok: true };
    if (m("progress")) return progressView(me);
    if (seg[0] === "shop") return shopRoute(me, method, seg[1], body);

    if (m("jobs") && method === "POST") {
      const code = body.get("code");
      const file = body.get("file");
      const binary = file && window.Formats && Formats.isBinary(file);   // PDF · 문서 · 사진 · 압축은 글자로 읽지 않고 예시 코드로
      const text = binary ? (file.size ? SAMPLE.join("\n") : "") : file ? await file.text() : code || "";
      if (!text.trim()) throw err(400, "E_EMPTY", "내용이 비어 있습니다.", file ? "file" : "code");
      const id = Math.random().toString(16).slice(2, 14);
      makeJob({ id, filename: file ? file.name : body.get("filename") || "pasted.py", lines: text.split("\n").length > 3 ? text.split("\n") : SAMPLE,
        goal: body.get("goal"), scope: body.get("scope"), user_id: me.user_id });
      return { job_id: id };
    }
    if (m("jobs")) {
      return Object.values(db.jobs).filter((j) => j.user_id === me.user_id).sort((a, b) => b.created_at - a.created_at).map((j) => ({
        job_id: j.id, title: j.title, status: status(j), goal: j.goal, created_at: j.created_at,
        n_concepts: j.stageIdx >= 5 ? j.concepts.length : 0, n_ok: Object.values(j.bundles).filter((b) => b.status === "ok").length,
      }));
    }
    const j = db.jobs[seg[1]];
    // 남의 과제도 404 (있는지조차 모르게, backend _job_or_404 와 같음)
    if (seg[0] === "jobs" && (!j || j.user_id !== me.user_id)) throw err(404, "E_NOT_FOUND", "과제를 찾을 수 없습니다.");
    if (m("jobs", "*") && method === "DELETE") { delete db.jobs[j.id]; return { ok: true }; }
    if (m("jobs", "*")) return jobView(j);
    if (m("jobs", "*", "source")) return { filename: j.filename, kind: "py", lines: j.lines, cells: null, syntax_error: false };
    if (m("jobs", "*", "retry")) {
      if (j.error) { j.error = null; j.stageIdx = 0; run(j); }
      return { ok: true };
    }
    if (m("jobs", "*", "results")) {
      const out = j.concepts.map((c) => {
        const b = j.bundles[c.id];
        const as = (db.attempts[key(j.id, c.id)] || []);
        const a = as[as.length - 1];
        const item = { id: c.id, order: c.order, name: c.name, kind: c.kind, ranges: c.ranges, role: c.role, status: b ? b.status : "pending",
          check: (db.checks[key(j.id, c.id)] || {}).verdict || null, hints_used: (db.hints[key(j.id, c.id)] || []).length,
          score: null, passed: null, try_no: null, feedback: null, missing: [], review: [] };
        if (a) {
          const v = attemptView(a, b.rubric, j.goal);
          const r1 = Object.fromEntries(v.round1_points.map((x) => [x.id, x.result]));
          Object.assign(item, { score: v.score, passed: v.passed, try_no: v.try_no, feedback: v.feedback });
          item.missing = v.points.filter((x) => x.result !== "met");
          item.review = v.points.map((x) => ({ point_id: x.id, core: x.core, text: x.text, lines: x.lines, result: x.result, mode: r1[x.id] === "met" ? "compressed" : "full" }));
        }
        return item;
      });
      const scored = out.filter((x) => x.score != null);
      const tasks = out.filter((x) => x.role === "task");
      return { job_id: j.id, title: j.title, goal: j.goal, threshold: THRESHOLD[j.goal], scope: j.scope,
        solve: tasks.length ? { n_tasks: tasks.length, planned: tasks.filter((x) => x.passed).length, checked_ok: tasks.filter((x) => x.check === "looks_correct").length } : null,
        concepts: out, overall: scored.length ? Math.round((scored.reduce((s, x) => s + x.score, 0) / scored.length) * 10) / 10 : null,
        n_attempted: scored.length, n_passed: out.filter((x) => x.passed).length, n_total: out.length,
        weak: scored.filter((x) => !x.passed || x.missing.some((mm) => mm.result === "missing")).map((x) => x.id) };
    }

    // 개념
    const c = j.concepts.find((x) => x.id === seg[3]);
    if (!c) throw err(404, "E_NOT_FOUND", "개념을 찾을 수 없습니다.");
    const b = j.bundles[c.id];
    const k = key(j.id, c.id);
    const names = Object.fromEntries(j.concepts.map((x) => [x.id, x.name]));
    if (m("jobs", "*", "concepts", "*")) {
      const out = { concept: c, status: b ? b.status : "pending", goal: j.goal };
      if (b && b.status === "ok") {
        const as = db.attempts[k] || [];
        Object.assign(out, {
          lesson: b.lesson, task: b.rubric.task, n_points: b.rubric.points.length, n_hints: c.kind === "todo" ? b.hints.length : 0,
          issued_hints: [...(db.hints[k] || [])], hint_levels: c.role === "task" ? ["방향", "도구", "의사코드"] : [], hints_used: (db.hints[k] || []).length, penalty_per_hint: 10,
          needs: c.needs.map((i) => ({ id: i, name: names[i] })), used_by: c.used_by.map((i) => ({ id: i, name: names[i] })),
          last_check: (db.checks[k] || null), last_attempt: as.length ? attemptView(as[as.length - 1], b.rubric, j.goal) : null,
        });
      }
      return out;
    }
    if (!b || b.status !== "ok") throw err(409, "E_NOT_READY", "이 개념의 레슨이 아직 준비되지 않았습니다.");
    const text = ((body && body.text) || "").trim();
    if (m("jobs", "*", "concepts", "*", "hint")) {
      const used = (db.hints[k] = db.hints[k] || []);
      const pool = c.kind === "todo" ? b.hints : b.rubric.points.map((x) => x.text);
      if (used.length >= pool.length) return { hint: null, hints_used: used.length, message: "더 줄 힌트가 없어요." };
      used.push(pool[used.length]);
      return { hint: used[used.length - 1], hints_used: used.length, penalty_per_hint: 10 };
    }
    if (!text) throw err(400, "E_EMPTY", "내용을 입력해 주세요.");
    await wait(900);
    if (m("jobs", "*", "concepts", "*", "ask")) return { answer: `좋은 질문이에요! **${c.name}**에서 핵심은 이거예요.\n- ${b.rubric.points[0].text}\n- 코드에서는 \`${c.ranges[0][0]}–${c.ranges[0][1]}줄\`을 보면 돼요.` };
    if (m("jobs", "*", "concepts", "*", "explain")) {
      const pts = fakeGrade(text, b.rubric);
      const hints = (db.hints[k] || []).length;
      const score = scoreOf(pts, hints);
      const ok = score >= THRESHOLD[j.goal];
      const miss = [true, false].flatMap((core) => ["missing", "partial"].map((result) => pts.find((p) => p.core === core && p.result === result))).find(Boolean);
      const as = (db.attempts[k] = db.attempts[k] || []);
      const a = { id: Date.now(), try_no: as.length + 1, round1_text: text, round1: pts, round2: null, hints_used: hints, score, passed: ok, feedback: feedbackOf(pts, ok),
        followup: miss ? { point_id: miss.id, question: `그럼 "${b.rubric.points.find((x) => x.id === miss.id).text.split(" ").slice(0, 3).join(" ")}…" 부분은 어떻게 돼?` } : null };
      as.push(a);
      return { ...attemptView(a, b.rubric, j.goal), reward: rewardFor(me, j, c, a) };
    }
    if (m("jobs", "*", "concepts", "*", "followup")) {
      const as = db.attempts[k] || [];
      const a = as[as.length - 1];
      if (!a || !a.followup || a.round2) throw err(409, "E_NO_FOLLOWUP", "답할 추가 질문이 없습니다.");
      const r2 = fakeGrade(a.round1_text + " " + text, b.rubric);
      const rank = { missing: 0, partial: 1, met: 2 };
      a.round2 = a.round1.map((p, i) => (rank[r2[i].result] > rank[p.result] ? r2[i] : p));
      a.round2_text = text;
      a.score = scoreOf(a.round2, a.hints_used);
      a.passed = a.score >= THRESHOLD[j.goal];
      a.feedback = feedbackOf(a.round2, a.passed);
      return { ...attemptView(a, b.rubric, j.goal), reward: rewardFor(me, j, c, a) };
    }
    if (m("jobs", "*", "concepts", "*", "check")) {
      const has = (s) => text.includes(s);
      const items = b.rubric.points.map((p, i) => ({ id: p.id, category: p.category, text: p.text, status: [has("memo"), has("in memo"), has("fib(")][i] ? "ok" : "issue", comment: "" }));
      const res = { syntax_ok: !has("def ") || has(":"), syntax: "문법 오류 없음", items, issues: [], llm_ok: true,
        verdict: items.every((x) => x.status === "ok") ? "looks_correct" : items.some((x) => x.status === "ok") ? "needs_work" : "incomplete",
        next_step: items.every((x) => x.status === "ok") ? "" : "memo에 이미 있는 값을 먼저 확인하는 부분을 넣어 보세요." };
      db.checks[k] = res;
      return res;
    }
    throw err(404, "E_NOT_FOUND", "not found");
  }

  window.MockServer = { handle: (method, path, body) => handle(method, path, body).catch((e) => {
    throw new window.API.ApiError(e.status || 500, e.code, e.message, e.field);
  }) };
})();
