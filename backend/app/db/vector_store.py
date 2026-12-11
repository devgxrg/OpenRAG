from typing import Dict, List

import weaviate.classes.config as wvc
from weaviate.classes.query import Filter
from weaviate.client import WeaviateClient
from weaviate.collections.collection import Collection
from weaviate.exceptions import UnexpectedStatusCodeError



def collection_name(chat_id: str) -> str:
    # Weaviate: must start uppercase, no hyphens
    return f"Chat_{str(chat_id).replace('-', '')}"


class VectorStoreManager:

    def __init__(self, weaviate_client: WeaviateClient, embedding_model):
        self.client = weaviate_client
        self.embedding_model = embedding_model

    def get_or_create_collection(self, chat_id: str) -> Collection:
        name = collection_name(chat_id)
        if self.client.collections.exists(name):
            return self.client.collections.get(name)
        try:
            return self._create(name)
        except UnexpectedStatusCodeError:
            # two uploads to a new chat can finish together and race to create it
            if self.client.collections.exists(name):
                return self.client.collections.get(name)
            raise

    def _create(self, name: str) -> Collection:
        return self.client.collections.create(
            name=name,
            properties=[
                wvc.Property(name="content", data_type=wvc.DataType.TEXT),
                wvc.Property(name="source", data_type=wvc.DataType.TEXT),
                wvc.Property(name="page", data_type=wvc.DataType.TEXT),
                wvc.Property(name="doc_id", data_type=wvc.DataType.TEXT),
                wvc.Property(name="doc_type", data_type=wvc.DataType.TEXT),
                wvc.Property(name="type", data_type=wvc.DataType.TEXT),
            ],
            vectorizer_config=wvc.Configure.Vectorizer.none(),
        )

    def add_chunks(self, collection: Collection, chunks: List[Dict]) -> int:
        if not chunks:
            return 0
        # raise on any failure: a document that can't be searched must not count as uploaded
        props = []
        for c in chunks:
            m = c["metadata"]
            props.append({
                "content": c["content"],
                "source": m.get("source", "unknown"),
                "page": str(m.get("page", "0")),
                "doc_id": m.get("doc_id", "unknown"),
                "doc_type": m.get("doc_type", "unknown"),
                "type": m.get("type", "unknown"),
            })
        vectors = self.embedding_model.encode([p["content"] for p in props], show_progress_bar=False, batch_size=32, normalize_embeddings=True)
        with collection.batch.dynamic() as batch:
            for p, v in zip(props, vectors):
                batch.add_object(properties=p, vector=v)
        failed = collection.batch.failed_objects
        if failed:
            raise RuntimeError(f"Weaviate rejected {len(failed)} of {len(props)} chunks: {failed[0].message}")
        return len(props)

    def delete_by_doc_id(self, chat_id: str, doc_id: str) -> None:
        name = collection_name(chat_id)
        if self.client.collections.exists(name):
            self.client.collections.get(name).data.delete_many(where=Filter.by_property("doc_id").equal(str(doc_id)))

    def delete_collection(self, chat_id: str) -> None:
        name = collection_name(chat_id)
        if self.client.collections.exists(name):
            self.client.collections.delete(name)
