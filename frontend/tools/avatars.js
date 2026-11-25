// 학습 메이트 프로필 이미지 만들기: 액세서리 없는 기본 그림(기본 표정)을 얼굴 쪽으로 잘라 살짝 데포르메(가로로 퍼지고 낮게)한 둥근 아바타.
//   (frontend에서) python3 -m http.server 8090 --bind 127.0.0.1  을 띄운 뒤
//   node tools/avatars.js                 → img/avatars/<key>.svg (앱·상점용)
//   OUT_DOC=<폴더> node tools/avatars.js  → 발표용 파일도 그 폴더에
// → OTP_Mockup2/프로필 이미지/<이름>.svg(둥근), <이름>_사각.svg, <이름>_512.png, <이름>_1024.png(정사각형, 발표 자료용)
// 캐릭터 그림 범위(getBBox)의 중심을 원 중심에 맞춘다
const { spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const ROOT = path.resolve(__dirname, "..");
const OUT_APP = path.join(ROOT, "img", "avatars");
const OUT_DOC = process.env.OUT_DOC || null;   // 발표용 SVG·PNG (없으면 만들지 않음)
const CH = process.env.CHROME || os.homedir() + "/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell";
const BASE = process.env.BASE || "http://127.0.0.1:8090";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// 잘라 낼 영역 [x, y, 한 변] (그림 좌표 200×210), 배경색 [안쪽, 바깥, 테두리]
const SPEC = {
  oti: { name: "오티", crop: [10, 4, 180], bg: ["#f3fbf4", "#cfeedd", "#9fd6b4"] },
  silpi: { name: "실피", crop: [12, 34, 176], bg: ["#fff4f7", "#fbd3e0", "#f2a9c1"] },
  popo: { name: "포포", crop: [14, 22, 176], bg: ["#fdf6ec", "#f2dcc0", "#ddb98c"] },
  bokchi: { name: "복치", crop: [8, 4, 196], bg: ["#f3f8ff", "#d2e3fb", "#a3c3ee"] },
};

(async () => {
  fs.mkdirSync(OUT_APP, { recursive: true });
  if (OUT_DOC) fs.mkdirSync(OUT_DOC, { recursive: true });
  const port = 9600 + Math.floor(Math.random() * 300);
  const chrome = spawn(CH, ["--no-sandbox", "--hide-scrollbars", `--remote-debugging-port=${port}`, `--user-data-dir=${os.tmpdir()}/otp-avatars-${port}`, "about:blank"], { stdio: "ignore" });
  let t;
  for (let i = 0; i < 40; i++) { try { t = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch { await sleep(250); } }
  const ws = new WebSocket(t.find((x) => x.type === "page").webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 0; const pend = new Map();
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (pend.has(d.id)) { pend.get(d.id)(d); pend.delete(d.id); } };
  const send = (method, params = {}) => new Promise((r) => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  const ev = async (e) => (await send("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true })).result.result.value;
  await send("Page.navigate", { url: BASE + "/mates.html" });
  await sleep(2000);

  for (const [mid, sp] of Object.entries(SPEC)) {
    // 캐릭터가 실제로 그려진 범위(getBBox)를 재서 그 중심을 원 중심(256, 256)에 맞춘다. 확대 비율은 crop 한 변으로
    const got = JSON.parse(await ev(`(() => {
      const host = document.createElement("div"); document.body.append(host);
      Pet.mount(host, { mate: ${JSON.stringify(mid)}, level: 3, accessories: {} });
      const svg = host.querySelector("svg");
      svg.querySelectorAll(".face:not(.face--idle), .pet__dots, .pet__bloom, .acc, .pet__shadow").forEach((e) => e.remove());
      host.querySelectorAll(".pet__body-wrap, .pet__sprout").forEach((e) => (e.style.animation = "none"));
      const bb = svg.querySelector(".pet__body-wrap").getBBox();
      const cs = getComputedStyle(host);
      let s = new XMLSerializer().serializeToString(svg);
      s = s.replace(/var\\((--[\\w-]+)\\)/g, (_, v) => ((host.style.getPropertyValue(v) || cs.getPropertyValue(v)).trim() || "#000").replace(/"/g, "'"));
      host.remove();
      return JSON.stringify({ inner: s.replace(/^<svg[^>]*>/, "").replace(/<\\/svg>$/, ""), bb: { x: bb.x, y: bb.y, w: bb.width, h: bb.height } });
    })()`));
    const inner = got.inner, bb = got.bb;
    const cx = bb.x + bb.w / 2, cy = bb.y + bb.h / 2;
    const [x0, y0, w] = sp.crop;
    const k = 414 / w;   // 중심을 맞추면 위아래가 원에 닿아서 10% 작게
    // 예전 배치에서 캐릭터 중심이 원 중심에서 얼마나 벗어났었는지 (보고용)
    const oldX = 256 + 1.07 * (26 + (cx - x0) * k - 256), oldY = 280 + 0.95 * (30 + (cy - y0) * k - 256);
    const place = `<g transform="translate(256 256) scale(1.07 .95) translate(-256 -256)">` +
      `<g transform="translate(${(256 - cx * k).toFixed(1)} ${(256 - cy * k).toFixed(1)}) scale(${k.toFixed(4)})">${inner}</g></g>`;
    const defs = `<radialGradient id="bg-${mid}" cx="50%" cy="38%" r="70%"><stop offset="0" stop-color="${sp.bg[0]}"/><stop offset="1" stop-color="${sp.bg[1]}"/></radialGradient>`;
    const dots = `<g fill="#fff" opacity=".7"><circle cx="92" cy="118" r="7"/><circle cx="420" cy="150" r="5"/><circle cx="440" cy="330" r="8"/><circle cx="70" cy="340" r="5"/></g>`;
    // 앱·상점용: 둥근 아바타
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
<defs><clipPath id="clip-${mid}"><circle cx="256" cy="256" r="246"/></clipPath>${defs}</defs>
<circle cx="256" cy="256" r="246" fill="url(#bg-${mid})"/>${dots}
<g clip-path="url(#clip-${mid})">${place}</g>
<circle cx="256" cy="256" r="246" fill="none" stroke="${sp.bg[2]}" stroke-width="10"/>
</svg>
`;
    // 발표용 PNG: 원으로 자르지 않은 정사각형 (같은 배경)
    const square = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
<defs>${defs}</defs><rect width="512" height="512" fill="url(#bg-${mid})"/>${dots}${place}
</svg>
`;
    fs.writeFileSync(path.join(OUT_APP, `${mid}.svg`), svg);
    if (OUT_DOC) fs.writeFileSync(path.join(OUT_DOC, `${sp.name}.svg`), svg);
    if (OUT_DOC) fs.writeFileSync(path.join(OUT_DOC, `${sp.name}_사각.svg`), square);
    for (const size of OUT_DOC ? [512, 1024] : []) {
      await send("Emulation.setDeviceMetricsOverride", { width: size, height: size, deviceScaleFactor: 1, mobile: false });
      // SVG 자체를 그 크기로 만들고, 이미지가 다 그려진 뒤에 찍는다 (안 기다리면 1024에 512만 그려짐)
      const sized = square.replace('width="512" height="512"', `width="${size}" height="${size}"`);
      await send("Runtime.evaluate", { expression: `document.documentElement.style.cssText = "overflow:hidden;background:transparent"; document.body.style.cssText = "margin:0;background:transparent;overflow:hidden";` });
      await send("Runtime.evaluate", { awaitPromise: true, expression: `(async () => { document.body.innerHTML = "";
        const im = new Image(); im.width = ${size}; im.height = ${size}; im.style.display = "block";
        im.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(${JSON.stringify(sized)}); document.body.append(im);
        await im.decode(); await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))); return im.naturalWidth; })()` });
      await sleep(300);
      const r = await send("Page.captureScreenshot", { format: "png", clip: { x: 0, y: 0, width: size, height: size, scale: 1 } });
      fs.writeFileSync(path.join(OUT_DOC, `${sp.name}_${size}.png`), Buffer.from(r.result.data, "base64"));
    }
    console.log(`${mid} → ${sp.name}: 그림 범위 x ${bb.x.toFixed(0)}~${(bb.x + bb.w).toFixed(0)}, y ${bb.y.toFixed(0)}~${(bb.y + bb.h).toFixed(0)} · ` +
                `예전 중심 어긋남 (가로 ${(oldX - 256).toFixed(0)}px, 세로 ${(oldY - 256).toFixed(0)}px, 512px 기준) → 0`);

    await send("Page.navigate", { url: BASE + "/mates.html" });
    await sleep(1500);
  }
  ws.close(); chrome.kill();
})();
