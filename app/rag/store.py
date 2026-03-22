import json
import logging
from pathlib import Path

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.config import settings

logger = logging.getLogger(__name__)


class SentenceTransformerEmbeddings(Embeddings):
    """Embeddings using sentence-transformers for real semantic similarity."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        embeddings = self._model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()

    def embed_query(self, text: str) -> list[float]:
        embedding = self._model.encode(text, normalize_embeddings=True)
        return embedding.tolist()


class AnthropicEmbeddings(Embeddings):
    """Lightweight hash-based embeddings. No external model needed but
    provides weaker semantic similarity. Best used with the direct JSON
    lookup fallback in the tools layer."""

    def __init__(self, size: int = 384):
        self._size = size

    def _hash_embed(self, text: str) -> list[float]:
        import hashlib
        import math
        import struct

        h = hashlib.sha384(text.lower().encode())
        digest = h.digest()
        extended = digest * (self._size * 4 // len(digest) + 1)
        floats = struct.unpack(f"{self._size}f", extended[: self._size * 4])
        floats = [0.0 if (math.isnan(f) or math.isinf(f)) else f for f in floats]
        norm = sum(f * f for f in floats) ** 0.5
        if norm == 0:
            return [0.0] * self._size
        return [f / norm for f in floats]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._hash_embed(text)


def get_embeddings() -> Embeddings:
    if settings.embedding_provider == "anthropic":
        logger.info("Using AnthropicEmbeddings (hash-based, relies on direct lookup fallback)")
        return AnthropicEmbeddings(size=384)
    logger.info("Using SentenceTransformerEmbeddings (all-MiniLM-L6-v2)")
    return SentenceTransformerEmbeddings()


def get_chroma_client() -> chromadb.HttpClient:
    return chromadb.HttpClient(
        host=settings.chroma_host,
        port=settings.chroma_port,
    )


def get_vector_store() -> Chroma:
    client = get_chroma_client()
    embeddings = get_embeddings()
    return Chroma(
        client=client,
        collection_name="po_knowledge_base",
        embedding_function=embeddings,
    )


def seed_knowledge_base() -> None:
    """Load reference documents into ChromaDB. Clears existing data first to avoid duplicates."""
    kb_dir = Path(settings.knowledge_base_dir)

    # Clear existing collection to avoid duplicates on restart
    try:
        client = get_chroma_client()
        try:
            client.delete_collection("po_knowledge_base")
            logger.info("Cleared existing knowledge base collection")
        except Exception:
            pass  # Collection doesn't exist yet
    except Exception as e:
        logger.warning(f"Could not clear collection: {e}")

    store = get_vector_store()
    documents: list[Document] = []

    # Load suppliers
    suppliers_path = kb_dir / "suppliers.json"
    if suppliers_path.exists():
        suppliers = json.loads(suppliers_path.read_text())
        for s in suppliers:
            text = (
                f"Supplier: {s['name']} (ID: {s['id']}). "
                f"Aliases: {', '.join(s.get('aliases', []))}. "
                f"Address: {s.get('address', 'N/A')}. "
                f"Status: {s['status']}. "
                f"Payment terms: {s.get('payment_terms', 'N/A')}. "
                f"Category: {s.get('category', 'N/A')}. "
                f"Credit limit: ${s.get('credit_limit', 0):,}. "
                f"Rating: {s.get('rating', 'N/A')}."
            )
            if s.get("suspension_reason"):
                text += f" Suspension reason: {s['suspension_reason']}."
            documents.append(
                Document(
                    page_content=text,
                    metadata={"type": "supplier", "id": s["id"], "name": s["name"]},
                )
            )
        logger.info(f"Loaded {len(suppliers)} suppliers into knowledge base")

    # Load products
    products_path = kb_dir / "products.json"
    if products_path.exists():
        products = json.loads(products_path.read_text())
        for p in products:
            text = (
                f"Product: {p['name']} (Code: {p['code']}). "
                f"Category: {p['category']}. "
                f"Supplier: {p['supplier_id']}. "
                f"Unit price: ${p['unit_price']:.2f} per {p['unit']}. "
                f"Min order: {p['min_order']}, Max order: {p['max_order']}. "
                f"Lead time: {p['lead_time_days']} days."
            )
            documents.append(
                Document(
                    page_content=text,
                    metadata={
                        "type": "product",
                        "code": p["code"],
                        "supplier_id": p["supplier_id"],
                        "unit_price": p["unit_price"],
                    },
                )
            )
        logger.info(f"Loaded {len(products)} products into knowledge base")

    # Load policies
    policies_path = kb_dir / "policies.md"
    if policies_path.exists():
        content = policies_path.read_text()
        sections = content.split("\n## ")
        for section in sections:
            section = section.strip()
            if not section:
                continue
            if not section.startswith("# "):
                section = "## " + section
            documents.append(
                Document(
                    page_content=section,
                    metadata={"type": "policy"},
                )
            )
        logger.info("Loaded procurement policies into knowledge base")

    if documents:
        store.add_documents(documents)
        logger.info(
            f"Seeded knowledge base with {len(documents)} total documents"
        )


def query_knowledge_base(query: str, k: int = 5, filter_type: str | None = None) -> list[Document]:
    """Query the vector store for relevant documents."""
    store = get_vector_store()
    kwargs = {}
    if filter_type:
        kwargs["filter"] = {"type": filter_type}
    results = store.similarity_search(query, k=k, **kwargs)
    return results
