/* 학습 메이트 후보 비교 페이지 (mates.html). 실제 앱과 같은 Pet.mount·대사표·애니메이션을 쓴다. */
(function () {
  const { h, store } = UI;
  const SITUATIONS = [
    ["home.noJob", "홈 첫인사"], ["home.next", "다음 개념 권유"], ["home.taps", "쓰다듬기"], ["home.busy", "레슨 만드는 중"],
    ["home.allDone", "모두 통과"], ["home.empty", "과제 없음"], ["home.failed", "과제 읽기 실패"], ["home.tapNext", "쓰다듬기 (다음 개념)"],
    ["home.tapReview", "쓰다듬기 (복습)"], ["home.emptyTaps", "쓰다듬기 (과제 없음)"],
    ["learn.taskTitle", "설명 과제 제목"], ["learn.listening", "설명 듣는 중"], ["learn.passed", "통과"], ["learn.almost", "거의 다 옴"],
    ["learn.confused", "헷갈림"], ["learn.followTitle", "추가 질문 제목"], ["learn.placeholder", "입력칸 안내"], ["learn.send", "제출 버튼"],
    ["learn.bond", "친밀도 알림"], ["upload.intro", "업로드 안내"], ["me.grow", "성장 설명"],
  ];
  const MOODS = [["idle", "기본"], ["happy", "기쁨"], ["blink", "깜빡"], ["think", "생각"], ["sad", "아쉬움"]];
  const ACC = [["cap", "학사모 (오티)"], ["pixel_shades", "8비트 선글라스 (실피)"], ["propeller", "프로펠러 모자 (복치)"], ["ribbon", "하트 리본 핀 (포포)"]];
  const FAV = "otp.mate.fav";

  const st = { situation: "home.next", level: 3, concept: "재귀 호출", acc: {}, mood: "idle" };
  const variants = {};
  const cards = [];

  // 메이트 전용이라 자리가 겹쳐도(머리) 각자 자기 것만 보인다 → 상품 id를 키로 넘김
  const accMap = () => Object.fromEntries(Object.entries(st.acc).filter(([, on]) => on).map(([id]) => [id, id]));

  function card(m) {
    const stage = h("button.pet.cmp-pet", { type: "button", "aria-label": `${m.name} 쓰다듬기` });
    const bubble = h("p.cmp-bubble");
    const say = (key, mood) => {
      bubble.textContent = Pet.lineOf(m, key, { concept: st.concept });
      bubble.classList.remove("is-pop"); void bubble.offsetWidth; bubble.classList.add("is-pop");
      if (mood) Pet.mood(stage, mood);
    };
    const mount = () => {
      Pet.mount(stage, { mate: m.id, variant: variants[m.id], level: st.level, accessories: accMap(),
                         onPet: () => say("home.taps") });
      if (st.mood !== "idle") Pet.mood(stage, st.mood);
    };
    const favs = new Set(store.get(FAV, []));
    const fav = h("button.cmp-heart" + (favs.has(m.id) ? ".is-on" : ""), { type: "button", "aria-pressed": String(favs.has(m.id)), title: "마음에 들어요" }, "♥");
    fav.onclick = () => {
      const f = new Set(store.get(FAV, []));
      f.has(m.id) ? f.delete(m.id) : f.add(m.id);
      store.set(FAV, [...f]);
      fav.classList.toggle("is-on", f.has(m.id));
      renderFavs();
    };
    const sw = m.variants ? h("div.cmp-sw", Object.entries(m.variants).map(([name, c], i) => {
      const b = h("button.cmp-sw__b" + (i === 0 ? ".is-on" : ""), { type: "button", title: name, style: { "--c": c.accent || c.body } }, name);
      b.onclick = () => { variants[m.id] = name; sw.querySelectorAll("button").forEach((x) => x.classList.toggle("is-on", x === b)); mount(); };
      return b;
    })) : null;
    const scene = h("div.cmp-scene",
      h("button.btn.btn--ghost.btn--sm", { type: "button", onclick: () => say("learn.listening", "think") }, "설명 듣기"),
      h("button.btn.btn--ghost.btn--sm", { type: "button", onclick: () => say("learn.passed", "happy") }, "통과"),
      h("button.btn.btn--ghost.btn--sm", { type: "button", onclick: () => say("learn.confused", "sad") }, "헷갈림"),
      h("button.btn.btn--ghost.btn--sm", { type: "button", onclick: () => { Pet.mood(stage, "idle"); say(st.situation); } }, "원래대로"));
    const el = h("article.card.cmp-card",
      h("div.cmp-card__top", h("h2", m.name), h("span.chip", m.motif), m.candidate ? null : h("span.chip.chip--strong", "지금 메이트"), fav),
      h("div.cmp-stage", stage),
      bubble,
      h("dl.cmp-info", h("dt", "성격"), h("dd", m.personality), h("dt", "말투"), h("dd", m.tone || "")),
      sw, scene);
    cards.push({ m, mount, say, stage });
    mount();
    say(st.situation);
    return el;
  }

  function renderFavs() {
    const f = store.get(FAV, []);
    const names = f.map((id) => Pet.get(id)).filter(Boolean).map((m) => m.name);
    document.getElementById("favs").textContent = names.length ? `마음에 든 후보 (${names.length}): ${names.join(", ")}` : "♥를 눌러 마음에 드는 후보를 표시해 두세요 (이 브라우저에 저장).";
  }

  function controls() {
    const sel = h("select.field", { "aria-label": "상황" }, SITUATIONS.map(([k, l]) => h("option", { value: k, selected: k === st.situation }, l)));
    sel.onchange = () => { st.situation = sel.value; cards.forEach((c) => c.say(st.situation)); };
    const lv = h("input", { type: "range", min: 1, max: 10, value: st.level, "aria-label": "친밀도 레벨" });
    const lvOut = h("b", "Lv." + st.level);
    lv.oninput = () => { st.level = Number(lv.value); lvOut.textContent = "Lv." + st.level; cards.forEach((c) => c.mount()); };
    const concept = h("input.field", { type: "text", value: st.concept, "aria-label": "개념 이름" });
    concept.oninput = () => { st.concept = concept.value || "재귀 호출"; cards.forEach((c) => c.say(st.situation)); };
    const moods = h("div.cmp-row", MOODS.map(([k, l]) => {
      const b = h("button.btn.btn--ghost.btn--sm" + (k === st.mood ? ".is-on" : ""), { type: "button" }, l);
      b.onclick = () => { st.mood = k; moods.querySelectorAll("button").forEach((x) => x.classList.toggle("is-on", x === b)); cards.forEach((c) => Pet.mood(c.stage, k)); };
      return b;
    }));
    const acc = h("div.cmp-row", ACC.map(([id, l]) => {
      const b = h("button.btn.btn--ghost.btn--sm", { type: "button" }, l);
      b.onclick = () => { st.acc[id] = !st.acc[id]; b.classList.toggle("is-on", st.acc[id]); cards.forEach((c) => c.mount()); };
      return b;
    }));
    const petAll = h("button.btn.btn--primary.btn--sm", { type: "button" }, "모두 쓰다듬기");
    petAll.onclick = () => cards.forEach((c, i) => setTimeout(() => c.stage.click(), i * 120));
    UI.put(document.getElementById("ctrl"),
      h("label.cmp-ctl", h("span", "상황"), sel),
      h("label.cmp-ctl", h("span", "개념 이름 ({concept})"), concept),
      h("label.cmp-ctl", h("span", "친밀도 레벨 (머리 장식 성장)"), h("div.cmp-row", lv, lvOut)),
      h("div.cmp-ctl", h("span", "표정 (모두)"), moods),
      h("div.cmp-ctl", h("span", "액세서리 입혀 보기"), acc),
      h("div.cmp-ctl", h("span", "쓰다듬기 반응"), h("div.cmp-row", petAll)));
  }

  controls();
  UI.put(document.getElementById("grid"), Pet.list(true).map(card));
  renderFavs();
})();
