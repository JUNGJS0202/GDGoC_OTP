"""원문(Source) 저장·복원 왕복 (DB 없이). 재시작 복구와 채점·질문은 DB에서 되살린 원문을 쓴다."""
from __future__ import annotations

import json

import pytest
from conftest import AI_SAMPLES

from app.pipeline import source_from_dict, source_to_dict
from otp_ai import ingest
from otp_ai.ingest.source import ingest_many

SINGLE = ["valset/01_fc_layer.py", "valset/04_kmeans.ipynb", "valset_lang/ArrayStack.java",
          "valset_text/prob_calc.md", "valset_text/ds_essay.txt", "valset_pdf/hw_graph.pdf"]


def _roundtrip(src):
    return source_from_dict(json.loads(json.dumps(source_to_dict(src))))   # JSONB 왕복과 같은 조건


@pytest.mark.parametrize("rel", SINGLE)
def test_single_file_roundtrip(rel):
    p = AI_SAMPLES / rel
    src = ingest(p.read_bytes(), p.name)
    back = _roundtrip(src)
    assert back == src                                  # documents·segments·lang까지 같음
    assert back.segments == src.segments and back.lang == src.lang


def test_multi_document_roundtrip():
    files = [("ArrayStack.java", (AI_SAMPLES / "valset_lang/ArrayStack.java").read_bytes(), False),
             ("prob_calc.md", (AI_SAMPLES / "valset_text/prob_calc.md").read_bytes(), False)]
    src = ingest_many(files, "두 파일을 함께 보고 답하세요.")
    assert src.kind == "multi" and len(src.documents) >= 2
    assert _roundtrip(src) == src


def test_old_rows_without_documents_still_load():
    """ai-0.2.0 때 저장한 행(documents 없음)도 예전처럼 kind·cells로 다시 계산해서 읽힌다."""
    p = AI_SAMPLES / "valset/04_kmeans.ipynb"
    src = ingest(p.read_bytes(), p.name)
    d = json.loads(json.dumps(source_to_dict(src)))
    d.pop("documents")
    assert source_from_dict(d).documents == src.documents
