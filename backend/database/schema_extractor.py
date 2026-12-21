"""
Schema Extractor Module

Auto-introspects MySQL databases using SQLAlchemy reflection.
Extracts tables, columns, types, constraints, and sample values.
Includes embedding-based schema filtering for relevant table selection.
"""

import hashlib
import json
import logging
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

import numpy as np
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from config import settings
from llm.embeddings import cosine_similarity, get_embedding_model

logger = logging.getLogger(__name__)

# NLQuery's own tables, never exposed to the LLM or the schema explorer.
SYSTEM_TABLES = frozenset({
    "query_history", "query_feedback", "guardrail_log",
    "few_shot_candidates", "database_connections",
})


def _q(identifier: str) -> str:
    """Quote a MySQL identifier (backticks doubled inside)."""
    return "`" + identifier.replace("`", "``") + "`"


@dataclass
class ColumnInfo:
    """Metadata for a single database column."""
    name: str
    data_type: str
    nullable: bool
    default: Optional[str]
    is_primary_key: bool = False
    is_foreign_key: bool = False
    foreign_key_ref: Optional[str] = None
    is_unique: bool = False
    sample_values: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to JSON-serializable dictionary."""
        return asdict(self)


@dataclass
class ForeignKeyInfo:
    """Metadata for a foreign key relationship."""
    constrained_table: str
    constrained_columns: list[str]
    referred_table: str
    referred_columns: list[str]

    def to_description(self) -> str:
        """Produce a human-readable description of this FK relationship."""
        return (
            f"{self.constrained_table}.{', '.join(self.constrained_columns)} → "
            f"{self.referred_table}.{', '.join(self.referred_columns)}"
        )


@dataclass
class TableInfo:
    """Metadata for a single database table."""
    name: str
    columns: list[ColumnInfo] = field(default_factory=list)
    primary_keys: list[str] = field(default_factory=list)
    foreign_keys: list[ForeignKeyInfo] = field(default_factory=list)
    unique_constraints: list[list[str]] = field(default_factory=list)
    row_count: int = 0

    def to_dict(self) -> dict:
        """Convert to JSON-serializable dictionary."""
        return {
            "name": self.name,
            "columns": [c.to_dict() for c in self.columns],
            "primary_keys": self.primary_keys,
            "foreign_keys": [asdict(fk) for fk in self.foreign_keys],
            "unique_constraints": self.unique_constraints,
            "row_count": self.row_count,
        }

    def to_schema_description(self) -> str:
        """
        Produce a natural language description of this table for embedding.
        This is what gets embedded for semantic search.
        """
        col_descriptions = []
        for col in self.columns:
            desc = f"  - {col.name} ({col.data_type})"
            if col.is_primary_key:
                desc += " [PRIMARY KEY]"
            if col.is_foreign_key:
                desc += f" [FOREIGN KEY → {col.foreign_key_ref}]"
            if col.sample_values:
                desc += f" values: {', '.join(col.sample_values[:5])}"
            col_descriptions.append(desc)

        fk_descriptions = [fk.to_description() for fk in self.foreign_keys]

        parts = [
            f"Table: {self.name} ({self.row_count} rows)",
            "Columns:",
            "\n".join(col_descriptions),
        ]
        if fk_descriptions:
            parts.append("Relationships: " + "; ".join(fk_descriptions))

        return "\n".join(parts)


@dataclass
class SchemaContext:
    """Complete database schema context for prompt building."""
    tables: list[TableInfo] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to JSON-serializable dictionary."""
        return {"tables": [t.to_dict() for t in self.tables]}

    def get_table(self, name: str) -> Optional[TableInfo]:
        """Get a table by name."""
        for table in self.tables:
            if table.name == name:
                return table
        return None

    def to_prompt_context(self, table_names: Optional[list[str]] = None) -> str:
        """
        Build a prompt-friendly schema context string.

        Args:
            table_names: If provided, only include these tables.

        Returns:
            Formatted schema string for LLM prompts.
        """
        tables = self.tables
        if table_names:
            tables = [t for t in tables if t.name in table_names]

        parts = ["=== DATABASE SCHEMA ===\n"]
        for table in tables:
            parts.append(table.to_schema_description())
            parts.append("")

        # Add relationship summary
        all_fks = []
        for table in tables:
            for fk in table.foreign_keys:
                all_fks.append(fk.to_description())

        if all_fks:
            parts.append("=== RELATIONSHIPS ===")
            for fk_desc in all_fks:
                parts.append(f"  {fk_desc}")

        return "\n".join(parts)


