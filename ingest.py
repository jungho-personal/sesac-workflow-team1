"""허용된 가상 사례집을 로컬에서 벡터 저장소에 적재합니다."""

import asyncio
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from retrieval import TABLE_NAME, create_embeddings, create_engine, create_store

CASES_PATH = Path(__file__).resolve().parent / "data" / "docs" / "cases.md"


def load_cases() -> list[str]:
    """사례집만 읽어 빈 줄로 구분된 사례 문단을 돌려줍니다."""
    text = CASES_PATH.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("사례집이 비어 있습니다.")
    return [paragraph.strip() for paragraph in re.split(r"\n\s*\n", text) if paragraph.strip()]


def ingest_cases() -> int:
    """새 사례 테이블을 만들고 문단 번호와 원문을 적재합니다."""
    paragraphs = load_cases()
    engine = create_engine()
    try:
        embeddings = create_embeddings()
        vectors = embeddings.embed_documents(paragraphs)
        if len(vectors) != len(paragraphs) or not vectors or not vectors[0]:
            raise ValueError("문단별 임베딩 결과를 확인해 주세요.")
        if any(len(vector) != len(vectors[0]) for vector in vectors):
            raise ValueError("임베딩 차원이 일치하지 않습니다.")
        # 기존 테이블을 덮어쓰지 않아 재적재 시 타인의 데이터를 보존합니다.
        engine.init_vectorstore_table(TABLE_NAME, vector_size=len(vectors[0]))
        store = create_store(engine, embeddings)
        metadata = [{"paragraph": number} for number in range(1, len(paragraphs) + 1)]
        ids = [str(uuid5(NAMESPACE_URL, f"cases.md:{number}")) for number in range(1, len(paragraphs) + 1)]
        store.add_embeddings(paragraphs, vectors, metadatas=metadata, ids=ids)
        return len(paragraphs)
    finally:
        asyncio.run(engine.close())


if __name__ == "__main__":
    try:
        print(f"{ingest_cases()}개 사례를 적재했습니다.")
    except Exception:
        raise SystemExit("사례 적재에 실패했습니다. 설정과 기존 테이블을 확인해 주세요.") from None
