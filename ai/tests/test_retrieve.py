"""v3-3 검색(RAG): 조각, BM25 토큰화, symbol·호출 관계, RRF, vector·reranker 없음/실패 시 그대로 동작, 생성에 붙는 길."""
import asyncio
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.ingest.source import ingest_many  # noqa: E402
from otp_ai.retrieve import RetrievalIndex, rrf, should_retrieve, tokenize  # noqa: E402
from otp_ai.retrieve.plug import OpenAICompatEmbedder, OpenAICompatReranker  # noqa: E402

FILES = {
    "os/README.md": "# Project: syscall\n\nImplement sys_getpid using myproc(). The pid lives in struct proc.\n제출: make submission\n",
    "os/proc.h": "struct proc {\n  int pid;\n  int nice;\n};\nstruct proc *myproc(void);\n",
    "os/proc.c": "#include \"proc.h\"\n\nstruct proc *\nmyproc(void)\n{\n  return cpu_proc();\n}\n\nint\ncpu_id(void)\n{\n  return 0;\n}\n",
    "os/sysproc.c": "#include \"proc.h\"\n\nint\nsys_getpid(void)\n{\n  // TODO: return current pid\n  return -1;\n}\n\nint\nsys_uptime(void)\n{\n  return ticks;\n}\n",
    "os/trap.c": "unsigned ticks;\n\nvoid\ntrap(void)\n{\n  ticks++;\n  sys_getpid();\n}\n",
    "os/main.c": "int main(void) {\n  trap();\n  return 0;\n}\n",
    "os/Makefile": "UPROGS=\\\n\t_cat\\\n\nall: kernel\nkernel: proc.c\n\tcc -o kernel proc.c\n",
}


def mkzip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    return buf.getvalue()


def _src():
    return ingest_many([("os.zip", mkzip(FILES), False)])


def test_pieces_cover_documents_without_overlap():
    src = _src()
    idx = RetrievalIndex.build(src)
    seen = set()
    for p in idx.pieces:
        d = src.document_of(p.start)
        assert d is not None and d.start <= p.end <= d.end and p.path == d.shown   # 조각은 파일을 넘지 않음
        span = set(range(p.start, p.end + 1))
        assert not (span & seen)
        seen |= span
    nonblank = {i for d in src.documents for i in range(d.start + 1, d.end + 1) if src.lines[i - 1].strip()}
    assert nonblank <= seen


def test_tokenize_code_and_korean():
    t = tokenize("sys_getpid myProcState 프로세스를 만든다")
    assert {"sys_getpid", "sys", "getpid", "myprocstate", "my", "proc", "state", "프로", "로세", "세스"} <= set(t)


def test_symbols_defs_callers_and_search():
    src = _src()
    idx = RetrievalIndex.build(src)
    assert {"myproc", "sys_getpid", "trap", "proc", "cpu_id"} <= set(idx.sym.defs)
    assert "kernel" in idx.sym.defs   # Makefile 타깃
    seed = next(d for d in src.documents if d.shown == "os/sysproc.c")
    s = next(i for i in range(seed.start, seed.end) if src.lines[i - 1].startswith("sys_getpid"))
    r = asyncio.run(idx.search("sys_getpid 구현: 현재 프로세스의 pid", [(s - 1, s + 4)], use={"symbol"}, k=5, budget=4000))
    paths = [p.path for p in r.pieces]
    assert "os/trap.c" in paths          # sys_getpid를 부르는 곳 (거리 1)
    r2 = asyncio.run(idx.search("x = myproc(); return x->pid;", [], use={"symbol"}, k=5, budget=4000))
    assert r2.pieces and r2.pieces[0].path in ("os/proc.c", "os/proc.h") and r2.forced   # 코드 질의 속 이름의 정의는 맨 앞


def test_bm25_finds_instruction_text():
    src = _src()
    idx = RetrievalIndex.build(src)
    r = asyncio.run(idx.search("make submission 제출", [], use={"bm25"}, k=3, budget=4000))
    assert r.pieces[0].path == "os/README.md" and r.used == ["bm25"]


