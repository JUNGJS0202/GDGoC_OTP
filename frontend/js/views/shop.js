/*
 * 상점 — #/shop. 개념을 통과해 모은 포인트로 산다. 구매 · 착용 · 프로필 이미지는 서버 API (/api/shop, js/progress.js).
 *   가격 · 살 수 있는지는 서버 값 (Progress.price). 이름 · 설명 · 그림만 여기 (Progress.ITEMS · pet.js).
 *
 *   가게 앞     줄무늬 차양 + 학습메이트가 점원으로 1인칭 인사 (메이트마다 말투가 다름: 대사 shop.hello · shop.taps, lines/*.md) + 동전 지갑
 *   진열대      [학습 도구] 스트릭 정지권 · 친밀도 부스터 / [액세서리] 메이트 전용 4종 / [프로필 이미지] 4종 /
 *               [뱃지] 후원자 2종 · 상점의 전설 (사면 뱃지 모음에 영구로, js/badges.js) / [배경] 준비 중
 *               카테고리 칩을 누르면 그 진열대로 이동
 *   상품 카드   진열 그림 · 이름 · 설명 · 가격표(동전) + 사기 버튼.
 *               상태는 리본으로: NEW · N개 보유 중 · 보유 중 · 착용 중 · 사용 중. 포인트가 모자라면 누를 때 토스트로 알려 준다
 *               더 살 수 없는 상태는 회색으로 눌린 듯한 버튼 (.is-pressed): 사용 중 · 포인트가 모자람(처음부터) ·
 *               정지권을 가득 가진 채 누름 · 학습메이트 없이 누름. 누르면 이유를 토스트로 알려 준다
 */
