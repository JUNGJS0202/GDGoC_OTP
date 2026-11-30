/*
 * 프로필 — 계정(아이디 · 포인트 · 로그아웃), 학습메이트(친밀도 · 바꾸기 → #/mate · 액세서리), 프로필 이미지, 서버 상태(GET /api/health)
 *   학습메이트 카드 오른쪽 위 = 학습메이트 바꾸기. 계정 카드 아래 = [비밀번호 재설정 | 로그아웃] 가로로
 *   비밀번호 재설정 → 창 (POST /api/auth/password). 바꾸면 다른 기기 로그인은 끊긴다
 *   액세서리 · 프로필 이미지는 학습메이트를 골랐을 때만 쓸 수 있다 (없으면 잠긴 카드 + 고르기 버튼)
 *   계정 · 서버 상태는 데스크탑에서 좁은 두 카드로 나란히 (같은 높이)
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
      btn.onclick = () => UI.busy(btn, on ? "벗는 중…" : "입는 중…", async () => {
        const r = await Progress.equip(id, !on);   // POST /api/shop/equip
        if (!r.ok) UI.toast(r.reason, "error");
        Pet.redress();
        rerender();
      });
      return h("li", h("span", it.name, m ? h("small", ` · ${m.name} 전용`) : null), btn);
    });
    return h("section.card.form-card",
      h("h3.form-label", "액세서리"),
      rows.length ? h("ul.kv", rows) : h("p.form-hint", "아직 없어요. ", h("a", { href: "#/shop" }, "상점"), "에서 골라 보세요."));
  }

  /** 학습메이트 없이 쓸 때: 액세서리 · 프로필 이미지는 잠김 (고르면 열림) */
  const locked = (title) => h("section.card.form-card.me-locked",
    h("h3.form-label", h("span.me-locked__title", icon("lock", 18), title)),
    h("p.form-hint.me-left", "학습메이트를 고르면 쓸 수 있어요."),
    h("a.btn.btn--ghost", { href: "#/mate" }, icon("sparkle", 18), "학습메이트 고르기"));

  /** 가진 프로필 이미지 중 고르기 (오른쪽 위 아바타) */
  function avatars(rerender) {
    const own = Object.values(Progress.ITEMS).filter((it) => it.kind === "avatar" && Progress.inventory[it.id]);
    const pick = async (id) => {
      const r = await Progress.setAvatar(id);    // POST /api/shop/avatar
      if (!r.ok) UI.toast(r.reason, "error");
      App.refreshAvatar();
      rerender();
    };
    const tile = (id, art, label) => h("button.av-tile" + ((Progress.avatar || null) === id ? ".is-on" : ""), { type: "button", onclick: () => pick(id) }, art, h("small", label));
    return h("section.card.form-card",
      h("h3.form-label", "프로필 이미지"),
      own.length
        ? h("div.av-grid", tile(null, h("span.av-tile__me", "나"), "기본"), own.map((it) => tile(it.id, h("img", { src: it.img, alt: "" }), it.name.replace(" 프로필", ""))))
        : h("p.form-hint", "아직 없어요. ", h("a", { href: "#/shop" }, "상점"), "에서 학습메이트 프로필 이미지를 골라 보세요."));
  }

  /**
   * 비밀번호 재설정 창 — 지금 비밀번호 · 새 비밀번호 · 한 번 더. 칸마다 아래 한 줄 (규칙 안내 → 오류면 빨간 테두리 + 문구).
   * 서버 오류의 field(current_password | new_password)를 그 칸에 단다. Esc · 바깥 · X로 닫고, 닫으면 원래 버튼으로 포커스
   */
  function passwordDialog(opener) {
    const titleId = "pw-title-" + Date.now();
    const mk = (id, label, ac, hint) => {
      const input = h("input.field.field--line", { id, type: "password", autocomplete: ac, maxLength: 128, placeholder: label });
      const msg = h("p.field-msg", { id: id + "Msg", "aria-live": "polite" }, hint);
      input.setAttribute("aria-describedby", msg.id);
      const f = { input, msg, hint, el: h("div.pw-row", h("label.sr-only", { for: id }, label), input, msg) };
      input.addEventListener("input", () => { if (msg.classList.contains("is-error")) reset(f); });
      return f;
    };
    const reset = (f) => { f.msg.classList.remove("is-error"); f.msg.textContent = f.hint; UI.invalid(f.input, false); };
    const fail = (f, text) => { f.msg.textContent = text; f.msg.classList.add("is-error"); UI.invalid(f.input); };
    const F = {
      current_password: mk("pwCur", "지금 비밀번호", "current-password", ""),
      new_password: mk("pwNew", "새 비밀번호", "new-password", "8자 이상"),   // 회원가입 비밀번호 칸과 같은 안내
      confirm: mk("pwNew2", "새 비밀번호 한 번 더", "new-password", ""),
    };
    // 회원가입처럼: 칸을 벗어날 때 규칙에 어긋나면 그 칸에 바로 빨간 안내 (빈 칸은 아직 쓰는 중일 수 있어 넘어감)
    F.new_password.input.addEventListener("blur", () => {
      const v = F.new_password.input.value;
      if (v && v.length < 8) fail(F.new_password, "비밀번호는 8자 이상 입력해 주세요.");
    });
    F.confirm.input.addEventListener("blur", () => {
      const v = F.confirm.input.value;
      if (v && F.new_password.input.value && v !== F.new_password.input.value) fail(F.confirm, "새 비밀번호가 일치하지 않아요.");
    });
    const note = h("p.auth__msg", { role: "alert" });
    const submit = h("button.btn.btn--primary.btn--block", { type: "submit" }, "비밀번호 바꾸기");
    const close = h("button.x-btn.modal__x", { type: "button", "aria-label": "닫기" }, icon("x", 20));
    const form = h("form.modal__form", { novalidate: true }, F.current_password.el, F.new_password.el, F.confirm.el, note, submit);
    const card = h("section.modal__card", { role: "dialog", "aria-modal": "true", "aria-labelledby": titleId },
      close,
      h("h2.modal__title", { id: titleId }, icon("lock", 20), "비밀번호 재설정"),
      h("p.modal__sub", "바꾸면 이 기기 말고 다른 곳의 로그인은 모두 풀려요."),
      form);
    const root = h("div.modal", h("div.modal__backdrop"), card);
    document.body.append(root);
    const done = () => { document.removeEventListener("keydown", onKey, true); root.remove(); opener && opener.focus(); };
    function onKey(e) {
      if (e.key === "Escape") { e.preventDefault(); done(); }
      if (e.key === "Tab") {   // 포커스는 창 안에서만
        const f = [...card.querySelectorAll("button, input")];
        const i = f.indexOf(document.activeElement);
        if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
      }
    }
    document.addEventListener("keydown", onKey, true);
    close.onclick = done;
    root.querySelector(".modal__backdrop").onclick = done;
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      Object.values(F).forEach(reset);
      note.textContent = "";
      const cur = F.current_password.input.value, nw = F.new_password.input.value, nw2 = F.confirm.input.value;
      const bad = [];
      if (!cur) bad.push([F.current_password, "지금 비밀번호를 입력해 주세요."]);
      if (nw.length < 8) bad.push([F.new_password, nw ? "비밀번호는 8자 이상 입력해 주세요." : "새 비밀번호를 입력해 주세요."]);
      else if (!nw2) bad.push([F.confirm, "새 비밀번호를 한 번 더 입력해 주세요."]);
      else if (nw !== nw2) bad.push([F.confirm, "새 비밀번호가 일치하지 않아요."]);
      if (bad.length) { bad.forEach(([f, t]) => fail(f, t)); bad[0][0].input.focus(); return; }
      await UI.busy(submit, "바꾸는 중…", async () => {
        try {
          await API.auth.changePassword(cur, nw);
          done();
          UI.toast("비밀번호를 바꿨어요. 다른 기기에서는 다시 로그인해 주세요.");
        } catch (err) {
          const f = F[err.field];
          if (!f) { note.textContent = err.message; return; }
          fail(f, err.message);
          if (err.field === "current_password") f.input.value = "";
          f.input.focus();
        }
      });
    });
    setTimeout(() => F.current_password.input.focus(), 30);
  }
  const pwButton = () => {
    const b = h("button.btn.btn--ghost", { type: "button" }, icon("lock", 18), "비밀번호 재설정");
    b.onclick = () => passwordDialog(b);
    return b;
  };

  /** 미리보기 전용: 완주 축하 카드를 예시 값으로 바로 띄움 (보상 · 기록은 바꾸지 않음) */
  function previewCelebrate(ctx) {
    const b = h("button.btn.btn--ghost", { type: "button" }, icon("sparkle", 18), "완주 카드 미리보기");
    b.onclick = () => {
      const bond = window.Bond ? Bond.get() : 0;
      const to = Math.floor(bond / 10) * 10 + 11;   // 레벨 업이 보이도록
      Celebrate.show({ jobId: "demo00000001", title: "팩토리얼과 피보나치", earned: 1544, bonus: 618,
                       wallet: { from: Progress.points, to: Progress.points + 1320 },
                       bond: ctx.pet ? { from: to - 3, to } : null, mate: ctx.pet ? Pet.ID : null });
    };
    return b;
  }

  /** 미리보기 전용: 뱃지 축하 창 (받은 것 중 가장 높은 단계, 없으면 첫 단계. 기록은 바꾸지 않음) */
  function previewBadge(ctx) {
    const b = h("button.btn.btn--ghost", { type: "button" }, icon("medal", 18), "뱃지 획득 미리보기");
    b.onclick = () => { const s = Badges.status(); Badges.show(s.current || Badges.TIERS[0], ctx); };
    return b;
  }

  /** 미리보기 전용: 진행도 초기화 (가짜 서버의 과제 · 채점 기록은 새로고침하면 처음으로 돌아감) */
  function resetMock() {
    const b = h("button.btn.btn--ghost", { type: "button" }, icon("refresh", 18), "미리보기 기록 초기화");
    b.onclick = () => {
      if (!confirm("포인트 · 출석 · 상점 구매 · 친밀도 · 통과 기록 · 지운 알림을 처음 상태로 돌릴까요? (미리보기에서만)")) return;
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
      Pet.mount(face, { onPet: () => API.event("pet_tap", { payload: { where: "me" } }) });   // 쓰다듬기는 반응만 (친밀도는 통과로)
      const kind = Pet.kind(u.pet_id);
      UI.put(root, h("section.card.me-pet",
        h("a.btn.btn--ghost.btn--sm.me-corner", { href: "#/mate" }, icon("refresh", 16), "학습메이트 바꾸기"),
        h("div.pet-stage.pet-stage--sm", face),
        h("div.me-pet__info",
          h("p.me-pet__name", Pet.NAME),
          h("p.me-pet__desc", kind ? kind.desc : ""),
          h("p.me-pet__desc", Pet.line("me.grow")),
          h("div.bond", h("span.bond__label", "친밀도"), h("div.bond__bar", fill), h("span.bond__lv", lv)))));
    } else {
      UI.put(root, h("section.card.form-card.me-pet--none",
        h("h3.form-label", "학습메이트"),
        h("p.form-hint.me-left", "지금은 학습메이트 없이 공부하고 있어요."),
        h("a.btn.btn--ghost", { href: "#/mate" }, icon("sparkle", 18), "학습메이트 고르기")));
    }

    UI.put(root, Badges.shelf());   // 연속 학습 뱃지 (js/badges.js)

    const rerender = () => App.rerender(true);
    UI.put(root, Streak.grassCard({ title: "내 출석 잔디" }));
    if (ctx.pet) UI.put(root, wardrobe(rerender), avatars(rerender));
    else UI.put(root, locked("액세서리"), locked("프로필 이미지"));

    const health = h("ul.kv", h("li", UI.spinner("서버 상태 확인 중…")));
    const out = h("button.btn.btn--ghost", { type: "button" }, icon("open", 18), "로그아웃");
    out.onclick = () => UI.busy(out, "로그아웃 중…", () => App.signOut());

    UI.put(root, h("div.me-pair",
      h("section.card.form-card.me-account",
        h("h3.form-label", "계정"),
        h("ul.kv",
          h("li", h("span", "아이디"), h("b", u.username)),
          h("li", h("span", "학습메이트"), h("b", ctx.pet ? Pet.NAME : "없음")),
          h("li", h("span", "포인트"), h("a", { href: "#/shop" }, h("b", Progress.points.toLocaleString() + "P"))),
          API.MOCK ? h("li", h("span", "모드"), h("b", "미리보기 (가짜 서버)")) : null),
        API.MOCK ? h("div.row-btns", previewCelebrate(ctx), previewBadge(ctx), resetMock()) : null,
        h("div.me-actions", pwButton(), out)),
      h("section.card.form-card.me-server", h("h3.form-label", "서버 상태"), health)));

    try {
      const hs = await API.health();
      const dot = (ok) => h("span.dot-st" + (ok ? ".is-ok" : ".is-bad"), ok ? "정상" : "문제");
      health.replaceChildren(
        h("li", h("span", "앱"), dot(hs.app === "ok")),
        h("li", h("span", "데이터베이스"), dot(hs.db)),
        h("li", h("span", "AI 서버"), dot(hs.llm && hs.llm.ok)),
        h("li", h("span", "대기 과제"), h("b", hs.queue + "개")));
    } catch (e) {
      health.replaceChildren(h("li", h("span", "상태를 불러오지 못했어요"), h("span.dot-st.is-bad", e.message)));
    }
  };
})();
