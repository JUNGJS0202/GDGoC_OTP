/*
 * 상점 — #/shop. 개념을 통과해 모은 포인트로 산다 (js/progress.js, 지금은 브라우저에 사용자별로 · 서버 API가 생기면 그쪽으로).
 *   학습 도구    스트릭 정지권 (최대 2개)
 *   액세서리     학습메이트 전용 4종 (학사모 · 8비트 선글라스 · 프로펠러 모자 · 하트 리본 핀), 사면 바로 입힘
 *   프로필 이미지 4종 → 오른쪽 위 아바타 · 데스크탑 프로필 카드
 *   배경 꾸미기   자리만
 */
(function () {
  const { h, icon } = UI;
  const EMPTY_ACCESSORY = 0;   // 기획이 정해지면 채울 액세서리 칸
  const EMPTY_BACKGROUND = 3;

  function preview(id) {
    const it = Progress.ITEMS[id];
    if (id === "freeze") return h("div.shop-item__art.shop-item__art--freeze", { "aria-hidden": "true" }, "❄");
    if (it.kind === "accessory" && Pet.ACCESSORIES[id]) {
      // 전용 메이트에게 그 액세서리를 씌운 미리보기 (착용은 하지 않음)
      const face = h("div.shop-item__art");
      Pet.mount(face, { mate: it.mate, accessories: { [it.slot]: id } });
      return face;
    }
    return h("div.shop-item__art", icon("help", 28));
  }

  /** 프로필 이미지 카드: 사기 → 사용하기 → 사용 중 */
  function avatarCard(id, rerender) {
    const it = Progress.ITEMS[id];
    const owned = Progress.inventory[id];
    const using = Progress.avatar === id;
    const btn = h("button.btn.btn--sm" + (owned && !using ? ".btn--ghost" : ".btn--primary"), { type: "button", disabled: using },
      using ? "사용 중" : owned ? "사용하기" : `${it.price.toLocaleString()}P`);
    if (!owned && Progress.points < it.price) btn.classList.add("is-poor");
    btn.onclick = () => {
      if (!owned) {
        const r = Progress.buy(id);
        if (!r.ok) return UI.toast(r.reason);
        API.event("shop_buy", { payload: { item: id, price: it.price } });
      }
      Progress.setAvatar(id);
      App.refreshAvatar();
      UI.toast(owned ? `프로필을 ${Pet.josa(it.name, "로")} 바꿨어요.` : `${Pet.josa(it.name, "을")} 샀어요. 프로필에 바로 썼어요!`);
      rerender();
    };
    return h("article.card.shop-item.shop-item--avatar",
      h("div.shop-item__art.shop-item__art--avatar", h("img", { src: it.img, alt: it.name, width: 88, height: 88 })),
      h("div.shop-item__body", h("b", it.name), h("p", it.desc)),
      btn);
  }

  function itemCard(id, rerender) {
    const it = Progress.ITEMS[id];
    const owned = it.kind === "accessory" && Progress.inventory[id];
    const forMate = it.mate && Pet.get(it.mate);
    const full = id === "freeze" && Progress.freezes >= it.max;
    const poor = Progress.points < it.price;
    const btn = h("button.btn.btn--primary.btn--sm", { type: "button", disabled: owned || full },
      owned ? "가지고 있어요" : full ? `최대 ${it.max}개` : `${it.price.toLocaleString()}P`);
    if (poor && !owned && !full) btn.classList.add("is-poor");
    btn.onclick = () => {
      const r = Progress.buy(id);
      if (!r.ok) return UI.toast(r.reason);
      API.event("shop_buy", { payload: { item: id, price: it.price } });
      if (it.kind === "accessory") {
        Progress.equip(id, true);
        UI.toast(`${Pet.josa(it.name, "을")} 샀어요. ${forMate ? Pet.josa(forMate.name, "에게") + " 입혔어요!" : ""}`);
      } else UI.toast(`${Pet.josa(it.name, "을")} 샀어요. (${Progress.freezes}개 보유)`);
      rerender();
    };
    return h("article.card.shop-item", preview(id),
      h("div.shop-item__body", forMate ? h("span.chip.chip--mate", `${forMate.name} 전용`) : null, h("b", it.name), h("p", it.desc)),
      id === "freeze" ? h("p.shop-item__own", `보유 ${Progress.freezes} / ${it.max}`) : null,
      btn);
  }

  const soon = (label) => h("article.card.shop-item.is-soon", { "aria-label": "준비 중" },
    h("div.shop-item__art", "?"), h("div.shop-item__body", h("b", "준비 중"), h("p", label)), h("button.btn.btn--ghost.btn--sm", { disabled: true }, "곧 열려요"));

  window.Views.shop = async function (root, _p, ctx) {
    const rerender = () => App.rerender(true);
    UI.put(root,
      h("section.page-head", h("h1", "상점"), h("p", "개념을 통과하면 포인트를 받아요. 모은 포인트로 꾸며 보세요.")),
      h("section.card.shop-wallet",
        h("div", h("span.form-hint", "보유 포인트"), h("p.shop-wallet__pts", h("strong", Progress.points.toLocaleString()), "P")),
        h("div", h("span.form-hint", "연속 출석"), h("p.shop-wallet__pts", h("strong", Progress.streak()), "일"))),
      h("h2.shop-sec", "학습 도구"),
      h("div.shop-grid", itemCard("freeze", rerender)),
      h("h2.shop-sec", ctx.pet ? `${Pet.ROLE} 액세서리` : "액세서리", h("small", ctx.pet ? "" : ` · ${Pet.josa(Pet.ROLE, "를")} 켜면 입힐 수 있어요`)),
      h("div.shop-grid", ["cap", "pixel_shades", "propeller", "ribbon"].map((id) => itemCard(id, rerender)),
        Array.from({ length: EMPTY_ACCESSORY }, () => soon("새 액세서리"))),
      h("h2.shop-sec", "프로필 이미지", h("small", " · 오른쪽 위 내 아바타")),
      h("div.shop-grid", ["avatar_oti", "avatar_silpi", "avatar_popo", "avatar_bokchi"].map((id) => avatarCard(id, rerender))),
      h("h2.shop-sec", "배경 꾸미기"),
      h("div.shop-grid", Array.from({ length: EMPTY_BACKGROUND }, () => soon("홈 배경"))),
      h("p.form-hint.shop-note", "포인트·구매 기록은 지금 이 브라우저에만 저장돼요. 로그인이 생기면 계정으로 옮겨요."));
  };
})();
