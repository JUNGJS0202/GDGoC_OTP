/*
 * 학습 메이트 실피 · 포포 · 복치 (2026-11-25, 사용자 콘셉트 스케치 → 오티풍 SVG, 후보 7종 중 확정 3종).
 * 학습메이트 고르기(views/mate.js)에 오티와 함께 나온다. pid = 백엔드 users.pet_id. 새 후보를 시험할 때는 candidate: true 로 넣으면 비교 페이지(mates.html)에만 보인다.
 * 대사는 「메이트 대사/<이름>.md」 → js/mate-lines.js.
 *
 * 틀은 오티와 같다 (pet.js 머리말): viewBox 0 0 200 210, .pet__body-wrap(선 = --pet-line, 굵기 4), .pet__grow > .pet__sprout(머리 장식,
 * 흔들림·레벨에 따라 커짐, Lv.8+ .pet__bloom), .face--idle/happy/blink/think/sad, .pet__dots, .acc[data-slot=head|face|neck|hand].
 * tap: 쓰다듬을 때 몸 애니메이션(css/mates.css)과 날리는 글자.
 */
(function () {
  const r = (n) => Math.round(n * 10) / 10;

  /** 표정 다섯 벌. l·r = 두 눈, m = 입. idle: dot(오티) · calm(= =) · lid(반쯤 감은 눈). s = 눈 크기 배율. noMouth: 부리 등 입을 따로 그린 경우 */
  function faces({ l, r: rt, m, s = 1, idle = "dot", noMouth = false, mouthW = 7 }) {
    const eye = ([x, y], dx = 0, dy = 0, rx = 6.5, ry = 8.5, hl = 2.4) =>
      `<ellipse cx="${r(x + dx)}" cy="${r(y + dy)}" rx="${r(rx * s)}" ry="${r(ry * s)}" style="fill:var(--pet-line)" stroke="none"/>` +
      `<circle cx="${r(x + dx + 2.5 * s)}" cy="${r(y + dy - 3.5 * s)}" r="${r(hl * s)}" fill="#fff" stroke="none"/>`;
    const [mx, my] = m;
    const w = mouthW;
    const smile = noMouth ? "" : `<path d="M${r(mx - w)} ${my} Q${mx} ${my + w} ${r(mx + w)} ${my}" fill="none" stroke-width="3.5"/>`;
    let idleFace;
    if (idle === "calm") {
      idleFace = [l, rt].map(([x, y]) => `<path d="M${x - 8} ${y - 3} H${x + 8} M${x - 8} ${y + 3.5} H${x + 8}" fill="none" stroke-width="3"/>`).join("") +
        (noMouth ? "" : `<path d="M${mx - 10} ${my} Q${mx} ${my + 7} ${mx + 10} ${my}" fill="none" stroke-width="3.5"/>`);
    } else if (idle === "lid") {
      idleFace = [l, rt].map(([x, y]) => `<path d="M${x - 6.5} ${y - 1} A6.5 6.5 0 0 0 ${x + 6.5} ${y - 1} Z" style="fill:var(--pet-line)" stroke="none"/>` +
        `<path d="M${x - 9} ${y - 2} H${x + 9}" fill="none" stroke-width="3.5"/>`).join("") +
        (noMouth ? "" : `<path d="M${mx - 6} ${my + 1} Q${mx} ${my - 1.5} ${mx + 6} ${my + 1}" fill="none" stroke-width="3.5"/>`);
    } else idleFace = eye(l) + eye(rt) + smile;
    const arc = ([x, y], up) => `<path d="M${x - 8} ${y + 3} Q${x} ${y + (up ? -8 : 5)} ${x + 8} ${y + 3}" fill="none"/>`;
    const happyMouth = noMouth ? "" : `<path d="M${mx - 9} ${my - 2} Q${mx} ${my + 13} ${mx + 9} ${my - 2} Z" fill="#e8798a" stroke-width="3.5"/>`;
    const flat = noMouth ? "" : `<path d="M${mx - 5} ${my + 2} H${mx + 5}" fill="none" stroke-width="3.5"/>`;
    const frown = noMouth ? "" : `<path d="M${mx - 7} ${my + 5} Q${mx} ${my - 1} ${mx + 7} ${my + 5}" fill="none" stroke-width="3.5"/>`;
    const brows = `<path d="M${l[0] - 10} ${l[1] - 12} L${l[0] + 8} ${l[1] - 8} M${rt[0] + 10} ${rt[1] - 12} L${rt[0] - 8} ${rt[1] - 8}" fill="none" stroke-width="3"/>`;
    return `<g class="face face--idle">${idleFace}</g>` +
      `<g class="face face--happy">${arc(l, true)}${arc(rt, true)}${happyMouth}</g>` +
      `<g class="face face--blink">${arc(l, false)}${arc(rt, false)}${idle === "calm" ? "" : smile}${idle === "calm" && !noMouth ? `<path d="M${mx - 10} ${my} Q${mx} ${my + 7} ${mx + 10} ${my}" fill="none" stroke-width="3.5"/>` : ""}</g>` +
      `<g class="face face--think">${eye(l, 4, -4, 6, 7.5, 2.2)}${eye(rt, 4, -4, 6, 7.5, 2.2)}${flat}</g>` +
      `<g class="face face--sad">${eye(l, 0, 2, 6, 7.5, 0)}${eye(rt, 0, 2, 6, 7.5, 0)}${brows}${frown}</g>`;
  }
  const dots = (x, y) => `<g class="pet__dots" stroke="none" style="fill:var(--c-primary)"><circle cx="${x}" cy="${y}" r="5"/><circle cx="${x + 16}" cy="${y - 14}" r="6.5"/><circle cx="${x + 34}" cy="${y - 30}" r="8"/></g>`;
  const slots = (o) => Object.entries(o).map(([k, t]) => `<g class="acc" data-slot="${k}" transform="${t}"></g>`).join("");
  const blush = (a, b, rx = 12, ry = 7) => `<ellipse class="pet__blush" cx="${a[0]}" cy="${a[1]}" rx="${rx}" ry="${ry}" style="fill:var(--pet-blush)" stroke="none" opacity=".85"/>` +
    `<ellipse class="pet__blush" cx="${b[0]}" cy="${b[1]}" rx="${rx}" ry="${ry}" style="fill:var(--pet-blush)" stroke="none" opacity=".85"/>`;
  const svg = (inner, shadow = [100, 198, 54]) =>
    `<svg viewBox="0 0 200 210" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">` +
    `<ellipse class="pet__shadow" cx="${shadow[0]}" cy="${shadow[1]}" rx="${shadow[2]}" ry="7" fill="rgba(47,91,227,.14)"/>` +
    `<g class="pet__body-wrap" style="stroke:var(--pet-line)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">${inner}</g></svg>`;
  const flower = (x, y, k = 1) => `<g transform="translate(${x} ${y}) scale(${k})">` +
    [0, 90, 180, 270].map((a) => `<ellipse cx="0" cy="-7" rx="5.5" ry="7" transform="rotate(${a})" style="fill:var(--pet-accent)" stroke-width="2.5"/>`).join("") +
    `<circle r="4" fill="#ffe08a" stroke-width="2.5"/></g>`;

  // 실피 — 포근한 말랑함 (무해한 슬라임 · 주먹밥 모양, 양옆 꽃 + 물결)
  const MONGLE = svg(
    `<g class="pet__grow" data-origin="100 70"><g class="pet__sprout">${flower(38, 70)}${flower(162, 70)}` +
    `<path d="M34 90 q4 4 0 8 q-4 4 0 8 M166 90 q-4 4 0 8 q4 4 0 8" fill="none" stroke-width="2.5"/>` +
    `<g class="pet__bloom">${flower(100, 38, 0.8)}</g></g></g>` +
    `<ellipse cx="58" cy="192" rx="12" ry="5" style="fill:var(--pet-body)" stroke-width="3"/>` +
    `<path d="M100 56 C120 56 134 72 148 98 C162 124 178 150 172 172 C168 188 150 192 130 192 H70 C50 192 32 188 28 172 C22 150 38 124 52 98 C66 72 80 56 100 56 Z" style="fill:var(--pet-body)"/>` +
    `<path d="M78 76 C84 68 92 64 100 64" fill="none" stroke="#fff" stroke-width="5" opacity=".9"/>` +
    blush([64, 150], [136, 150]) +
    faces({ l: [80, 134], r: [120, 134], m: [100, 152], idle: "calm" }) + dots(150, 74) +
    slots({ head: "translate(100 58)", face: "translate(100 134) scale(.9)", neck: "translate(100 168)", hand: "translate(160 172)" }));

  // 포포 — 외강내유 (흙감자 · 기울어진 감자, 머리 위 감자 싹, 반쯤 감은 눈)
  const POSIL = svg(
    `<g class="pet__grow" data-origin="84 66"><g class="pet__sprout">` +
    `<path d="M84 66 C82 56 84 48 88 40" fill="none"/>` +
    `<path d="M88 44 C78 34 68 38 66 44 C74 50 82 50 88 44 Z" fill="#b7d98a"/><path d="M87 42 C94 30 106 32 108 38 C100 46 94 46 87 42 Z" fill="#b7d98a"/>` +
    `<g class="pet__bloom"><circle cx="88" cy="34" r="5.5" fill="#c9a7e8"/><circle cx="88" cy="34" r="2" fill="#fff6a8" stroke="none"/></g></g></g>` +
    `<ellipse cx="80" cy="190" rx="14" ry="8" style="fill:var(--pet-body)"/><ellipse cx="128" cy="188" rx="14" ry="8" style="fill:var(--pet-body)"/>` +
    `<g transform="rotate(-14 104 128)">` +
    `<path d="M60 74 C86 56 140 58 162 84 C184 110 180 152 158 172 C136 192 84 194 58 174 C32 154 30 94 60 74 Z" style="fill:var(--pet-body)"/>` +
    `<g stroke="none" fill="#a9733f" opacity=".55"><circle cx="70" cy="96" r="3"/><circle cx="150" cy="102" r="3.5"/><circle cx="142" cy="160" r="3"/><circle cx="68" cy="152" r="2.5"/><circle cx="112" cy="174" r="3"/></g>` +
    `<path d="M150 124 l6 -3 M58 120 l-5 -2 M98 66 l1 -5" fill="none" stroke-width="3"/>` +
    blush([74, 136], [138, 136], 11, 6) +
    faces({ l: [86, 118], r: [124, 118], m: [105, 134], idle: "lid", mouthW: 6 }) + `</g>` +
    `<ellipse cx="46" cy="140" rx="9" ry="8" style="fill:var(--pet-body)"/><ellipse cx="166" cy="132" rx="9" ry="8" style="fill:var(--pet-body)"/>` +
    dots(156, 70) +
    slots({ head: "translate(132 76) rotate(12) scale(1.15)", face: "translate(104 114) rotate(-14) scale(.85)", neck: "translate(108 150) rotate(-14)", hand: "translate(168 134)" }));

  /** 복치 전용 표정 (🤓 이모지풍): 세로로 길쭉한 눈, 반달 웃음 + 앞니 두 개. 안경은 표정 위에 따로 그린다 */
  function nerdFaces() {
    const eyes = (dx = 0, dy = 0, ry = 9.5) => [85, 129].map((x) =>
      `<ellipse cx="${x + dx}" cy="${111 + dy}" rx="4.6" ry="${ry}" style="fill:var(--pet-line)" stroke="none"/>`).join("");
    // 앞니 두 개: 입술 아래로 삐져나옴
    const teeth = (y = 141, hgt = 12) => `<g fill="#fff" stroke-width="2.5"><rect x="100" y="${y}" width="8.5" height="${hgt}" rx="3"/><rect x="108.5" y="${y}" width="8.5" height="${hgt}" rx="3"/></g>`;
    const grin = `<path d="M80 138 Q108 166 136 138 Z" style="fill:#6b3a2a" stroke-width="3.5"/>` + teeth(139);
    const bigGrin = `<path d="M76 136 Q108 172 140 136 Z" style="fill:#6b3a2a" stroke-width="3.5"/><path d="M96 156 Q108 162 120 156" fill="none" stroke="#e8798a" stroke-width="5"/>` + teeth(137);
    // 기본 표정은 아쉬움 얼굴 (발표용 기획, 2026-11-26). 앞니 웃는 얼굴은 face--grin으로 남겨 둠 (지금은 안 보임)
    const sadBrows = `<path d="M70 86 L90 92 M144 86 L124 92" fill="none" stroke-width="3.5"/>`;
    const sadMouth = `<path d="M88 152 Q98 142 108 148 Q118 142 128 152" fill="none" stroke-width="3.5"/>${teeth(146, 7)}`;
    return `<g class="face face--idle">${eyes(0, 3, 8)}${sadBrows}${sadMouth}</g>` +
      `<g class="face face--grin">${eyes()}${grin}</g>` +
      `<g class="face face--happy"><path d="M78 114 Q85 103 92 114 M122 114 Q129 103 136 114" fill="none" stroke-width="4"/>${bigGrin}</g>` +
      `<g class="face face--blink"><path d="M79 115 H91 M123 115 H135" fill="none" stroke-width="4"/>${sadBrows}${sadMouth}</g>` +
      // 생각: 눈을 위로 치켜뜨고 입은 한쪽만 올린 '사실은 말이지…' 표정 + 렌즈 번쩍
      `<g class="face face--think">${eyes(3, -5, 8.5)}<path d="M92 146 Q110 150 124 140" fill="none" stroke-width="3.5"/>` +
      `<rect x="103" y="146" width="8.5" height="11" rx="3" fill="#fff" stroke-width="2.5"/>` +
      `<path d="M140 92 l3 -7 l2 7 l7 2 l-7 2 l-2 7 l-3 -7 l-7 -2 Z" fill="#fff" stroke="#1d1d24" stroke-width="2"/>` +
      // ☝ "사실은 말이지…" — 옆지느러미 손가락
      `<path d="M150 150 C146 140 150 130 158 128 L158 110 C158 104 166 104 166 110 L166 130 C172 134 172 148 164 154 Z" style="fill:var(--pet-fin)" stroke-width="3.5"/></g>` +
      `<g class="face face--sad">${eyes(0, 3, 8)}<path d="M70 86 L90 92 M144 86 L124 92" fill="none" stroke-width="3.5"/>` +
      `<path d="M88 152 Q98 142 108 148 Q118 142 128 152" fill="none" stroke-width="3.5"/>${teeth(146, 7)}` +
      // 기본 얼굴도 아쉬움이라, 진짜 아쉬울 때(통과 못 함)는 눈물 한 방울
      `<path d="M80 128 C76 135 76 140 80 141 C84 140 84 135 80 128 Z" fill="#bfe3ff" stroke-width="2"/></g>` +
      // 쑥스러움 (쓰다듬을 때): 시선을 아래 옆으로 피하고, 입은 우물쭈물, 볼에 /// 와 땀 한 방울
      `<g class="face face--shy">${eyes(-5, 4, 7)}<path d="M96 148 Q102 144 108 148 Q114 152 120 147" fill="none" stroke-width="3.5"/>` +
      `<rect x="104" y="149" width="8" height="7" rx="2.5" fill="#fff" stroke-width="2.5"/>` +
      `<path d="M54 136 l4 -7 M60 138 l4 -7 M66 140 l4 -7 M146 140 l4 -7 M152 138 l4 -7 M158 136 l4 -7" fill="none" stroke="#e57b8c" stroke-width="2.5"/>` +
      `<path d="M160 86 C156 92 156 97 160 98 C164 97 164 92 160 86 Z" fill="#bfe3ff" stroke-width="2"/></g>`;
  }

  // 복치 — 생긴 것과 달리 친절함 (개복치 + 굵은 뿔테 🤓 · 기본 표정은 아쉬움 얼굴, 세로로 긴 눈, 앞니 두 개, 생각할 때 ☝, 쓰다듬으면 쑥스러워함, 등지느러미가 자람)
  const BOKCHI = svg(
    `<g class="pet__grow" data-origin="106 60"><g class="pet__sprout">` +
    `<path d="M84 64 Q96 46 116 26 Q118 46 130 64 Z" style="fill:var(--pet-fin)"/>` +
    `<path d="M98 60 L112 36 M108 62 L116 40 M118 62 L118 44" fill="none" stroke-width="2" opacity=".45"/>` +
    `<g class="pet__bloom"><path d="M116 24 l4 -8 l2 8 l8 2 l-8 3 l-2 8 l-3 -8 l-8 -2 Z" fill="#ffd36e" stroke-width="2"/></g></g></g>` +
    `<path d="M100 186 C98 200 108 206 122 202 C116 196 116 190 116 184 Z" style="fill:var(--pet-fin)"/>` +
    `<path d="M100 56 C142 56 170 88 170 124 C170 160 142 190 100 190 C68 190 44 168 38 140 C34 120 40 94 58 76 C70 64 84 56 100 56 Z" style="fill:var(--pet-body)"/>` +
    `<path d="M42 96 Q26 104 32 118 Q22 130 34 144 Q26 154 40 160" fill="none" stroke-width="3.5"/>` +
    `<path d="M54 92 C58 80 66 72 76 66" fill="none" stroke="#fff" stroke-width="5" opacity=".75"/>` +
    `<ellipse cx="156" cy="138" rx="9" ry="14" transform="rotate(-24 156 138)" style="fill:var(--pet-fin)" stroke-width="3.5"/>` +
    blush([62, 140], [152, 140], 11, 6) +
    nerdFaces() +
    // 🤓 뿔테: 굵은 검은 사각 테 (렌즈는 살짝 비침)
    `<g stroke="#1d1d24" stroke-width="5.8" stroke-linejoin="round">` +
    `<rect x="66" y="96" width="38" height="31" rx="11" fill="rgba(255,255,255,.22)"/><rect x="110" y="96" width="38" height="31" rx="11" fill="rgba(255,255,255,.22)"/>` +
    `<path d="M104 106 Q107 101 110 106 M66 104 L52 99 M148 104 L162 99" fill="none"/></g>` +
    `<path d="M73 102 L80 99 M117 102 L124 99" fill="none" stroke="#fff" stroke-width="3" opacity=".8"/>` +
    dots(156, 66) +
    slots({ head: "translate(84 64) rotate(-18)", face: "translate(107 110) scale(1.05)", neck: "translate(106 160)", hand: "translate(160 140)" }));

  // 2026-11-25 확정: 오티 + 실피 · 포포 · 복치 (나머지 후보 4종은 제거). 색은 기본색 하나. 이름·부제목 2026-11-26
  [
    { id: "silpi", pid: "pet2", name: "실피", motif: "포근한 말랑함", personality: "조용히 곁을 지켜 주는 친구 — 재촉하지 않고 기다려 줘요", tone: "반말 · 말수 적고 말끝을 흐림",
      colors: { body: "#f6efe3", line: "#5a4a42", blush: "#f3c1c8", accent: "#f29bb7" },
      svg: MONGLE, tap: { anim: "squish", particle: "❀" } },
    { id: "popo", pid: "pet3", name: "포포", motif: "외강내유", personality: "차가워 보여도 속은 다정한 친구 (츤데레)", tone: "반말 · 퉁명하지만 끝까지 들어 줌",
      colors: { body: "#d9a86c", line: "#5b3a26", blush: "#e99a8a" }, svg: POSIL, tap: { anim: "huff", particle: "…" } },
    { id: "bokchi", pid: "pet4", name: "복치", motif: "생긴 것과 달리 친절함", personality: "웃기게 생긴 너드 🤓 — '사실은 말이지 ☝' 하며 신나서 캐묻고, 잘하면 바로 인정", tone: "반말 · '흠', 검증 말투, 쓰다듬으면 몹시 쑥스러워함",
      colors: { body: "#f3d98a", line: "#3e4a5e", blush: "#f2b0b8", fin: "#e6c56c" },
      svg: BOKCHI, tap: { anim: "shy", particle: "///", mood: "shy" } },
  ].forEach((m) => Pet.register(m));
})();
