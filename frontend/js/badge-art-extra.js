/*
 * 새 뱃지 시안 (2026-11-26) — badges.js 의 art()와 같은 틀(viewBox 0 0 100 112, 안쪽 원 = 중심 50,50 반지름 34)에 넣을 그림.
 *   GLYPH[name]([rim, face, ink]) → SVG 문자열. 안쪽 원 배경까지 그린다(원으로 잘라 냄).
 *   EXTRA_TIERS: 이름 · 설명 · 색. js/badges.js가 뱃지 목록(ALL)에 넣고, 받는 조건은 서버(backend/app/progress.py · shop.py)가 정한다
 *   (번들 해결 = 처음 통과한 개념 수 · 복귀 = 3일 이상 쉬고 돌아옴 · 상점 = 포인트로 구매. 상점 가격은 서버 shop.py가 기준).
 * 그림은 모두 새로 그린 것(밈 · 다른 게임 캐릭터를 옮기지 않음). 메이트 모양은 frontend/img/avatars/{oti,bokchi}.svg 와 같은 선.
 */
(function (root) {
  const clip = (id) => `<clipPath id="bx-clip-${id}"><circle cx="50" cy="50" r="34"/></clipPath>`;
  const inCircle = (id, body) => `<g clip-path="url(#bx-clip-${id})">${body}</g>`;

  /** 가운데에서 퍼지는 빛살 (n개, 두 색 번갈아) */
  function rays(cx, cy, n, a, b, turn = 0) {
    let s = "";
    for (let i = 0; i < n; i++) {
      const t0 = ((i / n) * 2 + turn) * Math.PI, t1 = (((i + 1) / n) * 2 + turn) * Math.PI;
      s += `<path d="M${cx} ${cy}L${(cx + 80 * Math.cos(t0)).toFixed(1)} ${(cy + 80 * Math.sin(t0)).toFixed(1)}L${(cx + 80 * Math.cos(t1)).toFixed(1)} ${(cy + 80 * Math.sin(t1)).toFixed(1)}Z" fill="${i % 2 ? b : a}"/>`;
    }
    return s;
  }
  /** 네 꼭지 반짝이 */
  const star = (x, y, r, fill = "#fff", op = 1) =>
    `<path d="M${x} ${y - r}Q${x + r * 0.18} ${y - r * 0.18} ${x + r} ${y}Q${x + r * 0.18} ${y + r * 0.18} ${x} ${y + r}Q${x - r * 0.18} ${y + r * 0.18} ${x - r} ${y}Q${x - r * 0.18} ${y - r * 0.18} ${x} ${y - r}Z" fill="${fill}" opacity="${op}"/>`;

  // ── 뇌 (번들 해결 개수) ──
  const BRAIN = { fill: "#ff9fcf", fold: "#e0609f", line: "#9b2a66" };
  const BRAIN_PATH = "M30 56C23 52 24 42 31 39C31 31 39 27 45 30C48 25 57 25 60 30C66 27 74 31 73 38C79 41 79 51 73 55C74 62 67 66 61 63C57 67 46 67 42 63C35 66 28 62 30 56Z";
  /** 뇌 몸통 + 주름 + 아래 줄기. face = 얼굴 SVG, jaw = 턱(1000개) */
  function brain(face, { jaw = "", tint = BRAIN.fill } = {}) {
    return `<g stroke="${BRAIN.line}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
      <path d="M55 63C56 68 58 71 62 72C60 68 60 65 61 62Z" fill="${BRAIN.fold}"/>
      ${jaw}
      <path d="${BRAIN_PATH}" fill="${tint}"/>
      <g fill="none" stroke="${BRAIN.fold}" stroke-width="1.8">
        <path d="M51 29C49 33 52 36 50 40"/><path d="M36 41C39 39 42 42 44 40"/><path d="M60 35C62 38 65 36 67 39"/>
        <path d="M28 49C31 48 32 51 34 50"/><path d="M73 47C70 46 69 49 67 48"/><path d="M40 33C41 35 43 35 44 34"/>
      </g>
      <path d="M35 37C37 33 40 32 42 32" fill="none" stroke="#fff" stroke-width="2.2" opacity=".75"/>
      ${face}
    </g>`;
  }
  const blush = `<g stroke="none" fill="#ff6fa8" opacity=".55"><ellipse cx="37" cy="53" rx="3.4" ry="2"/><ellipse cx="63" cy="53" rx="3.4" ry="2"/></g>`;
  /** 선글라스 (lens = 채우기) */
  const shades = (lens = "#1d1d24", shine = "#fff") => `<g stroke="#1d1d24" stroke-width="1.8">
      <path d="M36 44H48Q49 44 48.6 46L47.6 50Q47 52 45 52H40Q37.6 52 37 50L35.6 46Q35.4 44 36 44Z" fill="${lens}"/>
      <path d="M52 44H64Q64.6 44 64.4 46L63 50Q62.4 52 60 52H55Q53 52 52.4 50L51.4 46Q51 44 52 44Z" fill="${lens}"/>
      <path d="M48 45.5Q50 44 52 45.5M36 45L31 43.5M64 45L69 43.5" fill="none"/></g>
    <path d="M39 46L41 45M55 46L57 45" stroke="${shine}" stroke-width="1.4" opacity=".85"/>`;

  const GLYPH = {
    // 10개 · brain wake — 이제 막 일어남: 반쯤 뜬 눈, 금빛 반짝이 배경
    brain_wake: ([, , ink]) => `<defs>${clip("wake")}<radialGradient id="bx-g-wake" cx="50%" cy="45%" r="60%"><stop offset="0" stop-color="#fff3c4"/><stop offset="1" stop-color="#c99a3a"/></radialGradient></defs>` +
      inCircle("wake", `<rect width="100" height="112" fill="url(#bx-g-wake)"/>${rays(50, 46, 18, "rgba(255,255,255,.16)", "rgba(255,255,255,0)")}` +
        star(24, 30, 3.2) + star(76, 28, 2.4) + star(80, 64, 2.8) + star(20, 62, 2) + star(66, 20, 1.6)) +
      brain(`<g fill="${BRAIN.line}" stroke="none"><path d="M39 47.5Q42.5 51.5 46 47.5Z"/><path d="M54 47.5Q57.5 51.5 61 47.5Z"/></g>
        <path d="M38.5 47.2H46.5M53.5 47.2H61.5" stroke-width="2"/>${blush}<path d="M47 56Q50 58.4 53 56" fill="none" stroke-width="2"/>`) +
      `<text x="71" y="31" font-size="8" font-weight="900" fill="${ink}" opacity=".7" style="font-family:var(--font, sans-serif)">z</text><text x="76" y="25" font-size="5.5" font-weight="900" fill="${ink}" opacity=".5" style="font-family:var(--font, sans-serif)">z</text>`,

    // 50개 · brain walk — 걸음마: 눈이 반짝, 파란 빛살 배경 + 발자국
    brain_walk: () => `<defs>${clip("walk")}<radialGradient id="bx-g-walk" cx="50%" cy="46%" r="55%"><stop offset="0" stop-color="#ffffff"/><stop offset=".35" stop-color="#9fe6ff" stop-opacity=".9"/><stop offset="1" stop-color="#2f6bff" stop-opacity="0"/></radialGradient></defs>` +
      inCircle("walk", `<rect width="100" height="112" fill="#2f6bff"/>${rays(50, 46, 16, "#1f4fe0", "#3f8dff")}<rect width="100" height="112" fill="url(#bx-g-walk)"/>
        <g fill="#fff" opacity=".9"><ellipse cx="33" cy="76" rx="2.6" ry="3.6" transform="rotate(-18 33 76)"/><ellipse cx="41" cy="72" rx="2.6" ry="3.6" transform="rotate(-18 41 72)"/></g>`) +
      brain(`<g stroke="none"><ellipse cx="43" cy="48" rx="3.2" ry="4" fill="${BRAIN.line}"/><ellipse cx="57" cy="48" rx="3.2" ry="4" fill="${BRAIN.line}"/>
        <circle cx="44.2" cy="46.4" r="1.3" fill="#fff"/><circle cx="58.2" cy="46.4" r="1.3" fill="#fff"/></g>${blush}
        <path d="M45.5 55Q50 61 54.5 55Z" fill="#c2306e" stroke-width="1.8"/>`),

    // 100개 · brain run — 달릴 수 있음: 선글라스, 하늘 빛 + 속도 선
    brain_run: () => `<defs>${clip("run")}<linearGradient id="bx-g-run" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e8fbff"/><stop offset=".55" stop-color="#7fd0ff"/><stop offset="1" stop-color="#ff9b5c"/></linearGradient></defs>` +
      inCircle("run", `<rect width="100" height="112" fill="url(#bx-g-run)"/>
        <g fill="#fff" opacity=".22">${[-30, -15, 0, 15, 30].map((d) => `<path d="M50 6L${50 + d - 4} 70H${50 + d + 4}Z" transform="rotate(${d} 50 6)"/>`).join("")}</g>
        <g stroke="#fff" stroke-width="2.4" stroke-linecap="round" opacity=".95"><path d="M14 44H24M12 52H22M16 60H26"/></g>` + star(74, 24, 2.4) + star(24, 28, 1.8)) +
      brain(`${shades()}${blush}<path d="M44 56Q50 61.5 56 56" fill="none" stroke-width="2.2"/>`),

    // 250개 · brain spark — 생각이 폭발: 청록 빛, 선글라스 + 번개
    brain_spark: () => `<defs>${clip("spark")}<radialGradient id="bx-g-spark" cx="50%" cy="48%" r="60%"><stop offset="0" stop-color="#e6ffff"/><stop offset=".5" stop-color="#58e6f5"/><stop offset="1" stop-color="#1f6fd1"/></radialGradient></defs>` +
      inCircle("spark", `<rect width="100" height="112" fill="url(#bx-g-spark)"/>${rays(50, 48, 20, "rgba(255,255,255,.22)", "rgba(255,255,255,0)", 0.05)}` +
        star(22, 34, 2.6) + star(78, 60, 2.2) + star(70, 22, 1.8) + star(26, 66, 1.6)) +
      `<g fill="#ffe14d" stroke="#b06d00" stroke-width="1.4" stroke-linejoin="round"><path d="M27 22L22 31H27L24 38L32 27H27Z"/><path d="M76 30L71 39H76L73 46L81 35H76Z"/></g>` +
      brain(`${shades("#16304f", "#9ff6ff")}${blush}<path d="M43.5 55.5H56.5Q55 61 50 61Q45 61 43.5 55.5Z" fill="#fff" stroke-width="1.9"/><path d="M44.5 57.4H55.5" stroke-width="1.2"/>`),

    // 500개 · brain fresh — brain rot의 반대: 무지개 배경, 하트 선글라스, 새 잎
    brain_fresh: () => `<defs>${clip("fresh")}<linearGradient id="bx-g-heart" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ff5fb8"/><stop offset=".5" stop-color="#ffd84d"/><stop offset="1" stop-color="#4de1ff"/></linearGradient></defs>` +
      inCircle("fresh", `<rect width="100" height="112" fill="#ffe14d"/>${(() => { const c = ["#ff4fa3", "#ffd23f", "#3fe0ff", "#8cff5a", "#b46bff", "#ff8a3d"]; let s = ""; for (let i = 0; i < 18; i++) { const t0 = (i / 18) * 2 * Math.PI, t1 = ((i + 1) / 18) * 2 * Math.PI; s += `<path d="M50 48L${(50 + 80 * Math.cos(t0)).toFixed(1)} ${(48 + 80 * Math.sin(t0)).toFixed(1)}L${(50 + 80 * Math.cos(t1)).toFixed(1)} ${(48 + 80 * Math.sin(t1)).toFixed(1)}Z" fill="${c[i % 6]}"/>`; } return s; })()}
        <circle cx="50" cy="48" r="20" fill="#fff" opacity=".55"/>` + star(24, 30, 2.6) + star(78, 66, 2.6) + star(74, 24, 2)) +
      `<g stroke="${BRAIN.line}" stroke-width="1.8" stroke-linejoin="round"><path d="M50 26C49 21 51 18 55 17C55 21 54 24 50 26Z" fill="#7ee08a"/></g>` +
      brain(`<g stroke="#1d1d24" stroke-width="1.6" stroke-linejoin="round">
          <path d="M42 53C36 49 35 44.6 38 43.4C40 42.6 41.6 43.8 42 45.2C42.4 43.8 44 42.6 46 43.4C49 44.6 48 49 42 53Z" fill="url(#bx-g-heart)"/>
          <path d="M58 53C52 49 51 44.6 54 43.4C56 42.6 57.6 43.8 58 45.2C58.4 43.8 60 42.6 62 43.4C65 44.6 64 49 58 53Z" fill="url(#bx-g-heart)"/>
          <path d="M47.6 46Q50 44.6 52.4 46M37.6 45L31 43M62.4 45L69 43" fill="none"/></g>
        <path d="M39.4 45.6L41 45M55.4 45.6L57 45" stroke="#fff" stroke-width="1.3"/>
        <path d="M42.5 56H57.5Q56 63 50 63Q44 63 42.5 56Z" fill="#fff" stroke-width="1.9"/><path d="M43.6 58.3H56.4M50 56V62.6" stroke-width="1.1"/>`),

    // 1000개 · brain goat — 흑백 배경, 각진 턱 + 여유로운 미소
    brain_goat: () => `<defs>${clip("chad")}<radialGradient id="bx-g-chad" cx="40%" cy="35%" r="75%"><stop offset="0" stop-color="#f2f2f2"/><stop offset=".6" stop-color="#9a9a9a"/><stop offset="1" stop-color="#3b3b3b"/></radialGradient></defs>` +
      inCircle("chad", `<rect width="100" height="112" fill="url(#bx-g-chad)"/><path d="M0 0H100L60 112H0Z" fill="#fff" opacity=".08"/>`) +
      brain(`<path d="M38 44L47 45M53.5 43.2Q58 40.6 63 43.4" fill="none" stroke-width="3"/>
        <path d="M39.5 48.6Q43 46.6 46.5 48.6" fill="none" stroke-width="2"/><path d="M53.5 48.6Q57 46.6 60.5 48.6" fill="none" stroke-width="2"/>
        <g stroke="none" fill="${BRAIN.line}"><circle cx="44" cy="49.4" r="1.6"/><circle cx="58" cy="49.4" r="1.6"/></g>
        <path d="M43 59.5Q51 63 58 57.5" fill="none" stroke-width="2.2"/><path d="M56.6 56.4L58.6 58.2" stroke-width="1.8"/>`,
        { jaw: `<path d="M30 52L32 67Q35 73 50 74Q65 73 68 67L70 52Z" fill="${BRAIN.fill}"/><g fill="#9b2a66" stroke="none" opacity=".35">${[[39, 67], [43, 69.5], [47, 70.6], [53, 70.6], [57, 69.5], [61, 67], [45, 67.4], [55, 67.4], [50, 68.4]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r=".7"/>`).join("")}</g><path d="M48.6 71.2Q50 69.6 51.4 71.2" fill="none" stroke-width="1.4"/>` }),

    // 복귀 · 일광욕 — 물 위에 옆으로 누운 복치 (사망이 아니라 휴면)
    sunbath: () => `<defs>${clip("sun")}<linearGradient id="bx-g-sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#bfe6ff"/><stop offset=".5" stop-color="#5aa6e8"/><stop offset="1" stop-color="#1f5fa8"/></linearGradient></defs>` +
      inCircle("sun", `<rect width="100" height="112" fill="url(#bx-g-sea)"/>
        <circle cx="72" cy="26" r="7" fill="#ffe27a"/><circle cx="72" cy="26" r="11" fill="#ffe27a" opacity=".35"/>
        <g transform="translate(48 52) rotate(-90) scale(.3) translate(-104 -123)">${BOKCHI_BODY(BOKCHI_FACE.sleep)}</g>
        <path d="M10 63Q18 59 26 63T42 63T58 63T74 63T90 63V112H10Z" fill="#2b72c4" opacity=".8"/>
        <path d="M16 63Q22 60 28 63M40 64Q46 61 52 64M66 63Q72 60 78 63" fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round" opacity=".85"/>
        <path d="M20 70Q26 68 32 70M58 72Q64 70 70 72" fill="none" stroke="#fff" stroke-width="1.2" stroke-linecap="round" opacity=".5"/>`) +
      `<text x="64" y="44" font-size="6" font-weight="900" fill="#fff" style="font-family:var(--font, sans-serif)">z</text><text x="69" y="39" font-size="4.5" font-weight="900" fill="#fff" opacity=".8" style="font-family:var(--font, sans-serif)">z</text>`,

    // 상점 1 · 선글라스 오티 (1안: 선글라스를 치켜올림 / 2안: 팔짱)
    shop_oti: () => `<defs>${clip("oti1")}</defs>` + inCircle("oti1", OTI_BG + `<g transform="translate(50 55) scale(.3) translate(-100 -118)">${OTI_COOL("adjust")}</g>`),
    shop_oti_crossed: () => `<defs>${clip("oti2")}</defs>` + inCircle("oti2", OTI_BG + `<g transform="translate(50 55) scale(.3) translate(-100 -118)">${OTI_COOL("crossed")}</g>`),

    // 상점 2 · 이걸 도대체 왜 사? — 잔뜩 성난 눈썹의 복치, 눈 · 입에서 빛이 뿜어져 나옴 + 음표, 금빛 배경
    shop_bokchi: () => `<defs>${clip("bok2")}<radialGradient id="bx-g-gold" cx="45%" cy="45%" r="65%"><stop offset="0" stop-color="#fff2b8"/><stop offset=".55" stop-color="#f0b23c"/><stop offset="1" stop-color="#9a4f12"/></radialGradient></defs>` +
      inCircle("bok2", `<rect width="100" height="112" fill="url(#bx-g-gold)"/>${rays(46, 48, 14, "rgba(255,255,255,.18)", "rgba(255,255,255,0)")}` +
        star(78, 58, 2.4) + star(24, 70, 2) + star(30, 22, 1.8) +
        `<g transform="translate(52 56) scale(.29) translate(-104 -123)">${BOKCHI_BODY(BOKCHI_FACE.fierce, BEAMS)}</g>`) +
      `<g fill="#5a2a06" stroke="none"><path d="M22 30V21L30 19V28" fill="none" stroke="#5a2a06" stroke-width="1.6"/><ellipse cx="20.6" cy="30.4" rx="2.4" ry="1.8"/><ellipse cx="28.6" cy="28.4" rx="2.4" ry="1.8"/>
        <path d="M74 36V27" fill="none" stroke="#5a2a06" stroke-width="1.6"/><path d="M74 27Q78 28 78 32" fill="none" stroke="#5a2a06" stroke-width="1.6"/><ellipse cx="72.6" cy="36.4" rx="2.4" ry="1.8"/></g>`,
  };

  // ── 메이트 그림 (img/avatars 와 같은 선 · 색) ──
  const OTI = { body: "#fffdf8", line: "#5a3e36", blush: "#f2b8c2" };
  const OTI_BG = `<rect width="100" height="112" fill="#f4c9df"/><g fill="#e7a9c9">${[[18, 22], [30, 30], [70, 20], [80, 34], [22, 66], [76, 70], [64, 28], [34, 74]].map(([x, y]) => `<rect x="${x}" y="${y}" width="4" height="4"/>`).join("")}</g><rect y="78" width="100" height="34" fill="#9ad8a8"/><g fill="#7cc28d">${[16, 28, 40, 52, 64, 76].map((x) => `<rect x="${x}" y="78" width="4" height="3"/>`).join("")}</g>`;
  function OTI_COOL(pose) {
    const L = OTI.line;
    const arms = pose === "crossed"
      ? `<ellipse cx="86" cy="158" rx="26" ry="10" transform="rotate(-14 86 158)" fill="${OTI.body}"/><ellipse cx="114" cy="158" rx="26" ry="10" transform="rotate(14 114 158)" fill="${OTI.body}"/><path d="M98 152Q104 158 98 164" fill="none" stroke-width="3"/>`
      : `<ellipse cx="70" cy="158" rx="9" ry="8" fill="${OTI.body}"/><ellipse cx="148" cy="104" rx="9" ry="10" fill="${OTI.body}"/><path d="M144 98L152 96M144 104L152 103" fill="none" stroke-width="2.5"/>`;
    const glint = pose === "crossed" ? "" : `<path d="M162 82L166 90L174 92L166 94L162 102L158 94L150 92L158 90Z" fill="#fff" stroke-width="2.5"/>`;
    return `<g stroke="${L}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">
      <path d="M100 42C100 34 100 28 101 20" fill="none"/>
      <path d="M101 24C90 12 78 16 76 22C86 28 96 28 101 24Z" fill="#9fdcb0"/>
      <path d="M101 22C110 8 124 10 126 16C118 24 108 26 101 22Z" fill="#9fdcb0"/>
      <ellipse cx="76" cy="190" rx="15" ry="9" fill="${OTI.body}"/><ellipse cx="124" cy="190" rx="15" ry="9" fill="${OTI.body}"/>
      <path d="M100 40C150 40 174 82 174 130C174 170 146 192 100 192C54 192 26 170 26 130C26 82 50 40 100 40Z" fill="${OTI.body}"/>
      <ellipse cx="60" cy="126" rx="12" ry="7" fill="${OTI.blush}" stroke="none" opacity=".85"/><ellipse cx="140" cy="126" rx="12" ry="7" fill="${OTI.blush}" stroke="none" opacity=".85"/>
      <g stroke="#1d1d24" stroke-width="5"><path d="M58 96H96Q98 96 97 100L94 112Q92 118 86 118H68Q62 118 61 112L58 100Q57 96 58 96Z" fill="#1d1d24"/>
        <path d="M104 96H142Q144 96 143 100L140 112Q138 118 132 118H114Q108 118 107 112L104 100Q103 96 104 96Z" fill="#1d1d24"/>
        <path d="M96 100Q100 96 104 100M58 99L44 94M142 99L156 94" fill="none"/></g>
      <path d="M66 102L74 99M112 102L120 99" stroke="#fff" stroke-width="3.5" opacity=".9"/>
      <path d="M88 134Q102 142 114 128" fill="none" stroke-width="4"/>
      ${arms}${glint}
    </g>`;
  }

  const BOK = { body: "#f3d98a", fin: "#e6c56c", line: "#3e4a5e", blush: "#f2b0b8" };
  const BOKCHI_FACE = {
    // 눈 감고 편안
    sleep: `<path d="M77 116Q85 122 93 116M121 116Q129 122 137 116" fill="none" stroke-width="3.5"/><path d="M98 150Q107 156 116 150" fill="none" stroke-width="3.5"/>`,
    // 잔뜩 성난 눈썹 + 빛나는 눈 + 의기양양한 입 (눈 · 입에서 빛이 뿜어져 나옴은 BEAMS, 안경 위에 그림)
    fierce: `<g stroke="none" fill="#fffbe0"><ellipse cx="85" cy="114" rx="9" ry="9"/><ellipse cx="129" cy="114" rx="9" ry="9"/></g>
      <g stroke="none" fill="#ffe45c"><circle cx="88" cy="115" r="4.5"/><circle cx="126" cy="115" r="4.5"/></g>
      <path d="M62 84L102 102M152 84L112 102" stroke="#1d1d24" stroke-width="11" stroke-linecap="round"/>
      <path d="M84 146Q108 172 134 144Q110 154 84 146Z" fill="#ffe45c" stroke-width="3.5"/><path d="M94 150Q108 160 124 149" fill="none" stroke="#fff" stroke-width="3" opacity=".9"/>`,
  };
  /** 눈 · 입에서 뿜어져 나오는 빛 (200 좌표, 안경 위) */
  function beam(x, y, a0, a1, len = 130) {
    const p = (a) => `${(x + len * Math.cos(a * Math.PI / 180)).toFixed(1)} ${(y + len * Math.sin(a * Math.PI / 180)).toFixed(1)}`;
    const m = (a0 + a1) / 2, h = (a1 - a0) / 4;
    return `<path d="M${x} ${y}L${p(a0)}L${p(a1)}Z" fill="#fff3a0" opacity=".55"/><path d="M${x} ${y}L${p(m - h)}L${p(m + h)}Z" fill="#fffdf0" opacity=".85"/>`;
  }
  const BEAMS = `<g stroke="none">${beam(85, 114, 188, 222)}${beam(129, 114, -42, -8)}${beam(109, 154, 62, 118)}</g>
    <g stroke="none" fill="#fffdf0"><circle cx="85" cy="114" r="12" opacity=".55"/><circle cx="129" cy="114" r="12" opacity=".55"/><ellipse cx="109" cy="152" rx="16" ry="8" opacity=".5"/></g>`;
  function BOKCHI_BODY(face, over = "") {
    return `<g stroke="${BOK.line}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">
      <path d="M84 64Q96 46 116 26Q118 46 130 64Z" fill="${BOK.fin}"/><path d="M98 60L112 36M108 62L116 40M118 62L118 44" fill="none" stroke-width="2" opacity=".45"/>
      <path d="M100 186C98 200 108 206 122 202C116 196 116 190 116 184Z" fill="${BOK.fin}"/>
      <path d="M100 56C142 56 170 88 170 124C170 160 142 190 100 190C68 190 44 168 38 140C34 120 40 94 58 76C70 64 84 56 100 56Z" fill="${BOK.body}"/>
      <path d="M42 96Q26 104 32 118Q22 130 34 144Q26 154 40 160" fill="none" stroke-width="3.5"/>
      <path d="M54 92C58 80 66 72 76 66" fill="none" stroke="#fff" stroke-width="5" opacity=".75"/>
      <ellipse cx="156" cy="138" rx="9" ry="14" transform="rotate(-24 156 138)" fill="${BOK.fin}" stroke-width="3.5"/>
      <ellipse cx="62" cy="140" rx="11" ry="6" fill="${BOK.blush}" stroke="none" opacity=".85"/><ellipse cx="152" cy="140" rx="11" ry="6" fill="${BOK.blush}" stroke="none" opacity=".85"/>
      ${face}
      <g stroke="#1d1d24" stroke-width="5.8"><rect x="66" y="96" width="38" height="31" rx="11" fill="rgba(255,255,255,.22)"/><rect x="110" y="96" width="38" height="31" rx="11" fill="rgba(255,255,255,.22)"/><path d="M104 106Q107 101 110 106M66 104L52 99M148 104L162 99" fill="none"/></g>
      <path d="M73 102L80 99M117 102L124 99" fill="none" stroke="#fff" stroke-width="3" opacity=".8"/>
      ${over}
    </g>`;
  }

  // 이름 · 설명 · 색 [테두리, 안쪽, 글자·선]. 조건은 아직 연결 전
  const EXTRA_TIERS = [
    { group: "번들 해결", need: 10, id: "brain_wake", name: "brain wake", desc: "이제 일어났을 뿐인데 개운해요.", c: ["#3bb37a", "#fff4d6", "#8a5d08"], glyph: "brain_wake" },
    { group: "번들 해결", need: 50, id: "brain_walk", name: "brain walk", desc: "스스로 생각하는 걸음마를 뗐어요.", c: ["#4363c8", "#e2ecff", "#1f4aa8"], glyph: "brain_walk" },
    { group: "번들 해결", need: 100, id: "brain_run", name: "brain run", desc: "이제 혼자서도 달릴 수 있어요.", c: ["#4363c8", "#e3f6ff", "#155d86"], glyph: "brain_run" },
    { group: "번들 해결", need: 250, id: "brain_spark", name: "brain spark", desc: "생각이 폭발하고 있어요!", c: ["#8a63d2", "#dffbff", "#0b6f7d"], glyph: "brain_spark", rare: true },
    { group: "번들 해결", need: 500, id: "brain_fresh", name: "brain fresh", desc: "갓 딴 새싹처럼 상쾌한 뇌예요.", c: ["#8a63d2", "#ffe6fa", "#8f1f80"], glyph: "brain_fresh", rare: true },
    { group: "번들 해결", need: 1000, id: "brain_goat", name: "brain goat", desc: "번들 1000개. 더 설명이 필요한가요?", c: ["#e8a72b", "#ececec", "#1d1d24"], glyph: "brain_goat", rare: true },
    { group: "복귀", id: "sunbath", name: "일광욕", desc: "엄밀히 말하자면 이건 사망이 아니라 휴면 상태예요.", c: ["#3bb37a", "#e3efff", "#27508f"], glyph: "sunbath" },
    { group: "상점", id: "shop_oti", name: "후원자 · 선글라스", desc: "포인트 부자가 됐어요. 오늘은 제가 쏠게요!", price: 5000, c: ["#e8a72b", "#e4f7ec", "#1f6b47"], glyph: "shop_oti", rare: true },
    { group: "상점", id: "shop_oti_crossed", name: "후원자 · 팔짱", desc: "포인트 부자가 됐어요. 오늘은 제가 쏠게요!", price: 5000, c: ["#e8a72b", "#e4f7ec", "#1f6b47"], glyph: "shop_oti_crossed", rare: true },
    { group: "상점", id: "shop_bokchi", name: "상점의 전설", desc: "이 뱃지가 전설적일 만한 이유를 잘 모르겠어요.", price: 8000, c: ["#e8a72b", "#fff2d4", "#8a5a08"], glyph: "shop_bokchi", rare: true },
  ];

  const api = { GLYPH, EXTRA_TIERS };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.BadgeArtExtra = api;
})(typeof window !== "undefined" ? window : globalThis);