(function () {
  const { h, icon } = UI;
  const EMPTY_BACKGROUND = 3;
  const NEW_ITEMS = new Set(["booster"]);   // 새로 들어온 상품 (리본 NEW)

  const coin = () => h("span.coin", { "aria-hidden": "true" }, "P");
  const price = (n) => h("span.price", coin(), n.toLocaleString());

  function art(id) {
    const it = Progress.ITEMS[id];
    if (id === "freeze") return h("div.shop-item__art.shop-item__art--freeze", { "aria-hidden": "true" }, "❄");
    if (id === "booster") return h("div.shop-item__art.shop-item__art--boost", { "aria-hidden": "true" }, h("span", "💗"), h("b", "×2"));
    if (it.kind === "accessory" && Pet.ACCESSORIES[id]) {
      // 전용 메이트에게 그 액세서리를 씌운 미리보기 (착용은 하지 않음)
      const face = h("div.shop-item__art");
      Pet.mount(face, { mate: it.mate, accessories: { [it.slot]: id } });
      return face;
    }
    if (it.kind === "avatar") return h("div.shop-item__art.shop-item__art--avatar", h("img", { src: it.img, alt: "", width: 88, height: 88 }));
    if (it.kind === "badge" && Badges.get(id)) return h("div.shop-item__art.shop-item__art--badge", Badges.art(Badges.get(id), { size: 92 }));
    return h("div.shop-item__art", icon("help", 28));
  }

  /**
   * 상품 카드 하나.
   * state: {ribbon, meta, action: {label, onClick, disabled, ghost} | null, mateOnly}
   */
  function card(id, { ribbon, meta, action, mateOnly }) {
    const it = Progress.ITEMS[id];
    // 포인트가 모자란 '사기'는 처음부터 눌린 회색 (aria-disabled: 사지는 않고, 누르면 왜 안 되는지 토스트)
    const poor = action && action.label === "사기" && !action.disabled && Progress.points < Progress.price(id);
    const btn = action
      ? h("button.btn.btn--sm" + (action.disabled || poor ? ".is-pressed" : action.ghost ? ".btn--ghost" : ".btn--primary"),
          { type: "button", disabled: !!action.disabled, "aria-disabled": poor ? "true" : null }, action.label)
      : null;
    if (btn && action.onClick) btn.onclick = action.onClick;
    return h("article.card.shop-item" + (ribbon ? ".has-ribbon" : ""), { "aria-label": it.name },
      ribbon ? h("span.shop-item__ribbon.shop-item__ribbon--" + ribbon.kind, ribbon.text) : null,
      h("div.shop-item__shelf", art(id)),
      h("div.shop-item__body",
        mateOnly ? h("span.chip.chip--mate", `${mateOnly} 전용`) : null,
        h("b", it.name), h("p", it.desc),
        meta ? h("p.shop-item__own", meta) : null),
      h("div.shop-item__foot",
        price(Progress.price(id)),
        btn));
  }

  /** 지금은 살 수 없음: 알려 주고 그 버튼은 회색으로 눌린 상태로 (더는 안 눌림) */
  function refuse(e, msg) {
    UI.toast(msg);
    const b = e.currentTarget;
    b.classList.remove("btn--primary", "btn--ghost");
    b.classList.add("is-pressed");
    b.disabled = true;
  }
  const NEED_MATE = `${Pet.josa(Pet.ROLE, "와")} 함께할 때 쓸 수 있어요.`;

  /** 서버에서 사고(POST /api/shop/buy) 성공하면 done. 못 사면 서버가 준 이유를 토스트로 */
  async function buy(id, done) {
    const r = await Progress.buy(id);
    if (!r.ok) return UI.toast(r.reason, "error");
    API.event("shop_buy", { payload: { item: id, price: Progress.price(id) } });
    await done();
  }

  // ── 상품별 상태 ──
  function freezeCard(rerender) {
    const it = Progress.ITEMS.freeze;
    const full = Progress.freezes >= it.max;
    return card("freeze", {
      ribbon: Progress.freezes ? { kind: "own", text: `${Progress.freezes}개 보유 중` } : null,
      meta: Progress.freezes ? `${Progress.freezes}개 보유 중 · 최대 ${it.max}개` : `최대 ${it.max}개까지 가질 수 있어요`,
      action: { label: "사기", onClick: (e) => {
        if (full) return refuse(e, `스트릭 정지권은 최대 ${it.max}개까지 살 수 있어요.`);   // 가득 참
        buy("freeze", () => { UI.toast(`스트릭 정지권을 샀어요. (${Progress.freezes}개 보유 중)`); rerender(); });
      } },
    });
  }

  function boosterCard(ctx, rerender) {
    const it = Progress.ITEMS.booster;
    const left = Progress.boosts;
    return card("booster", {
      ribbon: left ? { kind: "use", text: `${left}회 남음` } : NEW_ITEMS.has("booster") ? { kind: "new", text: "NEW" } : null,
      meta: left ? `사용 중 · 다음 통과 ${left}번 친밀도 2배` : `${it.charges}회짜리 · 통과할 때마다 1회씩 써요`,
      action: !ctx.pet ? { label: "사기", onClick: (e) => refuse(e, NEED_MATE) }
        : left ? { label: "사용 중", disabled: true }
        : { label: "사기", onClick: () => buy("booster", () => { UI.toast(`친밀도 부스터를 샀어요! 다음 통과 ${Progress.boosts}번 동안 친밀도 2배`); rerender(); }) },
    });
  }

  function accessoryCard(id, ctx, rerender) {
    const it = Progress.ITEMS[id];
    const owned = Progress.inventory[id];
    const on = Progress.equipped[id];
    const forMate = it.mate && Pet.get(it.mate);
    return card(id, {
      mateOnly: forMate ? forMate.name : null,
      ribbon: on ? { kind: "use", text: "착용 중" } : owned ? { kind: "own", text: "보유 중" } : null,
      action: !ctx.pet ? { label: "사기", onClick: (e) => refuse(e, NEED_MATE) }
        : owned ? { label: "프로필에서 입기", ghost: true, onClick: () => App.go("#/me") }
        : { label: "사기", onClick: () => buy(id, async () => {
              await Progress.equip(id, true);
              Pet.redress();
              UI.toast(`${Pet.josa(it.name, "을")} 샀어요. ${forMate ? Pet.josa(forMate.name, "에게") + " 입혔어요!" : ""}`);
              rerender();
            }) },
    });
  }

  function avatarCard(id, ctx, rerender) {
    const it = Progress.ITEMS[id];
    const owned = Progress.inventory[id];
    const using = Progress.avatar === id;
    const use = async () => {
      const r = await Progress.setAvatar(id);
      if (!r.ok) UI.toast(r.reason, "error");
      App.refreshAvatar();
      return r.ok;
    };
    return card(id, {
      ribbon: using ? { kind: "use", text: "사용 중" } : owned ? { kind: "own", text: "보유 중" } : null,
      action: !ctx.pet ? { label: owned ? "사용하기" : "사기", ghost: owned, onClick: (e) => refuse(e, NEED_MATE) }
        : using ? { label: "사용 중", disabled: true }
        : owned ? { label: "사용하기", ghost: true, onClick: async () => { if (await use()) UI.toast(`프로필을 ${Pet.josa(it.name, "로")} 바꿨어요.`); rerender(); } }
        : { label: "사기", onClick: () => buy(id, async () => { await use(); UI.toast(`${Pet.josa(it.name, "을")} 샀어요. 프로필에 바로 썼어요!`); rerender(); }) },
    });
  }

  /** 상점 뱃지: 학습메이트 없이도 산다. 사면 축하 창 (js/badges.js) */
  function badgeCard(id, ctx, rerender) {
    const owned = Progress.inventory[id];
    return card(id, {
      ribbon: owned ? { kind: "own", text: "보유 중" } : null,
      meta: owned ? "뱃지 모음에 있어요" : "사면 뱃지 모음에 영구로 남아요",
      action: owned ? { label: "보유 중", disabled: true }
        : { label: "사기", onClick: () => buy(id, () => { rerender(); setTimeout(() => Badges.show(Badges.get(id), ctx), 300); }) },
    });
  }

  const soon = (label) => h("article.card.shop-item.is-soon", { "aria-label": "준비 중" },
    h("div.shop-item__shelf", h("div.shop-item__art", "?")),
    h("div.shop-item__body", h("b", "준비 중"), h("p", label)),
    h("div.shop-item__foot", h("span.price.price--soon", "곧 입고")));

  /** 가게 앞: 차양 · 점원(학습메이트) · 지갑 */
  function front(ctx) {
    let keeper;
    if (ctx.pet) {
      const pet = h("button.shop-front__keeper.pet", { type: "button", "aria-label": `${Pet.NAME} 쓰다듬기` });
      // 점원 = 내 학습메이트가 자기 말투로 (나를 꾸며 줘 · 1인칭)
      const say = h("p.shop-front__say", { "aria-live": "polite" }, Pet.line("shop.hello"));
      const lines = Pet.lines("shop.taps");
      Pet.mount(pet, { onPet: () => { say.textContent = lines[Math.floor(Math.random() * lines.length)]; } });
      keeper = h("div.shop-front__staff", pet, say);
    } else {
      keeper = h("div.shop-front__staff", h("span.shop-front__sign", { "aria-hidden": "true" }, "🏪"),
        h("p.shop-front__say", "어서 오세요! 설명하며 모은 포인트로 골라 보세요."));
    }
    return h("section.card.shop-front",
      h("div.shop-front__awning", { "aria-hidden": "true" }),
      h("div.shop-front__body",
        h("div.shop-front__head",
          h("h1", "OTP 상점"),
          h("p", "개념을 통과하면 포인트가 쌓여요.")),
        keeper,
        h("div.shop-front__wallet", { "aria-label": `보유 포인트 ${Progress.points.toLocaleString()}P` },
          h("span.shop-front__purse", coin(), h("strong", Progress.points.toLocaleString()), h("small", "P")))));
  }

  window.Views.shop = async function (root, _p, ctx) {
    const rerender = () => App.rerender(true);
    const fresh = await Progress.loadShop();   // 가격 · 잔액 · 가진 것을 서버에서 새로
    if (!fresh.ok) UI.toast(`상점 정보를 새로 불러오지 못했어요. ${fresh.reason}`, "error");
    const sections = [
      ["tools", "🧰", "학습 도구", "공부를 도와줘요"],
      ["acc", "🎀", ctx.pet ? `${Pet.ROLE} 액세서리` : "액세서리", ctx.pet ? "사면 바로 입혀요" : `${Pet.josa(Pet.ROLE, "를")} 켜면 입힐 수 있어요`],
      ["avatar", "🖼️", "프로필 이미지", "오른쪽 위 내 아바타"],
      ["badge", "🏅", "뱃지", "뱃지 모음에 영구로 남아요"],
      ["bg", "🏞️", "배경 꾸미기", "준비 중"],
    ];
    const sec = ([id, emoji, title, sub]) => h("h2.shop-sec", { id: "shop-" + id },
      h("span.shop-sec__emoji", { "aria-hidden": "true" }, emoji), title, h("small", sub));
    const cats = h("nav.shop-cats", { "aria-label": "상품 종류" }, sections.map(([id, emoji, title]) =>
      h("button.shop-cat", { type: "button", onclick: () => document.getElementById("shop-" + id).scrollIntoView({ behavior: "smooth", block: "start" }) },
        h("span", { "aria-hidden": "true" }, emoji), title)));
    UI.put(root,
      front(ctx),
      cats,
      sec(sections[0]),
      h("div.shop-grid", freezeCard(rerender), boosterCard(ctx, rerender)),
      sec(sections[1]),
      h("div.shop-grid", [
        "cap", "pixel_shades", "ribbon", "propeller",
        "santa_hat", "winter_earmuffs", "winter_scarf", "reindeer_band",
        "sprout_beanie", "flower_headband", "bandage", "fish_pin"
      ].map((id) => accessoryCard(id, ctx, rerender))),
      sec(sections[2]),
      h("div.shop-grid", ["avatar_oti", "avatar_silpi", "avatar_popo", "avatar_bokchi"].map((id) => avatarCard(id, ctx, rerender))),
      sec(sections[3]),
      h("div.shop-grid", ["shop_oti", "shop_oti_crossed", "shop_bokchi"].map((id) => badgeCard(id, ctx, rerender))),
      sec(sections[4]),
      h("div.shop-grid", Array.from({ length: EMPTY_BACKGROUND }, () => soon("홈 배경"))),
      h("p.form-hint.shop-note", "포인트 · 구매 기록은 계정에 저장돼요. 다른 기기에서 로그인해도 그대로예요."));
  };
})();
