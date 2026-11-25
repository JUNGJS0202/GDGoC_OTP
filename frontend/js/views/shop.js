/*
 * 상점 — 자리만 먼저 만든다 (보상 포인트·구매 API는 아직 없음).
 * 제안된 MVP 품목: 스트릭 동결권, 학습메이트 액세서리, 배경 꾸미기. 버튼은 "준비 중"으로 잠가 둔다.
 */
(function () {
  const { h, icon } = UI;

  const ITEMS = [
    { icon: "snow", name: "스트릭 동결권", desc: "하루 쉬어도 연속 학습 기록을 지켜 줘요." },
    { icon: "sparkle", name: "학습메이트 액세서리", desc: "모자·리본으로 학습메이트를 꾸며요." },
    { icon: "image", name: "배경 꾸미기", desc: "학습메이트가 있는 무대 배경을 바꿔요." },
  ];

  window.Views.shop = function (root) {
    UI.put(root,
      h("section.page-head",
        h("h1", "상점"),
        h("p", "개념을 통과하고 모은 보상으로 학습메이트를 꾸밀 수 있어요.")),
      h("div.notice",
        h("span.notice__icon", icon("bag", 22)),
        h("div", h("strong", "곧 열려요"), h("p", "보상 정책이 정해지면 여기서 바로 바꿀 수 있어요."))),
      h("section.shop-grid", { "aria-label": "상품" },
        ITEMS.map((it) => h("article.card.shop-item",
          h("span.shop-item__icon", icon(it.icon, 26)),
          h("h3", it.name),
          h("p", it.desc),
          h("button.btn.btn--ghost.btn--sm.btn--block", { type: "button", disabled: true }, "준비 중")))));
  };
})();