def test_rrf():
    assert [p for p, _ in rrf([[1, 2, 3], [3, 1]])][:2] == [1, 3]


def test_vector_and_rerank_down_fall_back():
    """서버가 없어도 검색은 BM25+symbol로 그대로 끝나고 경고만 남김."""
    src = _src()
    idx = RetrievalIndex.build(src)
    emb = OpenAICompatEmbedder("http://127.0.0.1:9/v1", "x", timeout=0.5)
    rr = OpenAICompatReranker("http://127.0.0.1:9/v1", "x", timeout=0.5)
    r = asyncio.run(idx.search("myproc pid", [], use={"bm25", "symbol", "vector"}, embedder=emb, reranker=rr, k=4, budget=4000))
    assert r.pieces and "vector" not in r.used and "rerank" not in r.used and len(r.warnings) == 2


def test_vector_and_rerank_with_fake_servers(monkeypatch):
    from array import array
    from otp_ai.retrieve import plug

    class E(plug.Embedder):
        name = "fake"

        async def embed(self, texts):
            return [plug._norm([1.0 if "README" in t or "submission" in t else 0.0, 1.0]) for t in texts]

    class R(plug.Reranker):
        async def rerank(self, q, texts):
            return [10.0 if "Makefile" in t else 0.0 for t in texts]
    src = _src()
    idx = RetrievalIndex.build(src)
    r = asyncio.run(idx.search("submission", [], use={"vector"}, embedder=E(), k=2, budget=4000))
    assert r.used == ["vector"] and r.pieces[0].path == "os/README.md" and isinstance(idx.vectors[0], array)
    r2 = asyncio.run(idx.search("kernel build", [], use={"bm25"}, reranker=R(), k=2, budget=4000))
    assert r2.used == ["bm25", "rerank"] and r2.pieces[0].path == "os/Makefile"


def test_should_retrieve(monkeypatch):
    from otp_ai import config
    small = ingest_many([("a.py", b"x = 1\n", False), ("b.md", b"# hw\n", False)])
    assert not should_retrieve(small) and should_retrieve(_src())
    monkeypatch.setattr(config.settings, "retrieve", "")
    assert not should_retrieve(_src())


def test_input_cap_follows_retrieval(monkeypatch):
    from otp_ai import config
    from otp_ai.limits import check_limits
    assert check_limits(0, 200_000) is None                    # 검색이 켜져 있으면 300k까지
    monkeypatch.setattr(config.settings, "retrieve", "")
    assert "너무 깁니다" in check_limits(0, 200_000)


def test_excerpt_drops_retrieved_before_concept_lines(monkeypatch):
    """예산이 작으면(API 32k) 검색 조각을 순위 낮은 것부터 빼고, 개념 자신의 줄은 잘리지 않음."""
    from otp_ai import generate as G
    lines = [f"x{i} = {i}  # filler line number {i}" for i in range(1, 2001)]
    src = ingest_many([("big.py", "\n".join(lines).encode(), False)])
    concept = {"id": "c1", "name": "끝", "ranges": [[1990, 1995]]}
    opt = [(10 + 60 * k, 60 + 60 * k) for k in range(20)]           # 앞쪽 조각 20개 (합치면 예산 초과)
    monkeypatch.setattr(G, "context_budget", lambda: G.settings.max_tokens_bundle + G.SYSTEM_OVERHEAD + 1500 + 6000)
    text, _, kept = G.bundle_excerpt(src, concept, None, [], opt)
    assert "x1992 = 1992" in text and "(예산 초과로 생략)" not in text and 0 < kept < len(opt)
    assert "x15 = 15" in text                                        # 순위 높은(앞) 조각은 남음
    text2, _, kept2 = G.bundle_excerpt(src, concept, None, [], None)
    assert kept2 == 0 and "x1992 = 1992" in text2
