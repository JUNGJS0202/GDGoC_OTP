/*
 * 뱃지 — 연속 학습 6단계 (아래) + 번들 해결 6단계 · 복귀 · 상점 3종 (그림 js/badge-art-extra.js, 2026-11-27).
 *   받는 조건은 서버 (backend/app/progress.py · shop.py). 번들 해결 = 처음 통과한 개념 수, 복귀 = 3일 이상 쉬고 다시 설명,
 *   상점 = 포인트로 구매. 프로필 사진 위 작은 뱃지(mini) · "다음 뱃지까지"(nextRow)는 연속 학습 뱃지 기준.
 *
 * 연속 학습 뱃지 — 스트릭(js/streak.js, 출석 = 설명을 제출한 날)이 이어진 일수에 따라 열리는 6단계 뱃지.
 *   획득 기록은 서버에 있다 (backend progress.py BADGES · user_badges, GET /api/progress의 badges → Progress.badgeEarned).
 *   새로 받은 뱃지는 설명 · 추가 답변 응답의 reward.new_badges로 온다 (Badges.check).
 *
 *   단계   1일 시작이 반이다 · 3일 작심삼일! · 한 달 이대로만 계속! · 100일의 기적 · 반년 반환점 · 1년 1주년 전설
 *   획득   지금까지 가장 길었던 연속이 그 일수에 닿으면 서버가 영구 획득으로 기록 (스트릭이 끊겨도 뺏지 않음)
 *   다음   아직 못 받은 첫 단계. 진행 = 지금 연속 / 그 단계 일수 (다시 이어 가야 받음)
 *
 *   Badges.TIERS                    단계 목록
 *   Badges.status()                 {tiers[{…, earned}], current, next, now, left, pct, count}
 *   Badges.art(tier, {locked, size}) 뱃지 그림 (오리지널 SVG)
 *   Badges.nextRow()                스트릭 카드 아래 "다음 뱃지까지" 한 줄 (홈 · 오른쪽 패널)
 *   Badges.current() · mini(size)   받은 가장 높은 뱃지 · 그 뱃지를 프로필 사진 오른쪽 아래에 다는 작은 그림 (없으면 null)
 *   Badges.shelf()                  프로필의 뱃지 모음 (연속 학습 · 번들 해결 · 복귀 · 상점)
 *   Badges.ALL · Badges.get(id)     모든 뱃지 (group: streak | bundle | return | shop)
 *   Badges.check(ctx, ids)          설명 제출 뒤 reward.new_badges로 부른다. 있으면 축하 창 (완주 축하 카드가 떠 있으면 닫힌 뒤)
 *   Badges.show(tier, ctx, {also})  축하 창 바로 띄우기 (미리보기). also = 같이 새로 받은 다른 뱃지들 (작게 함께 보여 줌)
 */
