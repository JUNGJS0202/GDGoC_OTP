"""v3-2 압축 공격 세트: 경로 이탈·링크·장치·폭탄·암호·CP949 이름·중첩·깨진 파일·거르기. 모두 메모리에서 만든다."""
import io
import stat
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.ingest.archive import expand_archive, filter_entries, safe_path  # noqa: E402
from otp_ai.ingest.source import IngestError  # noqa: E402


def mkzip(files: dict, *, mode: dict | None = None, encrypted: bool = False, raw_names: dict | None = None,
          compression=zipfile.ZIP_DEFLATED) -> bytes:
    buf = io.BytesIO()
    holders = {}
    with zipfile.ZipFile(buf, "w", compression) as z:
        for name, data in files.items():
            arc = name
            if raw_names and name in raw_names:   # 같은 길이 ASCII 자리표시 → 쓴 뒤 바이트를 바꿈 (UTF-8 플래그 없음)
                arc = f"~{len(holders)}".ljust(len(raw_names[name]), "_")
                holders[arc.encode()] = raw_names[name]
            zi = zipfile.ZipInfo(arc)
            zi.compress_type = compression
            if mode and name in mode:
                zi.external_attr = mode[name] << 16
            z.writestr(zi, data)
    raw = buf.getvalue()
    for k, v in holders.items():
        raw = raw.replace(k, v)
    if encrypted:   # 일반 목적 플래그 0x1을 지역 머리(+6)와 중앙 디렉터리(+8)에 켬
        ba = bytearray(raw)
        for sig, off in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
            i = ba.find(sig)
            while i >= 0:
                ba[i + off] |= 0x1
                i = ba.find(sig, i + 4)
        raw = bytes(ba)
    return raw


def mktar(members: list, comp: str = "gz") -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode=f"w:{comp}") as t:
        for m in members:
            name, kind, data = m
            ti = tarfile.TarInfo(name)
            if kind == "file":
                ti.size = len(data)
                t.addfile(ti, io.BytesIO(data))
            else:
                ti.type = {"sym": tarfile.SYMTYPE, "hard": tarfile.LNKTYPE, "chr": tarfile.CHRTYPE, "fifo": tarfile.FIFOTYPE}[kind]
                ti.linkname = data.decode() if kind in ("sym", "hard") else ""
                t.addfile(ti)
    return buf.getvalue()


def reasons(e) -> dict:
    return {s["path"]: s["reason"] for s in e.skipped}


OK = b"print('ok')\n"


@pytest.mark.parametrize("name", ["../evil.py", "a/../../evil.py", "/etc/evil.py", "C:/evil.py", "C:\\evil.py", "..\\..\\evil.py", "a/\x01b.py"])
def test_unsafe_paths_skipped(name):
    e = expand_archive("x.zip", mkzip({name: OK, "good.py": OK}))
    assert [p for p, _, _ in e.items] == ["good.py"]
    assert list(reasons(e).values()) == ["unsafe_path"]


def test_safe_path_normalizes():
    assert safe_path("./a//b/./c.py") == "a/b/c.py" and safe_path("a\\b.py") == "a/b.py" and safe_path("") is None


def test_zip_symlink_and_device_skipped():
    e = expand_archive("x.zip", mkzip({"link": b"/etc/passwd", "fifo": b"", "a.py": OK},
                                      mode={"link": stat.S_IFLNK | 0o777, "fifo": stat.S_IFIFO | 0o644, "a.py": stat.S_IFREG | 0o644}))
    assert [p for p, _, _ in e.items] == ["a.py"] and set(reasons(e).values()) == {"link_or_device"}


@pytest.mark.parametrize("comp", ["gz", "bz2", "xz"])
def test_tar_links_devices_traversal(comp):
    raw = mktar([("ok.py", "file", OK), ("s", "sym", b"/etc/passwd"), ("h", "hard", b"ok.py"), ("dev", "chr", b""),
                 ("p", "fifo", b""), ("../up.py", "file", OK)], comp)
    e = expand_archive(f"x.tar.{comp}", raw)
    assert [p for p, _, _ in e.items] == ["ok.py"]
    r = reasons(e)
    assert r["../up.py"] == "unsafe_path" and [r[k] for k in ("s", "h", "dev", "p")] == ["link_or_device"] * 4


def test_zip_bomb_ratio():
    with pytest.raises(IngestError) as ei:
        expand_archive("bomb.zip", mkzip({"z.txt": b"\0" * (30 * 1024 * 1024)}))
    assert ei.value.code == "E_ARCHIVE_TOO_LARGE"


