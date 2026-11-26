/*
 * 프로필 — 계정(아이디 · 포인트 · 로그아웃), 학습메이트(친밀도 · 바꾸기 → #/mate · 액세서리), 프로필 이미지, 서버 상태(GET /api/health)
 */
(function () {
  const { h, icon } = UI;

  /** 가진 액세서리 입기·벗기 (메이트 전용이라 메이트마다 따로 기억) */
  function wardrobe(rerender) {
    const inv = Object.keys(Progress.inventory).filter((id) => Pet.ACCESSORIES[id]);
    const eq = Progress.equipped;
    const rows = inv.map((id) => {
      const it = Progress.ITEMS[id];
      const on = !!eq[id];
      const m = it.mate && Pet.get(it.mate);
      const btn = h("button.btn.btn--ghost.btn--sm", { type: "button" }, on ? "벗기" : "입기");
      btn.onclick = () => { Progress.equip(id, !on); Pet.redress(); rerender(); };
      return h("li", h("span", it.name, m ? h("small", ` · ${m.name} 전용`) : null), btn);
    });
    return h("section.card.form-card",
      h("h3.form-label", "액세서리"),
      rows.length ? h("ul.kv", rows) : h("p.form-hint", "아직 없어요. ", h("a", { href: "#/shop" }, "상점"), "에서 골라 보세요."));
  }

  /** 가진 프로필 이미지 중 고르기 (오른쪽 위 아바타) */
  function avatars(rerender) {
    const own = Object.values(Progress.ITEMS).filter((it) => it.kind === "avatar" && Progress.inventory[it.id]);
    const pick = (id) => { Progress.setAvatar(id); App.refreshAvatar(); rerender(); };
    const tile = (id, art, label) => h("button.av-tile" + ((Progress.avatar || null) === id ? ".is-on" : ""), { type: "button", onclick: () => pick(id) }, art, h("small", label));
    return h("section.card.form-card",
      h("h3.form-label", "프로필 이미지"),
      own.length
        ? h("div.av-grid", tile(null, h("span.av-tile__me", "나"), "기본"), own.map((it) => tile(it.id, h("img", { src: it.img, alt: "" }), it.name.replace(" 프로필", ""))))
        : h("p.form-hint", "아직 없어요. ", h("a", { href: "#/shop" }, "상점"), "에서 학습메이트 프로필 이미지를 골라 보세요."));
  }

  /** 미리보기 전용: 완주 축하 카드를 예시 값으로 바로 띄움 (보상 · 기록은 바꾸지 않음) */
  function previewCelebrate(ctx) {
    const b = h("button.btn.btn--ghost", { type: "button" }, icon("sparkle", 18), "완주 카드 미리보기");
    b.onclick = () => {
      const bond = window.Bond ? Bond.get() : 24;
      const to = Math.floor(bond / 10) * 10 + 11;   // 레벨 업이 보이도록
      Celebrate.show({ jobId: "demo00000001", title: "팩토리얼과 피보나치", earned: 1544, bonus: 618,
                       wallet: { from: Progress.points, to: Progress.points + 1320 },
                       bond: ctx.pet ? { from: to - 3, to } : null, mate: ctx.pet ? Pet.ID : null });
    };
    return b;
  }

  /** 미리보기 전용: 진행도 초기화 (가짜 서버의 과제 · 채점 기록은 새로고침하면 처음으로 돌아감) */
  function resetMock() {
    const b = h("button.btn.btn--ghost", { type: "button" }, icon("refresh", 18), "미리보기 기록 초기화");
    b.onclick = () => {
      if (!confirm("포인트 · 출석 · 상점 구매 · 친밀도 · 통과 기록을 처음 상태로 돌릴까요? (미리보기에서만)")) return;
      Progress.resetMock();
      UI.toast("처음 상태로 돌렸어요. 새로고침합니다.");
      setTimeout(() => location.reload(), 700);
    };
    return b;
  }

  window.Views.me = async function (root, _p, ctx) {
    const u = ctx.user;
    const bond = window.Bond ? Bond.get() : 0;
    UI.put(root, h("section.page-head", h("h1", "프로필"), h("p", h("b", u.username), " 계정으로 공부하고 있어요.")));

    if (ctx.pet) {
      const face = h("button.pet.pet--sm", { "aria-label": `${Pet.NAME} 쓰다듬기` });
      const lv = h("strong");
      const fill = h("div.bond__fill");
      const upd = (v) => { lv.textContent = "Lv." + (Math.floor(v / 10) + 1); fill.style.width = (v % 10) * 10 + "%"; };
      upd(bond);
      Pet.mount(face, { onPet: () => { upd(Bond.add(1)); API.event("pet_tap", { payload: { where: "me" } }); } });
      const kind = Pet.kind(u.pet_id);
      UI.put(root, h("section.card.me-pet",
        h("div.pet-stage.pet-stage--sm", face),
        h("div.me-pet__info",
          h("p.me-pet__name", Pet.NAME),
          h("p.me-pet__desc", kind ? kind.desc : ""),
          h("p.me-pet__desc", Pet.line("me.grow")),
          h("div.bond", h("span.bond__label", "친밀도"), h("div.bond__bar", fill), h("span.bond__lv", lv)),
          h("a.btn.btn--ghost.me-pet__change", { href: "#/mate" }, icon("refresh", 16), "학습메이트 바꾸기"))));
    } else {
      UI.put(root, h("section.card.form-card",
        h("h3.form-label", "학습메이트"),
        h("p.form-hint.me-left", "지금은 학습메이트 없이 공부하고 있어요."),
        h("a.btn.btn--ghost", { href: "#/mate" }, icon("sparkle", 18), "학습메이트 고르기")));
    }

    const rerender = () => App.rerender(true);
    if (ctx.pet) UI.put(root, wardrobe(rerender));
    UI.put(root, avatars(rerender));

    const health = h("ul.kv", h("li", UI.spinner("서버 상태 확인 중…")));
    const out = h("button.btn.btn--ghost", { type: "button" }, icon("open", 18), "로그아웃");
    out.onclick = () => UI.busy(out, "로그아웃 중…", () => App.signOut());

    UI.put(root,
      h("section.card.form-card",
        h("h3.form-label", "계정"),
        h("ul.kv",
          h("li", h("span", "아이디"), h("b", u.username)),
          h("li", h("span", "학습메이트"), h("b", ctx.pet ? Pet.NAME : "없음")),
          h("li", h("span", "포인트"), h("a", { href: "#/shop" }, h("b", Progress.points.toLocaleString() + "P"))),
          API.MOCK ? h("li", h("span", "모드"), h("b", "미리보기 (가짜 서버)")) : null),
        API.MOCK ? h("div.row-btns", previewCelebrate(ctx), resetMock()) : null,
        out),
      h("section.card.form-card", h("h3.form-label", "서버 상태"), health));

    try {
      const hs = await API.health();
      const dot = (ok) => h("span.dot-st" + (ok ? ".is-ok" : ".is-bad"), ok ? "정상" : "문제");
      health.replaceChildren(
        h("li", h("span", "앱"), dot(hs.app === "ok")),
        h("li", h("span", "데이터베이스"), dot(hs.db)),
        h("li", h("span", "AI 서버"), dot(hs.llm && hs.llm.ok)),
        h("li", h("span", "대기 중인 과제"), h("b", hs.queue + "개")));
    } catch (e) {
      health.replaceChildren(h("li", h("span", "상태를 불러오지 못했어요"), h("span.dot-st.is-bad", e.message)));
    }
  };
})();
