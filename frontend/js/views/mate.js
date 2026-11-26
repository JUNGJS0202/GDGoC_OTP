/*
 * 학습메이트 고르기 — PATCH /api/auth/me {pet_id}
 *   처음(pet_id = null): 가입 · 로그인 직후 app.js가 여기로 보낸다. 탭바 없이(온보딩) 고르면 홈으로.
 *   바꾸기: 프로필에서 들어온다. 고르면 프로필로 돌아간다.
 *   네 친구(js/pet.js KINDS: 오티 · 실피 · 포포 · 복치) 또는 "학습메이트 없이"(none). 한 번 고르면 서버는 '안 고름'으로 되돌리지 않는다.
 */
(function () {
  const { h, icon } = UI;

  window.Views.mate = function (root, _p, ctx) {
    const first = ctx.user.pet_id == null;
    let picked = ctx.user.pet_id || "pet1";

    const options = [...Pet.KINDS.map((k) => ({ id: k.id, name: k.name, desc: k.desc })),
      { id: "none", name: "혼자 할래요", desc: "학습메이트 없이 차분하게 공부해요" }];

    const save = h("button.btn.btn--primary.btn--block", { type: "button" });
    const syncSave = () => {
      const o = options.find((x) => x.id === picked);
      save.replaceChildren(picked === "none" ? "학습메이트 없이 시작하기" : `${o.name}와 함께하기`, icon("arrow", 20));
    };

    const grid = h("div.mate-grid", { role: "radiogroup", "aria-label": "학습메이트" });
    for (const o of options) {
      const input = h("input", { type: "radio", name: "mate", value: o.id, checked: o.id === picked, class: "sr-only" });
      input.addEventListener("change", () => { picked = o.id; syncSave(); });
      let art;
      if (o.id === "none") art = h("div.mate__none", icon("chat", 40));
      else { art = h("div.pet.mate__pet"); Pet.mount(art, { kind: o.id }); }
      grid.append(h("label.mate" + (o.id === "none" ? ".mate--none" : ""), input,
        h("span.mate__body", art,
          h("strong.mate__name", o.name),
          h("span.mate__desc", o.desc),
          h("span.mate__check", icon("check", 18)))));
    }
    syncSave();

    save.onclick = () => UI.busy(save, "저장하는 중…", async () => {
      try {
        const u = await API.auth.setPet(picked);
        API.event("pet_select", { payload: { pet_id: picked, first } });
        App.setUser(u);
        if (!first) UI.toast(picked === "none" ? "학습메이트 없이 공부할게요." : `이제 ${Pet.NAME}와 함께해요!`);
        App.go(first ? "#/" : "#/me");
      } catch (e) { UI.showError(e); }
    });

    UI.put(root,
      h("section.page-head.mate-head",
        h("h1", first ? `반가워요, ${ctx.user.username}님!` : "학습메이트 바꾸기"),
        h("p", first
          ? "내 설명을 들어 줄 학습메이트를 골라 주세요. 언제든 프로필에서 바꿀 수 있어요."
          : "친밀도와 기록은 그대로 남아요.")),
      grid,
      h("div.mate-foot", save, first ? null : h("a.btn.btn--ghost.btn--block", { href: "#/me" }, "그대로 둘게요")));
  };
})();