def test_tar_gz_bomb_ratio():
    with pytest.raises(IngestError) as ei:
        expand_archive("bomb.tgz", mktar([("z.txt", "file", b"a" * (30 * 1024 * 1024))], "gz"))
    assert ei.value.code == "E_ARCHIVE_TOO_LARGE"


def test_too_many_entries(monkeypatch):
    from otp_ai.config import settings
    monkeypatch.setattr(settings, "archive_max_entries", 50, raising=False)
    with pytest.raises(IngestError) as ei:
        expand_archive("many.zip", mkzip({f"f{i}.txt": b"x" for i in range(51)}, compression=zipfile.ZIP_STORED))
    assert ei.value.code == "E_ARCHIVE_TOO_LARGE"


def test_too_many_files_after_filter(monkeypatch):
    from otp_ai.config import settings
    monkeypatch.setattr(settings, "archive_max_files", 10, raising=False)
    with pytest.raises(IngestError) as ei:
        expand_archive("many.zip", mkzip({f"f{i}.py": OK for i in range(11)}))
    assert ei.value.code == "E_ARCHIVE_TOO_LARGE"
    # .git 안 파일은 세지 않음
    e = expand_archive("ok.zip", mkzip({**{f".git/objects/{i}": b"x" for i in range(40)}, "a.py": OK}))
    assert len(e.items) == 1 and sum(1 for s in e.skipped if s["reason"] == "skipped_dir") == 40


def test_encrypted_zip_rejected():
    with pytest.raises(IngestError) as ei:
        expand_archive("enc.zip", mkzip({"a.py": OK}, encrypted=True))
    assert ei.value.code == "E_ARCHIVE_ENCRYPTED"


def test_cp949_names():
    name = "과제/풀이.py"
    e = expand_archive("kr.zip", mkzip({"x": OK}, raw_names={"x": name.encode("cp949")}))
    assert [p for p, _, _ in e.items] == [name]


def test_nested_one_level_only():
    inner2 = mkzip({"deep.py": OK})
    inner = mkzip({"b.py": OK, "more.zip": inner2})
    e = expand_archive("outer.zip", mkzip({"a.py": OK, "inner.zip": inner}))
    assert sorted(p for p, _, _ in e.items) == ["a.py", "inner/b.py"]
    assert reasons(e) == {"inner/more.zip": "nested_archive"}


@pytest.mark.parametrize("name,raw", [("bad.zip", b"PK\x03\x04garbage"), ("bad.tar.gz", b"\x1f\x8bnotgzip"),
                                      ("tar_as.zip", None), ("x.rar", b"Rar!")])
def test_invalid_archives(name, raw):
    raw = raw if raw is not None else mktar([("a.py", "file", OK)])
    with pytest.raises(IngestError) as ei:
        expand_archive(name, raw)
    assert ei.value.code == "E_ARCHIVE_INVALID"


def test_junk_filtered_and_reasons():
    files = {"proj/a.py": OK, "proj/__pycache__/a.cpython-312.pyc": b"\0\0", "proj/node_modules/x/i.js": b"x",
             "__MACOSX/proj/._a.py": b"\0", "proj/.DS_Store": b"\0", "proj/kernel.o": b"\x7fELF\0", "proj/blob": b"\0\1\2" * 10,
             "proj/report.pdf": b"%PDF-1.4\0", "proj/.venv/lib/x.py": OK}
    e = expand_archive("p.zip", mkzip(files))
    assert sorted(p for p, _, _ in e.items) == ["proj/a.py", "proj/report.pdf"]
    r = reasons(e)
    assert r["proj/kernel.o"] == "binary" and r["proj/blob"] == "binary" and r["proj/.DS_Store"] == "system_file"
    assert r["proj/node_modules/x/i.js"] == "skipped_dir" and r["__MACOSX/proj/._a.py"] == "skipped_dir"


def test_gitignore():
    files = {".gitignore": b"*.log\n/out/\ndata/*.csv\n!data/keep.csv\n", "a.py": OK, "x.log": b"l", "out/r.txt": b"r",
             "sub/out/s.txt": b"s", "data/big.csv": b"1,2", "data/keep.csv": b"3,4"}
    e = expand_archive("g.zip", mkzip(files))
    assert sorted(p for p, _, _ in e.items) == ["a.py", "data/keep.csv", "sub/out/s.txt"]
    assert set(reasons(e).values()) == {"gitignore"}


def test_folder_upload_same_filter():
    e = filter_entries([("hw/main.c", b"int main(){}"), ("hw/.git/HEAD", b"ref"), ("../x.c", b"x"), ("hw/a.out", b"\x7fELF\0\0")])
    assert [p for p, _, _ in e.items] == ["hw/main.c"]
    assert sorted(reasons(e).values()) == ["binary", "skipped_dir", "unsafe_path"]
