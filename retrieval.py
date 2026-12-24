"""사례집의 원문과 문단 번호를 벡터 저장소에서 검색합니다."""

import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_postgres import PGEngine, PGVectorStore
from langchain_upstage import UpstageEmbeddings
from sqlalchemy.engine import make_url

TABLE_NAME = "apology_cases_solar2"
EMBEDDING_MODEL = "solar-embedding-2"
ENV_PATH = Path(__file__).resolve().parent / ".env"


def create_engine() -> PGEngine:
    """환경 변수의 DB 주소로 벡터 저장소 엔진을 만듭니다."""
    if ENV_PATH.is_file():
        load_dotenv(ENV_PATH)
    db_url = os.environ.get("SUPABASE_DB_URL")
    if not db_url:
        raise ValueError("DB 접속 환경 변수가 설정되지 않았습니다.")
    url = make_url(db_url)
    if url.drivername not in ("postgres", "postgresql", "postgresql+asyncpg", "postgresql+psycopg"):
        raise ValueError("지원하지 않는 DB 접속 방식입니다.")
    query = dict(url.query)
    if "sslmode" in query:
        query["ssl"] = query.pop("sslmode")
    return PGEngine.from_connection_string(url.set(drivername="postgresql+asyncpg", query=query))


def create_embeddings() -> UpstageEmbeddings:
    """적재와 검색에 공통으로 사용할 임베딩 모델을 만듭니다."""
    if ENV_PATH.is_file():
        load_dotenv(ENV_PATH)
    return UpstageEmbeddings(model=EMBEDDING_MODEL)


def create_store(engine: PGEngine, embeddings: UpstageEmbeddings) -> PGVectorStore:
    """공통 사례 테이블에 연결된 벡터 검색기를 만듭니다."""
    return PGVectorStore.create_sync(
        engine=engine, embedding_service=embeddings, table_name=TABLE_NAME
    )


def search_documents(query: str, count: int = 3) -> list[dict]:
    """사건과 가까운 사례의 원문과 기존 문단 번호를 돌려줍니다."""
    if count < 1:
        raise ValueError("검색할 문단 수는 1 이상이어야 합니다.")
    engine = None
    try:
        engine = create_engine()
        store = create_store(engine, create_embeddings())
        documents = store.similarity_search(query, k=count)
        results = []
        for document in documents:
            paragraph = document.metadata.get("paragraph")
            if type(paragraph) is not int or paragraph < 1:
                raise ValueError("저장된 문단 번호를 확인해 주세요.")
            results.append({"paragraph": paragraph, "text": document.page_content})
        return results
    except Exception:
        raise RuntimeError("문서 검색에 실패했습니다. 다시 시도해 주세요.") from None
    finally:
        if engine is not None:
            asyncio.run(engine.close())
