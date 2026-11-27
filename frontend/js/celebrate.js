/*
 * 완주 축하 카드 — 과제의 모든 개념을 처음 통과한 순간 한 번 (Progress.grantBundle 이 completion 을 돌려줄 때, views/learn.js).
 *
 *   ① 배경 어둡게 + 카드가 튕기듯 커지며 등장 (0.3초)
 *   ② 고른 학습메이트가 "기쁨" 표정으로 카드 위로 폴짝 (학습메이트 없이 쓰면 트로피)
 *   ③ 이번 과제에서 얻은 포인트가 0부터 올라가고, 완주 보너스는 한 줄 더
 *   ④ 동전이 카드에서 튀어나와 아래 요약 바의 지갑으로 들어감 → 지갑 숫자가 오르며 흔들림.
 *      이어서 친밀도 바가 차오르고, 칸을 넘으면 "레벨 업!" + 학습메이트 반응 한 번 더
 *   ⑤ 색종이 1.6초 (외부 라이브러리 없이 canvas)
 *   ⑥ 닫기: X · Esc · 바깥 클릭 → 결과 화면. "다음 과제" 버튼은 아직 안 끝난 다른 과제(없으면 과제 올리기)
 *
 * 접근성: role=dialog · aria-modal, 열리면 카드로 포커스(Tab은 카드 안에서만 돎), 닫으면 원래 자리로 포커스
 *         (결과 화면 · 다음 과제로 옮겨 가면 그 화면의 제목으로).
 * prefers-reduced-motion: 색종이 · 날아가는 동전 · 튕김을 빼고 숫자도 바로 최종값으로.
 *
 * 값은 Celebrate.data(job, grant)가 모은다. 지금은 브라우저 기록(Progress · Bond)에서 읽고, 백엔드에 포인트 · 친밀도 API가 생기면
 * 이 함수만 서버 응답으로 바꾸면 된다. 모양: { jobId, title, earned, bonus, wallet: {from, to}, bond: {from, to} | null, mate: pet ID | null }
 *
 * 이의 제기로 판정이 바뀌어 나중에 완주가 되는 경우도 같은 길(통과 → grantBundle → completion)로 들어오면 그때 뜬다.
 * 이미 축하한 뒤 판정이 바뀌어도 축하를 되돌리지는 않는다 (Progress 의 completed 기록은 과제당 한 번).
 */
