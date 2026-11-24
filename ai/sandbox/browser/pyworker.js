// v3-1 학생용 Python 실행: 학생 브라우저의 Web Worker 안 Pyodide (서버에서 학생 코드를 실행하지 않음).
// 메시지 {code, stdin} → {ok, out, error, ms}. 시간 제한은 부르는 쪽이 worker.terminate()로.
import { loadPyodide } from "/pyodide/pyodide.mjs";   // 이 Pyodide는 모듈 Worker만 지원
let py = null;
self.onmessage = async (e) => {
  const t0 = performance.now();
  const { code, stdin } = e.data;
  let out = "";
  const add = (s) => { if (out.length < 64 * 1024) out += s + "\n"; };
  try {
    if (!py) py = await loadPyodide({ indexURL: "/pyodide/" });
    py.setStdout({ batched: add });
    py.setStderr({ batched: add });
    const lines = (stdin || "").split("\n");
    py.setStdin({ stdin: () => (lines.length ? lines.shift() : null) });
    await py.loadPackagesFromImports(code, { messageCallback: () => {}, errorCallback: add });
    const ns = py.globals.get("dict")();   // 실행마다 새 이름공간 (파일을 직접 실행한 것처럼 __name__ = "__main__")
    ns.set("__name__", "__main__");
    const r = await py.runPythonAsync(code, { globals: ns });
    if (r !== undefined && r !== null && String(r) !== "None") add(String(r));
    self.postMessage({ ok: true, out, ms: Math.round(performance.now() - t0) });
  } catch (err) {
    // 학생 코드(<exec>) 쪽 줄부터만 보여 줌 (Pyodide 내부 줄 빼기)
    const all = String((err && err.message) || err).split("\n");
    const k = all.findIndex((l) => l.includes('File "<exec>"'));
    const msg = (k >= 0 ? all.slice(k) : all.slice(-3)).filter((l) => !/^\s*[~^]+\s*$/.test(l)).slice(-8).join("\n");
    self.postMessage({ ok: false, out, error: msg, ms: Math.round(performance.now() - t0) });
  }
};
