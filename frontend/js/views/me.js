/*
 * 프로필 — 학습메이트(코드 이름 pet) 친밀도, 세션(A/B 그룹), 서버 상태(GET /api/health)
 * 사용자 계정은 아직 없다. 세션 = 이 브라우저.
 */
(function () {
  const { h, icon } = UI;

  window.Views.me = async function (root, _p, ctx) {
    const s = ctx.session;
    const bond = window.Bond ? Bond.get() : 0;
    UI.put(root, h("section.page-head", h("h1", "프로필"), h("p", "계정 없이 이 브라우저에 기록이 묶여요.")));

    if (ctx.pet) {
      const face = h("button.pet.pet--sm", { "aria-label": "학습메이트 쓰다듬기" });
      const lv = h("strong");
      const fill = h("div.bond__fill");
      const upd = (v) => { lv.textContent = "Lv." + (Math.floor(v / 10) + 1); fill.style.width = (v % 10) * 10 + "%"; };
      upd(bond);
      Pet.mount(face, { onPet: () => { upd(Bond.add(1)); API.event("pet_tap", { payload: { where: "me" } }); } });
      UI.put(root, h("section.card.me-pet",
        h("div.pet-stage.pet-stage--sm", face),
        h("div.me-pet__info",
          h("p.me-pet__name", Pet.NAME),
          h("p.me-pet__desc", "설명을 들을수록 새싹이 자라요."),
          h("div.bond", h("span.bond__label", "친밀도"), h("div.bond__bar", fill), h("span.bond__lv", lv)))));
    }

    const health = h("ul.kv", h("li", UI.spinner("서버 상태 확인 중…")));
    const reset = h("button.btn.btn--ghost", { type: "button" }, icon("refresh", 18), "새 세션 시작");
    reset.onclick = async () => {
      if (!confirm("새 세션을 시작하면 지금까지 올린 과제가 목록에서 보이지 않아요. 계속할까요?")) return;
      await UI.busy(reset, "만드는 중…", async () => {
        try {
          const ns = await API.resetSession();
          UI.store.del("otp.job");
          App.setSession(ns);
          UI.toast("새 세션을 시작했어요.");
          App.go("#/");
        } catch (e) { UI.showError(e); }
      });
    };

    UI.put(root, 
      h("section.card.form-card",
        h("h3.form-label", "세션"),
        h("ul.kv",
          h("li", h("span", "세션 ID"), h("code", s ? s.session_id.slice(0, 12) + "…" : "없음")),
          h("li", h("span", "학습메이트"), h("b", ctx.pet ? "켜짐" : "꺼짐")),
          API.MOCK ? h("li", h("span", "모드"), h("b", "미리보기 (가짜 서버)")) : null),
        h("p.form-hint", "학습메이트 기능은 실험(A/B) 때문에 세션마다 무작위로 정해져요."),
        reset),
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
