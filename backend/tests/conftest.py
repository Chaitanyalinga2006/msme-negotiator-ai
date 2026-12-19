import json
from pathlib import Path
from types import SimpleNamespace
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from app.core.database import Base, build_engine, get_db
from app.main import create_app


class PersistentFakeHindsightClient:
    """
    Test double for hindsight_client.Hindsight that persists banks and memories
    on disk (tmp_path) so tests verify:
    - Exact bank_id isolation across businesses
    - Tag/supplier filtering
    - Persistence across MemoryService / app restarts
    """

    def __init__(self, store_file: Path, base_url: str = "http://localhost:8888", api_key: str | None = None):
        self.store_file = store_file
        self.base_url = base_url
        self.api_key = api_key
        if not self.store_file.exists():
            self.store_file.write_text(json.dumps({"banks": {}}), encoding="utf-8")

    def _load(self) -> dict:
        return json.loads(self.store_file.read_text(encoding="utf-8"))

    def _save(self, data: dict) -> None:
        self.store_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def aget_version(self):
        return SimpleNamespace(api_version="1.3.2-test")

    async def acreate_bank(self, bank_id: str, **kwargs):
        data = self._load()
        data["banks"].setdefault(bank_id, {"profile": kwargs, "memories": []})
        self._save(data)
        return SimpleNamespace(bank_id=bank_id, **kwargs)

    async def aretain(
        self,
        bank_id: str,
        content: str,
        timestamp=None,
        context=None,
        document_id=None,
        metadata=None,
        entities=None,
        tags=None,
        **kwargs,
    ):
        data = self._load()
        bank = data["banks"].setdefault(bank_id, {"profile": {}, "memories": []})
        mem_id = f"mem-{len(bank['memories']) + 1}"
        bank["memories"].append(
            {
                "id": mem_id,
                "text": content,
                "type": "experience",
                "context": context,
                "occurred_start": timestamp,
                "document_id": document_id,
                "metadata": metadata or {},
                "entities": entities or [],
                "tags": tags or [],
            }
        )
        self._save(data)
        return SimpleNamespace(success=True, bank_id=bank_id, items_count=1)

    async def arecall(
        self,
        bank_id: str,
        query: str,
        types=None,
        max_tokens=4096,
        budget="mid",
        tags=None,
        tags_match="any",
        include_entities=False,
        **kwargs,
    ):
        data = self._load()
        bank = data["banks"].get(bank_id, {"memories": []})
        results = []
        query_terms = [t.lower() for t in query.split() if len(t) > 2]
        for m in bank["memories"]:
            if tags:
                mem_tags = set(m.get("tags") or [])
                if not any(t in mem_tags for t in tags):
                    continue
            text_lower = m["text"].lower()
            if not query_terms or any(term in text_lower for term in query_terms) or tags:
                results.append(SimpleNamespace(**m))
        return SimpleNamespace(results=results)

    async def areflect(
        self,
        bank_id: str,
        query: str,
        budget="mid",
        context=None,
        tags=None,
        tags_match="any",
        include_facts=False,
        **kwargs,
    ):
        recalled = await self.arecall(bank_id=bank_id, query=query, tags=tags)
        if not recalled.results:
            return SimpleNamespace(
                text="No prior supplier negotiations found in this business memory bank.",
                based_on=None,
            )
        joined = " | ".join(r.text for r in recalled.results)
        return SimpleNamespace(
            text=f"Synthesized from {len(recalled.results)} bank memories: {joined}",
            based_on=None,
        )

    async def alist_memories(self, bank_id: str, limit: int = 50, offset: int = 0):
        data = self._load()
        bank = data["banks"].get(bank_id, {"memories": []})
        items = [SimpleNamespace(**m, created_at=m.get("occurred_start", "")) for m in bank["memories"][offset : offset + limit]]
        return SimpleNamespace(items=items)

    async def aclose(self):
        return None


@pytest_asyncio.fixture
async def test_env(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "test_msme.db"
    hindsight_store = tmp_path / "hindsight_store.json"
    engine = build_engine(f"sqlite+aiosqlite:///{db_path.as_posix()}")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    # Patch MemoryService._create_client to use PersistentFakeHindsightClient backed by tmp_path
    from app.services.memory_service import MemoryService

    def fake_create_client(self):
        return PersistentFakeHindsightClient(
            store_file=hindsight_store,
            base_url=self.base_url,
            api_key=self.api_key or None,
        )

    monkeypatch.setattr(MemoryService, "_create_client", fake_create_client)

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield {
            "client": client,
            "db_path": db_path,
            "hindsight_store": hindsight_store,
            "session_factory": session_factory,
            "app": app,
            "engine": engine,
        }

    await engine.dispose()
