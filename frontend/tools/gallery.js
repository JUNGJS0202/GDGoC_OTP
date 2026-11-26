// 메이트 그림 확인용: 헤드리스 크롬으로 메이트들을 크게 한 줄로 찍는다 (CDP, node 기본 WebSocket).
//   python3 -m http.server 8090 --bind 127.0.0.1   (frontend에서) 를 띄운 뒤
//   node tools/gallery.js out.png [메이트id:표정,...] [레벨] [액세서리id,...]
//   예) node tools/gallery.js /tmp/x.png bokchi:idle,bokchi:happy,bokchi:think 3
//       node tools/gallery.js /tmp/all.png all:idle 10 cap,pixel_shades
const { spawn } = require("child_process");
const os = require("os");
const [OUT, spec = "all:idle", level = "3", acc = ""] = process.argv.slice(2);
const CH = process.env.CHROME || os.homedir() + "/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell";
const BASE = process.env.BASE || "http://127.0.0.1:8090";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const port = 9400 + Math.floor(Math.random() * 400);
  const chrome = spawn(CH, ["--no-sandbox", `--remote-debugging-port=${port}`, `--user-data-dir=${os.tmpdir()}/otp-gallery-${port}`, "about:blank"], { stdio: "ignore" });
  let t;
  for (let i = 0; i < 40; i++) { try { t = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch { await sleep(250); } }
  const ws = new WebSocket(t.find((x) => x.type === "page").webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 0; const pend = new Map(); const errors = [];
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (pend.has(d.id)) { pend.get(d.id)(d); pend.delete(d.id); }
    if (d.method === "Runtime.exceptionThrown") errors.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
  };
  const send = (method, params = {}) => new Promise((r) => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  await send("Runtime.enable");
  await send("Page.navigate", { url: BASE + "/mates.html" });
  await sleep(2000);
  const r0 = await send("Runtime.evaluate", { returnByValue: true, expression: `(() => {
    const spec = ${JSON.stringify(spec)}.split(",").flatMap((x) => { const [m, mood = "idle"] = x.split(":");
      return m === "all" ? Pet.list(true).map((p) => [p.id, mood]) : [[m, mood]]; });
    const acc = Object.fromEntries(${JSON.stringify(acc)}.split(",").filter(Boolean).map((a) => [a, a]));
    document.body.innerHTML = '<div id=row style="display:flex;gap:6px;padding:14px;background:#eaeef6;width:max-content"></div>';
    for (const [mid, mood] of spec) {
      const m = Pet.get(mid); const d = document.createElement("div"); d.style.cssText = "width:200px;text-align:center;font:14px sans-serif";
      const f = document.createElement("div"); f.style.cssText = "width:200px;height:240px"; d.append(f);
      Pet.mount(f, { mate: mid, level: ${Number(level)}, accessories: acc });
      f.querySelector("svg").style.cssText = "width:100%;height:100%;overflow:visible";
      if (mood !== "idle") { Pet.mood(f, mood); f.classList.remove("is-jumping"); }
      d.append(m.name + " · " + mood); document.getElementById("row").append(d);
    }
    return spec.length; })()` });
  const n = r0.result.result.value;
  await send("Emulation.setDeviceMetricsOverride", { width: 28 + n * 206, height: 290, deviceScaleFactor: 1, mobile: false });
  await sleep(700);
  const r = await send("Page.captureScreenshot", { format: "png" });
  require("fs").writeFileSync(OUT, Buffer.from(r.result.data, "base64"));
  if (errors.length) console.error("errors", errors);
  ws.close(); chrome.kill();
})();
