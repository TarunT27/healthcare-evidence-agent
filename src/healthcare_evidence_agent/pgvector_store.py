from collections.abc import Callable
from typing import Any

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from healthcare_evidence_agent.models import EvidenceRecord
from healthcare_evidence_agent.retrieval import EmbeddingModel, SearchResult

Connector = Callable[[str], Any]
VectorRegistrar = Callable[[Any], None]


class PgVectorStore:
    """PostgreSQL/pgvector adapter with parameterized writes and cosine search."""

    def __init__(
        self,
        dsn: str,
        embedding: EmbeddingModel,
        *,
        connector: Connector = psycopg.connect,
        vector_registrar: VectorRegistrar = register_vector,
    ) -> None:
        self.dsn = dsn
        self.embedding = embedding
        self._connect = connector
        self._register_vector = vector_registrar

    def _connection(self):
        connection = self._connect(self.dsn)
        self._register_vector(connection)
        return connection

    def initialize(self) -> None:
        dimensions = int(self.embedding.dimensions)
        schema = f"""
        CREATE EXTENSION IF NOT EXISTS vector;
        CREATE TABLE IF NOT EXISTS evidence_records (
            id TEXT PRIMARY KEY,
            resource_type TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            source_url TEXT NOT NULL CHECK (source_url LIKE 'https://%'),
            updated_at TIMESTAMPTZ NOT NULL,
            metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb,
            embedding vector({dimensions}) NOT NULL
        );
        CREATE INDEX IF NOT EXISTS evidence_records_embedding_idx
            ON evidence_records USING hnsw (embedding vector_cosine_ops);
        """
        with self._connection() as connection, connection.cursor() as cursor:
            cursor.execute(schema)

    @property
    def count(self) -> int:
        with self._connection() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM evidence_records")
            row = cursor.fetchone()
        return int(row[0]) if row else 0

    def upsert(self, records: list[EvidenceRecord]) -> None:
        if not records:
            return
        statement = """
        INSERT INTO evidence_records
            (id, resource_type, title, body, source_url, updated_at, metadata, embedding)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            resource_type = EXCLUDED.resource_type,
            title = EXCLUDED.title,
            body = EXCLUDED.body,
            source_url = EXCLUDED.source_url,
            updated_at = EXCLUDED.updated_at,
            metadata = EXCLUDED.metadata,
            embedding = EXCLUDED.embedding
        WHERE EXCLUDED.updated_at >= evidence_records.updated_at
        """
        params = [
            (
                record.id,
                record.resource_type,
                record.title,
                record.text,
                record.source_url,
                record.updated_at,
                Jsonb(record.metadata),
                Vector(self.embedding.embed(f"{record.title} {record.text}")),
            )
            for record in records
        ]
        with self._connection() as connection, connection.cursor() as cursor:
            cursor.executemany(statement, params)

    def search(self, query: str, *, top_k: int) -> list[SearchResult]:
        vector = Vector(self.embedding.embed(query))
        statement = """
        SELECT id, resource_type, title, body, source_url, updated_at, metadata,
               1 - (embedding <=> %s) AS score
        FROM evidence_records
        ORDER BY embedding <=> %s
        LIMIT %s
        """
        with self._connection() as connection, connection.cursor() as cursor:
            cursor.execute(statement, (vector, vector, top_k))
            rows = cursor.fetchall()
        return [
            SearchResult(
                record=EvidenceRecord(
                    id=row[0],
                    resource_type=row[1],
                    title=row[2],
                    text=row[3],
                    source_url=row[4],
                    updated_at=row[5],
                    metadata=row[6],
                ),
                score=float(row[7]),
            )
            for row in rows
        ]