class SchemaExtractor:
    """
    Extracts and caches database schema metadata.
    Uses SQLAlchemy inspection and optional sentence-transformer embeddings.
    """

    def __init__(self, engine: Engine):
        """
        Initialize the schema extractor.

        Args:
            engine: SQLAlchemy engine connected to the target database.
        """
        self.engine = engine
        self._schema_context: Optional[SchemaContext] = None
        self._embeddings: Optional[dict[str, np.ndarray]] = None
        self._lock = threading.RLock()

    @property
    def database_name(self) -> str:
        """Name of the database this extractor introspects."""
        return self.engine.url.database or ""

    def table_names(self) -> list[str]:
        """Names of the user-visible tables (system tables excluded)."""
        return [t.name for t in self.extract_schema().tables]

    def _cache_file(self) -> Path:
        """Embedding cache file, unique per database server + schema shape.

        One shared file for every database meant that a user's own
        connection reused the default database's table embeddings.
        """
        url = self.engine.url
        schema = self.extract_schema()
        shape = "|".join(
            f"{t.name}:{','.join(c.name for c in t.columns)}" for t in schema.tables
        )
        key = hashlib.sha256(
            f"{url.host}|{url.port}|{url.database}|{settings.embedding_model}|{shape}".encode()
        ).hexdigest()[:24]
        return Path(settings.embedding_cache_dir) / f"table_embeddings_{key}.json"

    def extract_schema(self) -> SchemaContext:
        """
        Auto-introspect the MySQL database and build a SchemaContext.
        Caches the result for subsequent calls.

        Returns:
            SchemaContext with full database metadata.
        """
        if self._schema_context is not None:
            return self._schema_context
        with self._lock:
            if self._schema_context is not None:
                return self._schema_context
            return self._extract_schema_locked()

    def _extract_schema_locked(self) -> SchemaContext:
        inspector = inspect(self.engine)
        schema_context = SchemaContext()
        table_names = inspector.get_table_names()

        for table_name in table_names:
            if table_name.lower() in SYSTEM_TABLES:
                continue

            table_info = self._extract_table(inspector, table_name)
            schema_context.tables.append(table_info)

        self._schema_context = schema_context
        logger.info(
            f"Extracted schema: {len(schema_context.tables)} tables, "
            f"{sum(len(t.columns) for t in schema_context.tables)} columns total"
        )
        return schema_context

    def _extract_table(self, inspector: Any, table_name: str) -> TableInfo:
        """
        Extract full metadata for a single table.

        Args:
            inspector: SQLAlchemy inspector instance.
            table_name: Name of the table to inspect.

        Returns:
            TableInfo with columns, keys, constraints, and sample values.
        """
        table_info = TableInfo(name=table_name)

        # Get columns
        columns = inspector.get_columns(table_name)
        pk_constraint = inspector.get_pk_constraint(table_name)
        pk_columns = set(pk_constraint.get("constrained_columns", []))
        fk_list = inspector.get_foreign_keys(table_name)
        unique_constraints = inspector.get_unique_constraints(table_name)

        # Build FK lookup: column_name -> referred_table.referred_column
        fk_column_map: dict[str, str] = {}
        for fk in fk_list:
            for local_col, ref_col in zip(fk["constrained_columns"], fk["referred_columns"], strict=False):
                fk_column_map[local_col] = f"{fk['referred_table']}.{ref_col}"

            table_info.foreign_keys.append(
                ForeignKeyInfo(
                    constrained_table=table_name,
                    constrained_columns=fk["constrained_columns"],
                    referred_table=fk["referred_table"],
                    referred_columns=fk["referred_columns"],
                )
            )

        # Process columns
        for col in columns:
            col_type = str(col["type"])
            col_info = ColumnInfo(
                name=col["name"],
                data_type=col_type,
                nullable=col.get("nullable", True),
                default=str(col.get("default")) if col.get("default") is not None else None,
                is_primary_key=col["name"] in pk_columns,
                is_foreign_key=col["name"] in fk_column_map,
                foreign_key_ref=fk_column_map.get(col["name"]),
            )

            # For VARCHAR/ENUM columns with low cardinality, fetch sample values
            if self._should_fetch_samples(col_type):
                col_info.sample_values = self._fetch_sample_values(table_name, col["name"])
            # For date columns, fetch min/max range
            if self._should_fetch_date_range(col_type):
                date_range = self._fetch_date_range(table_name, col["name"])
                if date_range:
                    col_info.sample_values = [date_range]

            table_info.columns.append(col_info)

        # Primary keys
        table_info.primary_keys = list(pk_columns)

        # Unique constraints
        for uc in unique_constraints:
            table_info.unique_constraints.append(uc.get("column_names", []))

        # Row count
        table_info.row_count = self._get_row_count(table_name)

        return table_info

    def _should_fetch_date_range(self, col_type: str) -> bool:
        """Check if a column is a date/time type suitable for min/max range."""
        col_type_upper = col_type.upper()
        return any(t in col_type_upper for t in ["DATE", "TIMESTAMP", "DATETIME"])

    def _fetch_date_range(self, table_name: str, column_name: str) -> Optional[str]:
        """Fetch min and max values for a date column."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text(f"SELECT MIN({_q(column_name)}), MAX({_q(column_name)}) FROM {_q(table_name)}")
                )
                row = result.one()
                if row[0] and row[1]:
                    return f"{row[0]} ... {row[1]}"
            return None
        except Exception as e:
            logger.warning(f"Failed to fetch date range for {table_name}.{column_name}: {e}")
            return None

    def _should_fetch_samples(self, col_type: str) -> bool:
        """
        Determine if sample values should be fetched for a column type.

        Args:
            col_type: String representation of the column type.

        Returns:
            True if the column is a VARCHAR or ENUM with likely low cardinality.
        """
        col_type_upper = col_type.upper()
        return "VARCHAR" in col_type_upper or "ENUM" in col_type_upper

    def _fetch_sample_values(self, table_name: str, column_name: str, max_distinct: int = 20) -> list[str]:
        """
        Fetch distinct sample values for a column if cardinality is low.

        Args:
            table_name: Name of the table.
            column_name: Name of the column.
            max_distinct: Maximum number of distinct values to consider.

        Returns:
            List of distinct sample values, or empty if cardinality is too high.
        """
        try:
            with self.engine.connect() as conn:
                # First check cardinality
                count_result = conn.execute(
                    text(f"SELECT COUNT(DISTINCT {_q(column_name)}) AS cnt FROM {_q(table_name)}")
                )
                count = count_result.scalar()

                if count is not None and count <= max_distinct:
                    result = conn.execute(
                        text(
                            f"SELECT DISTINCT {_q(column_name)} FROM {_q(table_name)} "
                            f"WHERE {_q(column_name)} IS NOT NULL "
                            f"ORDER BY {_q(column_name)} LIMIT {int(max_distinct)}"
                        )
                    )
                    # Sample values end up in LLM prompts: keep them short.
                    return [str(row[0])[:60] for row in result]
            return []
        except Exception as e:
            logger.warning(f"Failed to fetch sample values for {table_name}.{column_name}: {e}")
            return []

    def _get_row_count(self, table_name: str) -> int:
        """
        Get the approximate row count for a table.

        Args:
            table_name: Name of the table.

        Returns:
            Row count (approximate for large tables).
        """
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(f"SELECT COUNT(*) FROM {_q(table_name)}"))
                return result.scalar() or 0
        except Exception as e:
            logger.warning(f"Failed to get row count for {table_name}: {e}")
            return 0

    def _get_embedding_model(self):
        """Shared sentence-transformers model (loaded once per process)."""
        model = get_embedding_model()
        if model is None:
            raise RuntimeError("Embedding model unavailable")
        return model

    def embed_schema(self) -> dict[str, np.ndarray]:
        """
        Embed each table's schema description using sentence-transformers.
        Caches embeddings to disk for fast subsequent loads.

        Returns:
            Dictionary mapping table names to embedding vectors.
        """
        if self._embeddings is not None:
            return self._embeddings

        cache_file = self._cache_file()
        cache_dir = cache_file.parent

        # Try loading from cache
        if cache_file.exists():
            try:
                cached = json.loads(cache_file.read_text())
                self._embeddings = {
                    name: np.array(vec) for name, vec in cached.items()
                }
                logger.info(f"Loaded cached embeddings for {len(self._embeddings)} tables")
                return self._embeddings
            except Exception as e:
                logger.warning(f"Failed to load cached embeddings: {e}")

        # Generate new embeddings
        schema = self.extract_schema()
        model = self._get_embedding_model()

        descriptions = {}
        for table in schema.tables:
            descriptions[table.name] = table.to_schema_description()

        # Batch encode all descriptions
        table_names = list(descriptions.keys())
        texts = [descriptions[name] for name in table_names]
        vectors = model.encode(texts, show_progress_bar=False)

        self._embeddings = {
            name: vec for name, vec in zip(table_names, vectors, strict=True)
        }

        # Cache to disk
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_data = {
            name: vec.tolist() for name, vec in self._embeddings.items()
        }
        cache_file.write_text(json.dumps(cache_data))
        logger.info(f"Cached embeddings for {len(self._embeddings)} tables")

        return self._embeddings

    def filter_relevant_tables(
        self,
        question: str,
        threshold: float = 0.3,
    ) -> list[str]:
        """
        Find tables relevant to a natural language question using cosine similarity
        between the question embedding and table schema embeddings.
        Always includes tables whose names are explicitly mentioned in the question.

        Args:
            question: Natural language question from the user.
            threshold: Minimum cosine similarity to include a table.

        Returns:
            List of relevant table names.
        """
        schema = self.extract_schema()
        all_table_names = [t.name for t in schema.tables]

        # Always include explicitly mentioned tables
        question_lower = question.lower()
        explicit_tables = [
            name for name in all_table_names
            if name.lower() in question_lower
        ]

        try:
            embeddings = self.embed_schema()
            model = self._get_embedding_model()

            # Embed the question
            question_vec = model.encode([question], show_progress_bar=False)[0]

            # Compute cosine similarities
            similarities = {
                table_name: cosine_similarity(question_vec, table_vec)
                for table_name, table_vec in embeddings.items()
            }

            # Filter by threshold
            relevant = [
                name for name, sim in similarities.items()
                if sim >= threshold
            ]

            # Merge with explicit mentions, then add the tables they reference
            # through foreign keys so the model can write the JOINs it needs.
            selected = set(relevant + explicit_tables)
            for table in schema.tables:
                if table.name in selected:
                    for fk in table.foreign_keys:
                        if fk.referred_table in all_table_names:
                            selected.add(fk.referred_table)
            result = sorted(selected)

            # If nothing matched, return all tables as fallback
            if not result:
                logger.warning(
                    f"No tables above threshold {threshold} for question: '{question}'. "
                    "Returning all tables."
                )
                return all_table_names

            logger.info(
                f"Filtered tables for '{question[:50]}...': {result} "
                f"(similarities: {dict((k, round(v, 3)) for k, v in similarities.items())})"
            )
            return result

        except Exception as e:
            logger.warning(f"Embedding-based filtering failed: {e}. Returning all tables.")
            return all_table_names

    def invalidate_cache(self) -> None:
        """Clear all cached schema and embedding data."""
        try:
            cache_file = self._cache_file()
            if cache_file.exists():
                cache_file.unlink()
        except Exception as e:
            logger.warning(f"Could not remove embedding cache: {e}")
        self._schema_context = None
        self._embeddings = None
        logger.info("Schema and embedding caches invalidated")
