"""v3-2 폴더·압축 파일 입력: zip·tar(.gz·.bz2·.xz)를 **메모리에서만** 읽어 (상대 경로, 바이트) 목록으로 펼친다.

디스크에 풀지 않으므로 경로 이탈이 파일 시스템에 닿을 수는 없지만, 그런 항목은 이름이 이상한 원문이 되지 않게 건너뛴다.
- 건너뜀(이유를 `skipped`에): 경로 이탈·절대 경로·드라이브 문자, 링크·장치 파일, 걸러 낼 폴더(.git·node_modules …),
  바이너리, `.gitignore`에 걸린 것, 두 단계 넘게 중첩된 압축, 크기가 너무 큰 한 파일.
- 거부(IngestError): 암호 걸린 zip(`E_ARCHIVE_ENCRYPTED`), 깨진 압축(`E_ARCHIVE_INVALID`),
  압축 폭탄·크기 제한(`E_ARCHIVE_TOO_LARGE`: 항목 수, 푼 합, 압축률).
- 한국어 Windows zip: UTF-8 플래그가 없으면 이름을 CP949로 다시 읽어 본다.
폴더 업로드(브라우저 `webkitdirectory`)도 같은 거르기(`filter_entries`)를 거친다.
"""
from __future__ import annotations

import fnmatch
import io

import re
import stat
import tarfile
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from ..config import settings
from .source import IngestError

ARCHIVE_EXTS = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz")
SKIP_DIRS = {".git", ".hg", ".svn", "__pycache__", "node_modules", ".venv", "venv", "env", "build", "dist", "target",
             "__MACOSX", ".idea", ".vscode", ".ipynb_checkpoints", ".pytest_cache", ".mypy_cache", ".gradle", ".next"}
SKIP_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}
BINARY_EXTS = {".o", ".obj", ".a", ".so", ".dylib", ".dll", ".exe", ".class", ".jar", ".pyc", ".pyo", ".whl", ".bin", ".img",
               ".iso", ".dmg", ".mp3", ".mp4", ".mov", ".avi", ".wav", ".ttf", ".otf", ".woff", ".woff2", ".pt", ".pth", ".ckpt",
               ".h5", ".npy", ".npz", ".pkl", ".pickle", ".onnx", ".sqlite", ".db", ".7z", ".rar"}
# 바이너리지만 원문으로 읽는 문서 (ingest가 아는 형식)
DOC_EXTS = {".pdf", ".docx", ".pptx", ".xlsx", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".heic"}


@dataclass
class Expanded:
    items: list[tuple[str, bytes, bool]] = field(default_factory=list)    # (상대 경로, 바이트, 붙여넣기 아님)
    skipped: list[dict] = field(default_factory=list)                     # [{path, reason}]
    total_bytes: int = 0


def is_archive_name(name: str | None) -> bool:
    n = (name or "").lower()
    return any(n.endswith(e) for e in ARCHIVE_EXTS)


def _limits() -> tuple[int, int, int, float]:
    return settings.archive_max_entries, settings.archive_max_total_bytes, settings.archive_max_files, settings.archive_max_ratio


