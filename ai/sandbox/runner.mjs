// v3-1 격리 실행기: Deno + Pyodide. 표준 입력 JSON {code, packages} → 표준 출력 JSON {ok, stdout, result, error, ms}.
// 권한: 백엔드가 `deno run --no-prompt --allow-read=<pyodide 폴더>`로만 띄운다 (네트워크·쓰기·환경 변수·하위 프로세스 없음).
// 시간·메모리 상한과 강제 종료는 부모(백엔드)가 한다. 여기서는 Python 쪽 우회 길(js·pyodide 모듈)을 끊는다.
import { loadPyodide } from "./node_modules/pyodide/pyodide.mjs";

const INDEX = new URL("./node_modules/pyodide/", import.meta.url).pathname;
const MAX_OUT = 64 * 1024;
const t0 = performance.now();

async function readStdin() {
  const chunks = [];
  for await (const c of Deno.stdin.readable) chunks.push(c);
  const all = new Uint8Array(chunks.reduce((n, c) => n + c.length, 0));
  let o = 0;
  for (const c of chunks) { all.set(c, o); o += c.length; }
  return JSON.parse(new TextDecoder().decode(all));
}

function emit(obj) {
  obj.ms = Math.round(performance.now() - t0);
  const s = JSON.stringify(obj);
  Deno.stdout.writeSync(new TextEncoder().encode(s.length > MAX_OUT * 2 ? JSON.stringify({ ok: false, error: "output too large", ms: obj.ms }) : s));
}

let out = "";
const push = (s) => { if (out.length < MAX_OUT) out += s + "\n"; };

const req = await readStdin();
try {
  const py = await loadPyodide({ indexURL: INDEX, stdout: push, stderr: push, packages: [] });
  const allowed = ["numpy", "sympy", "mpmath", "scipy"];
  const pk = (req.packages || []).filter((p) => allowed.includes(p));
  if (pk.length) await py.loadPackage(pk, { messageCallback: () => {}, errorCallback: push });
  // Python에서 호스트(JS)로 가는 길을 끊는다: js·pyodide_js·pyodide.ffi·micropip
  py.runPython(`
def _install():
    import sys, builtins
    for m in ("js", "pyodide_js", "pyodide.ffi", "pyodide.http", "micropip", "_pyodide_core", "pyodide_http"):
        sys.modules[m] = None
    real = builtins.__import__
    blocked = ("js", "pyodide_js", "pyodide", "micropip", "_pyodide_core", "pyodide_http")
    def guard(name, *a, **k):
        if name.split(".")[0] in blocked:
            raise ImportError("blocked: " + name)
        return real(name, *a, **k)
    builtins.__import__ = guard
    import os
    os.environ.clear()   # Pyodide가 넣는 '_'(실행기 경로) 등 호스트 정보를 지움
    os.environ.update({"HOME": "/home/pyodide", "LANG": "C.UTF-8", "PATH": "/"})
_install()
del _install
`);
  // 사용자 코드는 새 이름공간에서 (실행기 내부 이름에 닿지 않게)
  const ns = py.globals.get("dict")();
  // 검산 코드가 import 없이 json·math를 쓰는 일이 잦아 미리 넣어 둠 (둘 다 허용 목록 모듈)
  ns.set("json", py.pyimport("json"));
  ns.set("math", py.pyimport("math"));
  Deno.stderr.writeSync(new TextEncoder().encode("READY\n"));   // 부모가 여기서부터 사용자 코드 시간을 잼
  const r = await py.runPythonAsync(req.code, { globals: ns });
  let result = null;
  if (r !== undefined && r !== null) {
    try { result = JSON.parse(String(r)); } catch { result = String(r).slice(0, 2000); }
  }
  emit({ ok: true, stdout: out, result });
} catch (e) {
  emit({ ok: false, stdout: out, error: String(e && e.message || e).split("\n").slice(-6).join("\n").slice(0, 2000) });
}
