#!/bin/sh
# v3-1 격리 실행기 설치 (한 번만, 인터넷 필요): Deno 바이너리 + Pyodide(npm) + 패키지 휠(numpy·sympy·mpmath·scipy, sha256 확인).
# 설치 뒤에는 네트워크 없이 돈다. 없으면 검산 없이 지금처럼 동작한다 (sandbox.available() == False).
set -e
cd "$(dirname "$0")"
DENO_VERSION=v2.9.8          # 2026-10-21
PYODIDE_VERSION=314.0.7      # 2026-09-14 (Python 3.14)
case "$(uname -m)" in
  x86_64|amd64) ARCH=x86_64 ;;
  aarch64|arm64) ARCH=aarch64 ;;
  *) echo "지원하지 않는 CPU: $(uname -m)"; exit 1 ;;
esac
mkdir -p bin
if [ ! -x bin/deno ]; then
  TMP=$(mktemp -d)
  curl -fsSL -o "$TMP/deno.zip" "https://dl.deno.land/release/$DENO_VERSION/deno-$ARCH-unknown-linux-gnu.zip"
  python3 -c "import zipfile, sys; zipfile.ZipFile(sys.argv[1]).extractall('bin')" "$TMP/deno.zip"
  rm -rf "$TMP"
  chmod +x bin/deno
fi
bin/deno --version | head -1
npm install --no-audit --no-fund "pyodide@$PYODIDE_VERSION" >/dev/null
python3 - "$PYODIDE_VERSION" <<'PY'
import hashlib, json, sys, urllib.request
from pathlib import Path
ver = sys.argv[1]
d = Path("node_modules/pyodide")
lock = json.loads((d / "pyodide-lock.json").read_text())["packages"]
need, todo = set(), ["numpy", "sympy", "mpmath", "scipy"]
while todo:
    n = todo.pop()
    if n not in need:
        need.add(n)
        todo += lock[n].get("depends", [])
for n in sorted(need):
    f = d / lock[n]["file_name"]
    if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != lock[n]["sha256"]:
        url = f"https://cdn.jsdelivr.net/pyodide/v{ver}/full/{lock[n]['file_name']}"
        f.write_bytes(urllib.request.urlopen(url, timeout=120).read())
    ok = hashlib.sha256(f.read_bytes()).hexdigest() == lock[n]["sha256"]
    print(f"{n:8s} {'ok' if ok else 'SHA256 MISMATCH'}")
    if not ok:
        sys.exit(1)
PY
printf '%s' '{"code":"import json\njson.dumps({\"ok\": 1 + 1})"}' | bin/deno run --no-prompt --allow-read=node_modules/pyodide runner.mjs; echo