def safe_path(name: str) -> str | None:
    """압축 안 이름 → 정규화한 상대 경로, 위험하면 None (../, 절대 경로, 드라이브 문자, 빈 이름, 제어 문자)."""
    n = (name or "").replace("\\", "/")
    if not n or n.startswith("/") or re.match(r"^[A-Za-z]:", n) or any(ord(c) < 32 for c in n):
        return None
    parts = [p for p in n.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        return None
    return "/".join(parts)


def _zip_name(info: zipfile.ZipInfo) -> str:
    """UTF-8 플래그(0x800)가 없으면 zipfile은 cp437로 읽는다 → 원래 바이트로 돌려 UTF-8, 그다음 CP949로 다시 읽어 봄."""
    if info.flag_bits & 0x800:
        return info.filename
    try:
        raw = info.filename.encode("cp437")
    except UnicodeEncodeError:
        return info.filename
    for enc in ("utf-8", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return info.filename


class _GitIgnore:
    """맨 위 .gitignore의 간단한 규칙: 이름/경로 glob, 끝의 /(폴더), 앞의 /(맨 위 기준), !(다시 넣기)."""

    def __init__(self, text: str):
        self.rules: list[tuple[bool, bool, bool, str]] = []   # (negate, dir_only, anchored, pattern)
        for ln in text.splitlines():
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            neg = ln.startswith("!")
            ln = ln[1:] if neg else ln
            dir_only = ln.endswith("/")
            ln = ln.rstrip("/")
            anchored = ln.startswith("/") or "/" in ln
            self.rules.append((neg, dir_only, anchored, ln.lstrip("/")))

    def ignored(self, path: str) -> bool:
        parts = path.split("/")
        hit = False
        for neg, dir_only, anchored, pat in self.rules:
            cands = []
            for i in range(len(parts)):
                is_dir = i < len(parts) - 1
                if dir_only and not is_dir:
                    continue
                sub = "/".join(parts[: i + 1])
                cands.append(sub if anchored else parts[i])
            if any(fnmatch.fnmatchcase(c, pat) for c in cands):
                hit = not neg
        return hit


def _looks_binary(raw: bytes) -> bool:
    head = raw[:4096]
    return b"\0" in head


def _skip_reason(path: str, raw: bytes | None, size: int, ignore: _GitIgnore | None) -> str | None:
    parts = path.split("/")
    if any(p in SKIP_DIRS for p in parts[:-1]):
        return "skipped_dir"
    name = parts[-1]
    if name in SKIP_FILES or name.startswith("._"):
        return "system_file"
    if any(p.startswith(".") for p in parts):   # 숨김 파일·폴더 (.env 같은 비밀, 편집기 설정) — .gitignore는 앞에서 따로 읽음
        return "hidden"
    if ignore and ignore.ignored(path):
        return "gitignore"
    ext = PurePosixPath(name).suffix.lower()
    if ext in BINARY_EXTS:
        return "binary"
    per_file = settings.max_pdf_bytes if ext in DOC_EXTS else max(settings.max_py_bytes, settings.max_data_bytes)
    if ext == ".ipynb":
        per_file = settings.max_ipynb_bytes
    if size > per_file:
        return "too_large"
    if raw is not None and ext not in DOC_EXTS and _looks_binary(raw):
        return "binary"
    return None


def filter_entries(entries: list[tuple[str, bytes]], out: Expanded | None = None, *, depth: int = 0) -> Expanded:
    """(경로, 바이트) 목록 거르기 (폴더 업로드·압축 공통). 압축 파일은 한 단계까지 펼침."""
    max_entries, max_total, max_files, _ = _limits()
    out = out or Expanded()
    gi = next((raw for p, raw in entries if p.split("/")[-1] == ".gitignore" and p.count("/") <= 1), None)
    ignore = _GitIgnore(gi.decode("utf-8", "replace")) if gi else None
    for path, raw in entries:
        sp = safe_path(path)
        if sp is None:
            out.skipped.append({"path": path[:200], "reason": "unsafe_path"})
            continue
        if sp.split("/")[-1] == ".gitignore":
            continue
        if is_archive_name(sp):
            if depth >= 1:
                out.skipped.append({"path": sp, "reason": "nested_archive"})
                continue
            inner = expand_archive(sp, raw, depth=depth + 1)
            pre = sp.rsplit(".", 2 if sp.lower().endswith((".tar.gz", ".tar.bz2", ".tar.xz")) else 1)[0]
            out.items += [(f"{pre}/{p}", b, f) for p, b, f in inner.items]
            out.skipped += [{"path": f"{pre}/{s['path']}", "reason": s["reason"]} for s in inner.skipped]
            out.total_bytes += inner.total_bytes
            continue
        why = _skip_reason(sp, raw, len(raw), ignore)
        if why:
            out.skipped.append({"path": sp, "reason": why})
            continue
        out.items.append((sp, raw, False))
        out.total_bytes += len(raw)
        if out.total_bytes > max_total:
            raise IngestError("E_ARCHIVE_TOO_LARGE", f"푼 파일 크기 합이 {max_total // (1024 * 1024)}MB를 넘습니다.")
        if len(out.items) > max_files:
            raise IngestError("E_ARCHIVE_TOO_LARGE", f"파일이 {max_files}개를 넘습니다(걸러 낸 뒤). 과제에 필요한 폴더만 올려 주세요.")
    if len(entries) > max_entries:
        raise IngestError("E_ARCHIVE_TOO_LARGE", f"항목이 {max_entries:,}개를 넘습니다.")
    return out


def _read_limited(f, limit: int) -> bytes:
    """선언된 크기를 믿지 않고 실제로 읽으면서 자른다 (헤더를 속인 폭탄)."""
    buf = f.read(limit + 1)
    if len(buf) > limit:
        raise IngestError("E_ARCHIVE_TOO_LARGE", "압축 안의 파일 하나가 너무 큽니다.")
    return buf


def expand_archive(name: str, raw: bytes, *, depth: int = 0) -> Expanded:
    """압축 파일 하나 → 거른 (경로, 바이트) 목록. 이름 확장자로 zip/tar를 가린다(확장자와 내용이 다르면 E_ARCHIVE_INVALID)."""
    max_entries, max_total, _, max_ratio = _limits()
    entries: list[tuple[str, bytes]] = []
    pre_skipped: list[dict] = []
    n = name.lower()
    total = 0
    try:
        if n.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                infos = zf.infolist()
                if len(infos) > max_entries:
                    raise IngestError("E_ARCHIVE_TOO_LARGE", f"항목이 {max_entries:,}개를 넘습니다.")
                declared = sum(i.file_size for i in infos)
                if declared > max_total or (declared > 10 * 1024 * 1024 and declared > max_ratio * max(len(raw), 1)):
                    raise IngestError("E_ARCHIVE_TOO_LARGE", "압축을 풀면 너무 커집니다(압축 폭탄 의심).")
                for info in infos:
                    if info.is_dir():
                        continue
                    if info.flag_bits & 0x1:
                        raise IngestError("E_ARCHIVE_ENCRYPTED", "암호가 걸린 zip은 읽을 수 없어요. 암호 없이 다시 압축해 주세요.")
                    path = _zip_name(info)
                    ftype = stat.S_IFMT((info.external_attr >> 16) & 0xFFFF)   # 유닉스에서 만든 zip만 형식 비트가 있음
                    if ftype and ftype not in (stat.S_IFREG, stat.S_IFDIR):
                        pre_skipped.append({"path": path[:200], "reason": "link_or_device"})
                        continue
                    sp = safe_path(path)
                    if sp is None:
                        pre_skipped.append({"path": path[:200], "reason": "unsafe_path"})
                        continue
                    if any(p in SKIP_DIRS for p in sp.split("/")[:-1]):   # 읽기 전에 거름 (.git 안 수천 개)
                        pre_skipped.append({"path": sp, "reason": "skipped_dir"})
                        continue
                    with zf.open(info) as f:
                        data = _read_limited(f, max_total - total)
                    total += len(data)
                    entries.append((sp, data))
        elif n.endswith(ARCHIVE_EXTS):
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as tf:
                count = 0
                for m in tf:
                    count += 1
                    if count > max_entries:
                        raise IngestError("E_ARCHIVE_TOO_LARGE", f"항목이 {max_entries:,}개를 넘습니다.")
                    if m.isdir():
                        continue
                    if not m.isfile():   # 심볼릭·하드 링크, 장치, FIFO
                        pre_skipped.append({"path": m.name[:200], "reason": "link_or_device"})
                        continue
                    sp = safe_path(m.name)
                    if sp is None:
                        pre_skipped.append({"path": m.name[:200], "reason": "unsafe_path"})
                        continue
                    if any(p in SKIP_DIRS for p in sp.split("/")[:-1]):
                        pre_skipped.append({"path": sp, "reason": "skipped_dir"})
                        continue
                    if total + m.size > max_total:
                        raise IngestError("E_ARCHIVE_TOO_LARGE", f"푼 파일 크기 합이 {max_total // (1024 * 1024)}MB를 넘습니다.")
                    f = tf.extractfile(m)
                    data = _read_limited(f, max_total - total) if f else b""
                    total += len(data)
                    entries.append((sp, data))
                if total > 10 * 1024 * 1024 and total > max_ratio * max(len(raw), 1):
                    raise IngestError("E_ARCHIVE_TOO_LARGE", "압축을 풀면 너무 커집니다(압축 폭탄 의심).")
        else:
            raise IngestError("E_ARCHIVE_INVALID", "압축 형식을 알 수 없어요 (.zip .tar .tar.gz .tgz .tar.bz2 .tar.xz).")
    except IngestError:
        raise
    except (zipfile.BadZipFile, tarfile.TarError, EOFError, OSError, ValueError, NotImplementedError, RuntimeError) as e:
        if "encrypt" in str(e).lower() or "password" in str(e).lower():
            raise IngestError("E_ARCHIVE_ENCRYPTED", "암호가 걸린 압축은 읽을 수 없어요.") from e
        raise IngestError("E_ARCHIVE_INVALID", f"압축 파일을 읽을 수 없어요 ({type(e).__name__}).") from e
    out = Expanded(skipped=pre_skipped)
    return filter_entries(entries, out, depth=depth)


IMAGE_EXTS_ = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def expand_inputs(items: list[tuple[str | None, bytes, bool]]) -> tuple[list[tuple[str | None, bytes, bool]], list[dict], bool]:
    """업로드 항목 → (펼친 항목, 건너뛴 목록, 펼쳤는지). 압축 파일은 풀고, 경로가 있는 항목(폴더 업로드)은 같은 거르기를 거친다.
    경로 없는 낱개 파일은 순서·이름 그대로 둔다 (파일 1~5개 기존 입력의 요청이 바뀌지 않게).
    펼친 항목 안 사진은 settings.max_photos장까지 (받아쓰기 비용), 나머지는 건너뜀."""
    plain: list[tuple[str | None, bytes, bool]] = []
    folder: list[tuple[str, bytes]] = []
    out = Expanded()
    expanded = False
    for name, raw, pasted in items:
        if raw is None:
            continue
        if name and is_archive_name(name):
            if len(raw) > settings.archive_max_bytes:
                raise IngestError("E_ARCHIVE_TOO_LARGE", f"압축 파일이 {settings.archive_max_bytes // (1024 * 1024)}MB를 넘습니다.")
            e = expand_archive(name, raw)
            out.items += e.items
            out.skipped += e.skipped
            out.total_bytes += e.total_bytes
            expanded = True
        elif name and ("/" in name or "\\" in name):
            folder.append((name, raw))
        else:
            plain.append((name, raw, pasted))
    if folder:
        filter_entries(folder, out)
        expanded = True
    if not expanded:
        return plain, [], False
    if out.total_bytes > settings.archive_max_total_bytes:
        raise IngestError("E_ARCHIVE_TOO_LARGE", f"푼 파일 크기 합이 {settings.archive_max_total_bytes // (1024 * 1024)}MB를 넘습니다.")
    seen: set[str] = set()
    entries, n_img = [], 0
    for p, b, f in sorted(out.items, key=lambda x: _path_key(x[0])):
        if p in seen:
            out.skipped.append({"path": p, "reason": "duplicate"})
            continue
        seen.add(p)
        if PurePosixPath(p).suffix.lower() in IMAGE_EXTS_:
            n_img += 1
            if n_img > settings.max_photos:
                out.skipped.append({"path": p, "reason": "too_many_images"})
                continue
        entries.append((p, b, f))
    if len(plain) + len(entries) > settings.archive_max_files:
        raise IngestError("E_ARCHIVE_TOO_LARGE", f"파일이 {settings.archive_max_files}개를 넘습니다(걸러 낸 뒤). 과제에 필요한 폴더만 올려 주세요.")
    return plain + entries, out.skipped, True


def _path_key(p: str) -> tuple:
    """폴더 순서: 맨 위 파일 먼저, 그다음 폴더별 (이름순)."""
    parts = p.split("/")
    return (len(parts) > 1, [x.lower() for x in parts])


_INSTR_NAME = re.compile(r"(readme|assignment|instruction|spec|handout|problem|project|homework|hw\d|lab\d|task|과제|명세|안내|문제)", re.I)
_INSTR_TEXT = re.compile(r"(제출|마감|submit|due\b|deadline|채점|grading|you (will|should|must) (implement|write)|implement the|과제|todo|"
                         r"문제\s*\d|problem\s*\d|part\s*\d)", re.I)


# 내용 단서를 찾는 범위. 줄 수가 아니라 글자 수로 자름: PDF는 그림 설명 줄이 끼어 줄 수가 크게 늘어남 (v3-2 os_pa2: 제출·마감 단서가 400줄 밖)
INSTR_SCAN_CHARS = 40000


def instruction_score(path: str, text: str | None) -> int:
    """지시문(과제 설명) 후보 점수: 이름(README·assignment·과제…) +3, 맨 위 폴더 +1, 글 문서(pdf·md·txt·docx) +1,
    내용의 '제출·마감·문제 n·TODO' 같은 말 (서로 다른 것 하나당 +1, 최대 3). 코드 파일은 내용 점수만."""
    name = path.split("/")[-1]
    ext = PurePosixPath(name).suffix.lower()
    stem = PurePosixPath(name).stem
    doc_like = ext in (".pdf", ".md", ".txt", ".docx", ".pptx", ".tex", "") and not name.startswith(".")
    s = 0
    if doc_like and _INSTR_NAME.search(stem):
        s += 3
    if doc_like and path.count("/") <= 1:
        s += 1
    if doc_like and ext:
        s += 1
    if text:
        s += min(3, len({m.group(0).lower() for m in _INSTR_TEXT.finditer(text[:INSTR_SCAN_CHARS])}))
    if name.upper() in ("LICENSE", "LICENCE", "COPYING", "NOTICE", "BUGS", "TRICKS"):
        s = 0
    return s


def common_root(paths: list[str]) -> str:
    """모든 경로가 같은 맨 위 폴더 하나 안에 있으면 그 이름 (zip을 폴더째 압축한 흔한 경우)."""
    tops = {p.split("/")[0] for p in paths if "/" in p}
    return tops.pop() if len(tops) == 1 and all("/" in p for p in paths) else ""


__all__ = ["expand_archive", "filter_entries", "expand_inputs", "instruction_score", "is_archive_name", "safe_path", "common_root",
           "Expanded", "ARCHIVE_EXTS"]


if __name__ == "__main__":   # 빠른 확인: python -m app.ingest.archive 파일.zip
    import sys
    for a in sys.argv[1:]:
        e = expand_archive(a, open(a, "rb").read())
        print(a, len(e.items), "files", e.total_bytes, "bytes", "skipped", len(e.skipped))
        for p, b, _ in e.items[:40]:
            print("  ", p, len(b))
        for s in e.skipped[:20]:
            print("  -", s)