(function () {
  const { h, icon } = UI;
  const reduce = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const lv = (b) => Math.floor(b / 10) + 1;
  const pct = (b) => (b % 10) * 10;

  /** 축하 카드에 쓸 값 (지금: 브라우저 기록). grant = Progress.grantBundle 의 결과 */
  function data(job, grant, ctx) {
    const sum = Progress.jobSummary(job.job_id);
    const bonus = (grant.completion && grant.completion.points) || sum.completion;
    const gained = (grant.points || 0) + bonus;   // 이 순간 지갑에 새로 들어온 것 (마지막 개념 보상 + 완주 보너스)
    const bondTo = window.Bond ? Bond.get() : null;
    return {
      jobId: job.job_id,
      title: job.title || "",
      earned: sum.bundles,                          // 이번 과제의 번들 보상 합
      bonus,
      wallet: { from: Progress.points - gained, to: Progress.points },
      bond: ctx && ctx.pet && bondTo != null ? { from: Math.max(0, bondTo - 3), to: bondTo } : null,   // 처음 통과 +3 (views/learn.js)
      mate: ctx && ctx.pet ? Pet.ID : null,
    };
  }

  // ── 숫자 올라가기 ──
  function countUp(el, from, to, ms) {
    if (reduce() || ms <= 0) { el.textContent = to.toLocaleString(); return Promise.resolve(); }
    return new Promise((done) => {
      const t0 = performance.now();
      const step = (t) => {
        const k = Math.min(1, (t - t0) / ms);
        el.textContent = Math.round(from + (to - from) * (1 - Math.pow(1 - k, 3))).toLocaleString();
        if (k < 1) requestAnimationFrame(step); else done();
      };
      requestAnimationFrame(step);
    });
  }

  // ── 색종이 (canvas, 1.6초) ──
  function confetti(host) {
    if (reduce()) return;
    const cv = h("canvas.cele__confetti", { "aria-hidden": "true" });
    host.append(cv);
    const W = (cv.width = host.clientWidth), H = (cv.height = host.clientHeight);
    const ctx = cv.getContext("2d");
    const colors = ["#4363c8", "#f2c94c", "#f29bb7", "#6cc19a", "#e8544e", "#9fdcb0"];
    const ps = Array.from({ length: 140 }, () => ({
      x: W / 2 + (Math.random() - 0.5) * 120, y: H * 0.42, vx: (Math.random() - 0.5) * 14, vy: -Math.random() * 14 - 4,
      r: Math.random() * Math.PI, vr: (Math.random() - 0.5) * 0.4, s: 5 + Math.random() * 6, c: colors[(Math.random() * colors.length) | 0],
    }));
    const t0 = performance.now();
    (function frame(t) {
      const el = t - t0;
      ctx.clearRect(0, 0, W, H);
      ctx.globalAlpha = Math.max(0, 1 - Math.max(0, el - 1100) / 500);
      for (const p of ps) {
        p.vy += 0.38; p.vx *= 0.99; p.x += p.vx; p.y += p.vy; p.r += p.vr;
        ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.r); ctx.fillStyle = p.c; ctx.fillRect(-p.s / 2, -p.s / 4, p.s, p.s / 2); ctx.restore();
      }
      if (el < 1600 && cv.isConnected) requestAnimationFrame(frame); else cv.remove();
    })(t0);
  }

  // ── 동전이 지갑으로 ──
  async function flyCoins(layer, fromEl, toEl, n, onArrive) {
    const a = fromEl.getBoundingClientRect(), b = toEl.getBoundingClientRect();
    const tasks = [];
    for (let i = 0; i < n; i++) {
      const c = h("span.cele__coin", { "aria-hidden": "true" }, "P");
      layer.append(c);
      const x0 = a.left + a.width / 2 + (Math.random() - 0.5) * 60, y0 = a.top + a.height / 2;
      const x1 = b.left + b.width / 2, y1 = b.top + b.height / 2;
      const mx = (x0 + x1) / 2 + (Math.random() - 0.5) * 120, my = Math.min(y0, y1) - 80 - Math.random() * 40;
      const anim = c.animate([
        { transform: `translate(${x0}px, ${y0}px) scale(.6)`, opacity: 0 },
        { transform: `translate(${mx}px, ${my}px) scale(1.15)`, opacity: 1, offset: 0.45 },
        { transform: `translate(${x1}px, ${y1}px) scale(.7)`, opacity: 1 },
      ], { duration: 650, delay: i * 70, easing: "cubic-bezier(.4,.1,.6,1)", fill: "forwards" });
      tasks.push(anim.finished.then(() => { c.remove(); onArrive(i); }).catch(() => c.remove()));
    }
    await Promise.all(tasks);
  }

  // ── 아직 안 끝난 다른 과제 (다음 과제 버튼) ──
  async function nextJob(jobId) {
    try {
      const jobs = await API.jobs.list();
      const other = jobs.find((j) => j.job_id !== jobId && j.status === "ready");
      return other ? `#/job/${encodeURIComponent(other.job_id)}` : "#/upload";
    } catch { return "#/upload"; }
  }

  /** 카드 띄우기. d = data(...) 결과. 닫히면 Promise가 끝남 */
  function show(d) {
    const before = document.activeElement;
    const titleId = "cele-title-" + Date.now();
    const close = h("button.cele__x", { type: "button", "aria-label": "닫기" }, icon("x", 22));
    const stage = h("div.cele__mate");
    if (d.mate) { Pet.mount(stage, { kind: d.mate }); stage.dataset.mood = "happy"; }
    else stage.append(h("span.cele__trophy", { "aria-hidden": "true" }, "🏆"));
    const earnedEl = h("strong", "0");
    const bonusEl = h("strong", "0");
    const bonusRow = h("p.cele__bonus", { hidden: !d.bonus }, "완주 보너스 ", h("b", "+", bonusEl, "P"));
    const walletNum = h("strong", d.wallet.from.toLocaleString());
    const wallet = h("div.cele__wallet", h("span.cele__coin.cele__coin--static", { "aria-hidden": "true" }, "P"), walletNum);
    const bondFill = h("div.cele__bond-fill");
    const bondLv = h("span.cele__lv");
    const lvUp = h("span.cele__lvup", { hidden: true }, "레벨 업!");
    const bond = d.bond ? h("div.cele__bond", h("span.cele__bond-label", "친밀도"), h("div.cele__bond-bar", bondFill), bondLv, lvUp) : null;
    if (d.bond) { bondLv.textContent = "Lv." + lv(d.bond.from); bondFill.style.width = pct(d.bond.from) + "%"; }
    const toResults = `#/job/${encodeURIComponent(d.jobId)}/results`;
    const nextBtn = h("a.btn.btn--ghost", { href: "#/upload" }, "다음 과제", icon("arrow", 18));
    nextJob(d.jobId).then((href) => { nextBtn.href = href; if (href === "#/upload") nextBtn.firstChild.textContent = "새 과제 올리기"; });
    const resultsBtn = h("a.btn.btn--primary", { href: toResults }, "결과 보기");
    const card = h("section.cele__card", { role: "dialog", "aria-modal": "true", "aria-labelledby": titleId, tabindex: "-1" },
      close, stage,
      h("p.cele__kicker", "과제 완주!"),
      h("h2", { id: titleId }, d.title ? `「${d.title}」 끝!` : "모든 개념을 통과했어요"),
      h("p.cele__earned", "이번 과제에서 ", h("b", "+", earnedEl, "P")),
      bonusRow,
      h("div.cele__summary", wallet, bond),
      h("div.cele__btns", nextBtn, resultsBtn));
    const root = h("div.cele", { "aria-hidden": "false" }, h("div.cele__backdrop"), card);
    if (reduce()) root.classList.add("is-reduced");
    document.body.append(root);
    document.body.classList.add("cele-open");

    return new Promise((resolve) => {
      let closed = false;
      function done(href) {
        if (closed) return;
        closed = true;
        document.removeEventListener("keydown", onKey, true);
        root.classList.add("is-closing");
        setTimeout(() => { root.remove(); document.body.classList.remove("cele-open"); }, reduce() ? 0 : 180);
        if (href && href !== location.hash) {
          // 다른 화면으로 가면 그 화면의 제목으로 (원래 자리는 화면과 함께 사라짐)
          location.hash = href;
          setTimeout(() => {
            const t = document.querySelector("#view h1, #view h2");
            if (t) { t.setAttribute("tabindex", "-1"); t.focus(); }
          }, 600);
        } else if (before && before.focus && before.isConnected) before.focus();   // 같은 화면이면 원래 자리로
        resolve();
      }
      function onKey(e) {
        if (e.key === "Escape") { e.preventDefault(); done(toResults); }
        if (e.key === "Tab") {   // 포커스는 카드 안에서만
          const f = [...card.querySelectorAll("button, a[href]")];
          const i = f.indexOf(document.activeElement);
          if (e.shiftKey && (i <= 0)) { e.preventDefault(); f[f.length - 1].focus(); }
          else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
        }
      }
      document.addEventListener("keydown", onKey, true);
      close.onclick = () => done(toResults);
      root.querySelector(".cele__backdrop").onclick = () => done(toResults);
      resultsBtn.onclick = (e) => { e.preventDefault(); done(toResults); };
      nextBtn.onclick = (e) => { e.preventDefault(); done(nextBtn.getAttribute("href")); };
      setTimeout(() => card.focus(), 30);

      // ── 순서대로 ──
      (async () => {
        confetti(root);
        await sleep(reduce() ? 0 : 350);
        await countUp(earnedEl, 0, d.earned, 900);
        if (d.bonus) { bonusRow.classList.add("is-in"); await countUp(bonusEl, 0, d.bonus, 500); }
        if (closed) return;
        const gained = d.wallet.to - d.wallet.from;
        if (gained > 0 && !reduce()) {
          const n = Math.min(10, Math.max(4, Math.round(gained / 150)));
          let shown = d.wallet.from;
          await flyCoins(root, earnedEl, wallet, n, (i) => {
            const next = i === n - 1 ? d.wallet.to : Math.round(d.wallet.from + (gained * (i + 1)) / n);
            countUp(walletNum, shown, next, 120); shown = next;
            wallet.classList.remove("is-bump"); void wallet.offsetWidth; wallet.classList.add("is-bump");
          });
        } else walletNum.textContent = d.wallet.to.toLocaleString();
        if (closed || !d.bond) return;
        // 친밀도: 같은 레벨이면 그대로 차오름, 칸을 넘으면 끝까지 → 레벨 업! → 새 칸
        const up = lv(d.bond.to) > lv(d.bond.from);
        if (reduce()) { bondFill.style.width = pct(d.bond.to) + "%"; bondLv.textContent = "Lv." + lv(d.bond.to); if (up) lvUp.hidden = false; return; }
        bondFill.classList.add("is-anim");
        await sleep(60);
        bondFill.style.width = (up ? 100 : pct(d.bond.to)) + "%";
        await sleep(650);
        if (up && !closed) {
          lvUp.hidden = false;
          bondLv.textContent = "Lv." + lv(d.bond.to);
          if (d.mate) Pet.mood(stage, "happy");   // 한 번 더 폴짝
          bondFill.classList.remove("is-anim"); bondFill.style.width = "0%";
          await sleep(60);
          bondFill.classList.add("is-anim"); bondFill.style.width = pct(d.bond.to) + "%";
        }
      })();
    });
  }

  window.Celebrate = { data, show, confetti };
})();