(function () {
  const { h, icon } = UI;
  const reduce = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // c = [테두리, 안쪽, 글자·선]. rare = 리본 + 톱니 테두리 (긴 기록). glyph = 가운데 그림 (아래 GLYPH, 숫자 없이 그림만)
  // label = 화면에 보이는 기간 (없으면 "N일 연속"). 반환점 = 1년 마라톤의 절반을 돈 지점
  const TIERS = [
    { days: 1, id: "newbie", name: "시작이 반이다", desc: "첫 설명을 마쳤어요. 시작했으니 벌써 반은 온 거예요!", c: ["#6cc08e", "#eaf8f0", "#2a6e49"], glyph: "sprout" },
    { days: 3, id: "three", name: "작심삼일!", desc: "작심삼일을 넘겼어요. 나흘째부터가 진짜예요.", c: ["#ff9a1f", "#fff1dc", "#b85a06"], glyph: "flames" },
    { days: 30, id: "month", label: "한 달 연속", name: "이대로만 계속!", desc: "한 달 내내 설명했어요. 이제 습관이에요. 이대로만 계속!", c: ["#4363c8", "#e4e9f9", "#2c4396"], glyph: "continue" },
    { days: 100, id: "d100", name: "100일의 기적", desc: "머리띠 질끈 묶은 수험생처럼 백 일을 달렸어요.", c: ["#e0a42b", "#fff4d6", "#8a5d08"], glyph: "exam", rare: true },
    { days: 183, id: "half", label: "반년 연속", name: "반환점", desc: "1년 마라톤의 반환점을 돌았어요. 남은 반도 이 페이스로!", c: ["#8a63d2", "#f1eafc", "#55339a"], glyph: "turn", rare: true },
    { days: 365, id: "year", label: "1년 연속", name: "1주년 전설", desc: "1년 내내 설명하며 배웠어요. 전설 그 자체!", c: ["#e8544e", "#ffe9e6", "#a12d28"], glyph: "crown", rare: true },
  ];
  TIERS.forEach((t) => { t.group = "streak"; });

  // 그 밖의 뱃지: 이름 · 설명 · 색 · 그림은 js/badge-art-extra.js (EXTRA_TIERS), 조건은 서버 (progress.py BUNDLE_BADGES · RETURN_BADGE, shop.py)
  const X_GROUP = { "번들 해결": "bundle", "복귀": "return", "상점": "shop" };
  const EXTRA = ((window.BadgeArtExtra && BadgeArtExtra.EXTRA_TIERS) || [])
    .map((t) => ({ ...t, group: X_GROUP[t.group], extra: true }))
    .filter((t) => t.group);
  const ALL = [...TIERS, ...EXTRA];
  const GROUPS = [
    ["streak", "연속 학습", "설명을 제출한 날이 이어질수록 열려요. 한 번 받은 뱃지는 사라지지 않아요."],
    ["bundle", "번들 해결", "개념을 처음 통과할 때마다 하나씩 쌓여요."],
    ["return", "복귀", "3일 넘게 쉬었다가 다시 설명하면 받아요. 돌아온 걸 환영해요."],
    ["shop", "상점", "모은 포인트로 사는 뱃지예요."],
  ];
  const span = (t) => (t.group === "bundle" ? `번들 ${t.need}개 해결`
    : t.group === "return" ? "3일 넘게 쉬고 복귀"
    : t.group === "shop" ? "상점에서 구입"
    : t.label || `${t.days}일 연속`);
  const byId = Object.fromEntries(ALL.map((t) => [t.id, t]));

  function status() {
    const now = Streak.count();
    const tiers = TIERS.map((t) => ({ ...t, earned: Progress.badgeEarned(t.id) }));   // 서버 기록
    const next = tiers.find((t) => !t.earned) || null;
    const current = [...tiers].reverse().find((t) => t.earned) || null;
    return {
      tiers, current, next, now,
      left: next ? Math.max(1, next.days - now) : 0,
      pct: next ? Math.min(1, now / next.days) : 1,
      count: tiers.filter((t) => t.earned).length,
    };
  }

  // ── 그림 ──
  /** 톱니(꽃잎) 테두리: 반지름 r 원 위에 n개의 작은 볼록 */
  function scallop(cx, cy, r, n) {
    const pts = Array.from({ length: n + 1 }, (_, i) => {
      const a = (i / n) * Math.PI * 2 - Math.PI / 2;
      return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
    });
    const rr = (r * Math.sin(Math.PI / n)) * 1.08;   // 볼록 반지름 (현의 절반보다 살짝 크게)
    return `M${pts[0][0].toFixed(2)} ${pts[0][1].toFixed(2)}` +
      pts.slice(1).map(([x, y]) => ` A${rr.toFixed(2)} ${rr.toFixed(2)} 0 0 1 ${x.toFixed(2)} ${y.toFixed(2)}`).join("") + "Z";
  }
  const SCALLOP = scallop(50, 50, 42, 18);

  // 가운데 그림 (viewBox 0 0 100 112, 안쪽 원 = 중심 50,50 반지름 34). [테두리, 안쪽, 선] 색을 받아 그린다
  const T = (x, y, size, text, fill) => `<text x="${x}" y="${y}" text-anchor="middle" font-size="${size}" font-weight="900" style="font-family:var(--font);letter-spacing:-0.04em" fill="${fill}">${text}</text>`;
  const GLYPH = {
    // 시작이 반이다: 반쯤 솟은 흙더미에서 막 돋아난 새싹
    sprout: ([rim, , ink]) => `<g stroke="${ink}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
      <path d="M50 64V48" fill="none"/>
      <path d="M50 54c-9-11-19-9-21-4 7 7 15 7 21 4z" fill="${rim}"/>
      <path d="M50 49c6-13 18-13 20-8-5 8-13 10-20 8z" fill="${rim}"/>
      <path d="M29 72c4-9 12-12 21-12s17 3 21 12z" fill="#c99b6d"/></g>`,
    // 작심삼일!: 나란히 켜진 불꽃 셋 (사흘)
    flames: ([, , ink]) => `<g transform="translate(14.4 39.6) scale(1.3)"><path d="M12 3c.8 3.4 5 5.3 5 10a5 5 0 0 1-10 0c0-2.3 1-3.8 2.3-4.8.2 1.7 1 2.8 2.2 3.2C11 9.2 11.2 6 12 3z" fill="#ff9a1f" stroke="${ink}" stroke-width="1.69" stroke-linejoin="round"/><path d="M12 10.5c1.5 1.8 2.6 3 2.6 4.6a2.6 2.6 0 0 1-5.2 0c0-1.6 1.1-2.8 2.6-4.6z" fill="#ffd23f"/></g><g transform="translate(54.4 39.6) scale(1.3)"><path d="M12 3c.8 3.4 5 5.3 5 10a5 5 0 0 1-10 0c0-2.3 1-3.8 2.3-4.8.2 1.7 1 2.8 2.2 3.2C11 9.2 11.2 6 12 3z" fill="#ff9a1f" stroke="${ink}" stroke-width="1.69" stroke-linejoin="round"/><path d="M12 10.5c1.5 1.8 2.6 3 2.6 4.6a2.6 2.6 0 0 1-5.2 0c0-1.6 1.1-2.8 2.6-4.6z" fill="#ffd23f"/></g><g transform="translate(30.8 37.2) scale(1.6)"><path d="M12 3c.8 3.4 5 5.3 5 10a5 5 0 0 1-10 0c0-2.3 1-3.8 2.3-4.8.2 1.7 1 2.8 2.2 3.2C11 9.2 11.2 6 12 3z" fill="#ff9a1f" stroke="${ink}" stroke-width="1.38" stroke-linejoin="round"/><path d="M12 10.5c1.5 1.8 2.6 3 2.6 4.6a2.6 2.6 0 0 1-5.2 0c0-1.6 1.1-2.8 2.6-4.6z" fill="#ffd23f"/></g>`,
    // 이대로만 계속!: '계속' 버튼 (빨리 감기 ▶▶) + 지나온 길 점선
    continue: ([, , ink]) => `<g fill="${ink}" stroke="${ink}" stroke-width="3" stroke-linejoin="round">
      <path d="M40 38l14 12-14 12z"/><path d="M55 38l14 12-14 12z"/></g>
      <path d="M27 50h7" stroke="${ink}" stroke-width="3.2" stroke-linecap="round" stroke-dasharray="0.1 6" opacity=".55"/>`,
    // 100일의 기적: 이마에 질끈 묶은 '열공!' 머리띠 + 아래로 비스듬한 연필 (수험생)
    exam: ([, , ink]) => `<g stroke="${ink}" stroke-width="2.4" stroke-linejoin="round">
        <path d="M24 30q26-8 52 0v12q-26-8-52 0z" fill="#fff"/>
        <path d="M74 34l9-7v10z" fill="#fff"/><path d="M74 37l9 6-9 1z" fill="#fff"/>
        <circle cx="75" cy="35.5" r="2.8" fill="#e8544e"/></g>` + T(50, 37.6, 9.5, "열공!", "#e8544e") +
      `<g transform="rotate(-38 50 62)" stroke="${ink}" stroke-width="2.4" stroke-linejoin="round">
        <rect x="44.5" y="49" width="11" height="19" fill="#ffd36e"/>
        <path d="M44.5 68h11l-5.5 9z" fill="#f6dcb4"/><path d="M48.4 74.4h3.2L50 77z" fill="${ink}"/>
        <rect x="44.5" y="44" width="11" height="5" fill="#f2a0a8"/></g>`,
    // 반환점: 가운데 꼬깔콘(라바콘)을 유턴 화살표가 왼쪽 아래 → 위로 감싸 → 오른쪽 아래로 돌아 나간다
    turn: ([rim, , ink]) => `<g stroke="${ink}" stroke-linejoin="round" stroke-linecap="round">
      <path d="M45.5 38h9l5 23h-19z" fill="#ff8a3d" stroke-width="2.3"/>
      <path d="M43.6 47h12.8M41.9 54.5h16.2" stroke="#fff" stroke-width="2.8"/>
      <path d="M37 61h26v5H37z" fill="#ff8a3d" stroke-width="2.3"/>
      <path d="M28.5 69V44a21.5 21.5 0 0 1 43 0v15" fill="none" stroke="${rim}" stroke-width="5.5"/>
      <path d="M63.5 54l8 9 8-9" fill="none" stroke="${rim}" stroke-width="5.5"/></g>`,
    // 1주년 전설: 왕관
    crown: ([, , ink]) => `<g stroke="${ink}" stroke-width="3" stroke-linejoin="round">
      <path d="M31 63l-2-24 11 9 10-14 10 14 11-9-2 24z" fill="#ffd36e"/>
      <path d="M31 63h38v6H31z" fill="${ink}"/></g>
      <circle cx="50" cy="51" r="3" fill="${ink}"/>`,
  };
  const glyph = (t) => GLYPH[t.glyph](t.c);
  // 새 뱃지 그림은 안쪽 원 배경까지 그리고 clipPath · 그라데이션 id(bx-…)를 쓴다. 한 화면에 여러 번 그려도 id가 겹치지 않게 그릴 때마다 바꾼다
  let uid = 0;
  const extraGlyph = (t) => BadgeArtExtra.GLYPH[t.glyph](t.c).replace(/bx-/g, `bx${++uid}-`);

  /** 뱃지 그림. 코드에 고정된 값으로만 만든 SVG라 innerHTML로 넣는다 */
  function art(t, { locked = false, size = 64 } = {}) {
    const [rim, face] = t.c;
    const ribbons = t.rare
      ? `<path d="M36 74 27 106l11-7 6 10 7-33z" fill="${rim}" opacity=".85"/><path d="M64 74l9 32-11-7-6 10-7-33z" fill="${rim}" opacity=".85"/>`
      : "";
    const el = document.createElement("span");
    el.className = "bdg-art" + (locked ? " is-locked" : "") + (t.rare ? " is-rare" : "");
    el.style.setProperty("--bdg-size", size + "px");
    el.setAttribute("aria-hidden", "true");
    el.innerHTML = `<svg viewBox="0 0 100 112" xmlns="http://www.w3.org/2000/svg">
      ${ribbons}
      ${t.rare ? `<path d="${SCALLOP}" fill="${rim}"/>` : `<circle cx="50" cy="50" r="44" fill="${rim}"/>`}
      ${t.extra
        ? `<circle cx="50" cy="50" r="34" fill="${face}"/>${extraGlyph(t)}
      <circle cx="50" cy="50" r="34" fill="none" stroke="#fff" stroke-opacity=".75" stroke-width="3"/>
      <path class="bdg-art__shine" d="M24 40a28 28 0 0 1 22-22" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" opacity=".55"/>`
        : `<circle cx="50" cy="50" r="34" fill="${face}" stroke="#fff" stroke-opacity=".75" stroke-width="3"/>
      <path class="bdg-art__shine" d="M24 40a28 28 0 0 1 22-22" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" opacity=".7"/>
      ${glyph(t)}`}
    </svg>${locked ? `<span class="bdg-art__lock">${icon("lock", 13).outerHTML}</span>` : ""}`;
    return el;
  }

  const current = () => status().current;
  /** 프로필 사진(오른쪽 위 아바타 · 데스크탑 프로필 카드)에 다는 작은 뱃지 */
  function mini(size = 22) {
    const t = current();
    if (!t) return null;
    return h("span.avatar-badge", { title: `연속 학습 뱃지 · ${t.name}` }, art(t, { size }));
  }

  // ── 스트릭 카드 아래 한 줄: 다음 뱃지까지 (목표가 가까워 보이면 더 이어 가고 싶어진다 · goal gradient) ──
  function nextRow() {
    const s = status();
    if (!s.next) {
      return h("a.bdg-next.is-done", { href: "#/me", "aria-label": "연속 학습 뱃지를 모두 모았어요. 뱃지 모음 보기" },
        art(s.current, { size: 40 }), h("span.bdg-next__text", h("b", "모든 뱃지를 모았어요!"), h("small", "전설은 계속돼요")));
    }
    return h("a.bdg-next", { href: "#/me", "aria-label": `다음 뱃지 ${s.next.name}까지 ${s.left}일. 뱃지 모음 보기` },
      art(s.next, { size: 40, locked: true }),
      h("span.bdg-next__text",
        h("span.bdg-next__line", h("small", "다음 뱃지"), h("b", s.next.name)),
        h("span.bdg-next__bar", h("span.bdg-next__fill", { style: { width: Math.round(s.pct * 100) + "%" } }))),
      h("span.bdg-next__left", h("b", s.left), "일 남음"));
  }

  // ── 프로필: 뱃지 모음 (묶음별) ──
  function shelf() {
    const s = status();                                       // 연속 학습: 다음 단계 · 남은 날
    const solved = Progress.bundlesSolved;
    const nextBundle = EXTRA.find((t) => t.group === "bundle" && !Progress.badgeEarned(t.id));
    const tile = (t) => {
      const earned = Progress.badgeEarned(t.id);
      let sub = span(t);
      let bar = null;
      if (!earned && t.group === "streak" && s.next && t.id === s.next.id) { sub = `${s.left}일 남음`; bar = s.pct; }
      if (!earned && nextBundle && t.id === nextBundle.id) { sub = `${Math.max(1, t.need - solved)}개 남음`; bar = Math.min(1, solved / t.need); }
      if (!earned && t.group === "shop") sub = `${Progress.price(t.id).toLocaleString()}P · 상점`;
      return h("li.bdg-tile" + (earned ? ".is-earned" : ".is-locked") + (bar != null ? ".is-next" : ""), {
        "aria-label": `${t.name} · ${span(t)} · ${earned ? "획득 · " + t.desc : bar != null ? sub : "잠김"}`,
      },
        art(t, { locked: !earned, size: 60 }),
        h("strong.bdg-tile__name", t.name),
        h("small.bdg-tile__sub", sub),
        bar != null ? h("span.bdg-tile__bar", h("span", { style: { width: Math.round(bar * 100) + "%" } })) : null);
    };
    const n = (list) => list.filter((t) => Progress.badgeEarned(t.id)).length;
    return h("section.card.form-card.bdg-shelf", { id: "badges", "aria-label": "뱃지 모음" },
      h("h3.form-label", h("span.bdg-shelf__title", icon("medal", 20), "뱃지 모음"), h("small", `${n(ALL)} / ${ALL.length}`)),
      GROUPS.map(([g, title, sub]) => {
        const list = ALL.filter((t) => t.group === g);
        return list.length ? [
          h("h4.bdg-shelf__group", title, h("small", `${n(list)} / ${list.length}`)),
          h("p.bdg-shelf__sub", sub),
          h("ol.bdg-grid", list.map(tile))] : null;
      }));
  }

  // ── 받은 순간: 축하 창 (완주 축하 카드 .cele 와 같은 틀) ──
  function show(t, ctx, { also = [] } = {}) {
    const more = also.length;
    const s = status();
    const before = document.activeElement;
    const titleId = "bdg-title-" + Date.now();
    const close = h("button.cele__x", { type: "button", "aria-label": "닫기" }, icon("x", 22));
    const hero = art(t, { size: 132, locked: !reduce() });   // 잠긴 모습에서 색이 차오르며 열린다
    const heroWrap = h("div.bdg-hero", h("span.bdg-hero__rays", { "aria-hidden": "true" }), hero);
    let mate = null;
    if (ctx && ctx.pet && t.group === "streak") {   // 메이트 대사(badge.new)는 연속 학습 뱃지용
      const face = h("div.bdg-say__pet");
      Pet.mount(face);
      face.dataset.mood = "happy";
      mate = h("div.bdg-say", face, h("p.bdg-say__bubble", Pet.line("badge.new", { badge: `「${t.name}」` })));
    }
    // 다음 뱃지는 지금 보여 주는 뱃지 다음 단계부터 (미리보기로 아직 못 받은 뱃지를 띄워도 맞게)
    let nextLine = null;
    if (t.group === "streak") {
      const days = Math.max(s.now, t.days);
      const after = TIERS.find((x) => x.days > days);
      nextLine = after
        ? h("p.bdg-modal__next", "다음 뱃지 ", h("b", after.name), `까지 ${after.days - days}일`)
        : h("p.bdg-modal__next", h("b", "모든 연속 학습 뱃지를 모았어요!"));
    } else if (t.group === "bundle") {
      const solved = Math.max(Progress.bundlesSolved, t.need);
      const after = EXTRA.find((x) => x.group === "bundle" && x.need > solved);
      nextLine = after
        ? h("p.bdg-modal__next", "다음 뱃지 ", h("b", after.name), `까지 번들 ${after.need - solved}개`)
        : h("p.bdg-modal__next", h("b", "모든 번들 해결 뱃지를 모았어요!"));
    }
    const toShelf = h("a.btn.btn--ghost", { href: "#/me" }, icon("medal", 18), "뱃지 모음");
    const keep = h("button.btn.btn--primary", { type: "button" }, "계속 공부하기");
    const card = h("section.cele__card.bdg-modal", { role: "dialog", "aria-modal": "true", "aria-labelledby": titleId, tabindex: "-1" },
      close, heroWrap,
      h("p.cele__kicker", more ? `새 뱃지 ${more + 1}개!` : "새 뱃지!"),
      h("h2", { id: titleId }, t.name),
      more ? h("p.bdg-modal__also", h("span", "함께 받은 뱃지"), also.map((x) => h("span.bdg-modal__mini", { title: x.name }, art(x, { size: 30 }), h("span.sr-only", x.name)))) : null,
      h("p.bdg-modal__desc", t.desc),
      t.group === "streak"
        ? h("p.bdg-modal__streak", icon("flame", 16), `${s.now > t.days ? s.now + "일 연속" : span(t)} 학습`)
        : h("p.bdg-modal__streak", icon("medal", 16), span(t)),
      mate,
      nextLine,
      h("div.cele__btns", toShelf, keep));
    const root = h("div.cele.cele--badge", h("div.cele__backdrop"), card);
    if (reduce()) root.classList.add("is-reduced");
    document.body.append(root);
    document.body.classList.add("cele-open");
    API.event("badge_unlock", { payload: { badge: t.id, days: t.days } });

    return new Promise((resolve) => {
      let closed = false;
      function done(href) {
        if (closed) return;
        closed = true;
        document.removeEventListener("keydown", onKey, true);
        root.classList.add("is-closing");
        setTimeout(() => { root.remove(); document.body.classList.remove("cele-open"); }, reduce() ? 0 : 180);
        if (href && href !== location.hash) location.hash = href;
        else if (before && before.focus && before.isConnected) before.focus();
        resolve();
      }
      function onKey(e) {
        if (e.key === "Escape") { e.preventDefault(); done(); }
        if (e.key === "Tab") {   // 포커스는 창 안에서만
          const f = [...card.querySelectorAll("button, a[href]")];
          const i = f.indexOf(document.activeElement);
          if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
          else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
        }
      }
      document.addEventListener("keydown", onKey, true);
      close.onclick = () => done();
      keep.onclick = () => done();
      root.querySelector(".cele__backdrop").onclick = () => done();
      toShelf.onclick = (e) => { e.preventDefault(); done("#/me"); };
      setTimeout(() => card.focus(), 30);
      if (!reduce()) {
        setTimeout(() => { hero.classList.remove("is-locked"); hero.classList.add("is-unlocking"); const l = hero.querySelector(".bdg-art__lock"); if (l) l.remove(); }, 450);
        setTimeout(() => Celebrate.confetti(root), 650);
      }
    });
  }

  let pending = false;
  /** 설명 제출(출석) 뒤 서버가 알려 준 새 뱃지(reward.new_badges)로 부른다. 가장 높은 것 하나를 크게 축하 (여러 개면 "N개!") */
  function check(ctx, ids) {
    const fresh = ALL.map((t) => t.id).filter((id) => (ids || []).includes(id));
    if (!fresh.length || pending) return;
    pending = true;
    if (window.App && App.refreshAvatar) App.refreshAvatar();   // 프로필 사진의 뱃지도 바로 바꿈
    // 보상 토스트 · 완주 축하 카드가 먼저. 완주 카드가 떠 있으면 닫힌 뒤에
    const wait = () => (document.querySelector(".cele") ? setTimeout(wait, 400) : (pending = false, show(byId[fresh[fresh.length - 1]], ctx, { also: fresh.slice(0, -1).map((id) => byId[id]) })));
    setTimeout(wait, ctx && ctx.pet ? 2200 : 900);
  }

  window.Badges = { TIERS, ALL, get: (id) => byId[id] || null, status, current, mini, art, nextRow, shelf, show, check };
})();
