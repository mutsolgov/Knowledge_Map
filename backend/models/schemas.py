"""Pydantic schemas for the application."""

from pydantic import BaseModel, Field
from typing import Optional, Any
from enum import Enum
from datetime import datetime


# ============== Enums ==============

class EntityType(str, Enum):
    MATERIAL = "Material"
    PROCESS = "Process"
    EQUIPMENT = "Equipment"
    PROPERTY = "Property"
    EXPERIMENT = "Experiment"
    PUBLICATION = "Publication"
    EXPERT = "Expert"
    FACILITY = "Facility"
    CONCLUSION = "Conclusion"
    GEOGRAPHY = "Geography"


class RelationType(str, Enum):
    USES_MATERIAL = "USES_MATERIAL"
    PRODUCES_OUTPUT = "PRODUCES_OUTPUT"
    OPERATES_AT_CONDITION = "OPERATES_AT_CONDITION"
    DESCRIBED_IN = "DESCRIBED_IN"
    AUTHORED_BY = "AUTHORED_BY"
    EXPERT_IN = "EXPERT_IN"
    APPLIED_AT = "APPLIED_AT"
    REQUIRES_EQUIPMENT = "REQUIRES_EQUIPMENT"
    VALIDATED_BY = "VALIDATED_BY"
    CONTRADICTS = "CONTRADICTS"
    LOCATED_IN = "LOCATED_IN"
    RELATED_TO = "RELATED_TO"
    HAS_PROPERTY = "HAS_PROPERTY"
    PART_OF = "PART_OF"
    SHOWED_EFFECT = "SHOWED_EFFECT"


class DocumentType(str, Enum):
    REVIEW = "обзор"
    ARTICLE = "статья"
    REPORT = "доклад"
    CONFERENCE = "материалы конференции"
    JOURNAL = "журнал"
    PATENT = "патент"
    THESIS = "диссертация"


class ConfidenceLevel(str, Enum):
    HIGH = "высокий"
    MEDIUM = "средний"
    LOW = "низкий"
    UNVERIFIED = "не верифицировано"


class Geography(str, Enum):
    RUSSIA = "Россия"
    INTERNATIONAL = "Зарубежный"
    BOTH = "Оба"


# ============== Document Schemas ==============

class DocumentMetadata(BaseModel):
    """Metadata extracted from a document."""
    filename: str
    filepath: str
    doc_type: DocumentType = DocumentType.ARTICLE
    category: str = ""  # Обзоры, Статьи, etc.
    title: str = ""
    authors: list[str] = Field(default_factory=list)
    year: Optional[int] = None
    language: str = "ru"
    geography: Geography = Geography.BOTH
    file_size: int = 0
    page_count: int = 0


class TextChunk(BaseModel):
    """A chunk of text from a document."""
    doc_id: str
    chunk_id: str
    text: str
    page_number: Optional[int] = None
    chunk_index: int = 0
    metadata: DocumentMetadata


# ============== Entity Schemas ==============

class ExtractedEntity(BaseModel):
    """An entity extracted from text."""
    name: str
    name_en: Optional[str] = None
    entity_type: EntityType
    properties: dict = Field(default_factory=dict)
    source_doc_id: str = ""
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM


class ExtractedRelation(BaseModel):
    """A relation between entities."""
    source_entity: str
    target_entity: str
    relation_type: RelationType
    properties: dict = Field(default_factory=dict)
    source_doc_id: str = ""


class NumericalConstraint(BaseModel):
    """A numerical constraint extracted from text."""
    parameter: str
    value: Optional[Any] = None
    value_min: Optional[Any] = None
    value_max: Optional[Any] = None
    unit: str = ""
    operator: str = "="  # =, <, >, <=, >=, range


class ExtractionResult(BaseModel):
    """Result of entity/relation extraction from a chunk."""
    entities: list[ExtractedEntity] = Field(default_factory=list)
    relations: list[ExtractedRelation] = Field(default_factory=list)
    numerical_constraints: list[NumericalConstraint] = Field(default_factory=list)
    summary: str = ""


# ============== Query Schemas ==============

class SearchQuery(BaseModel):
    """User search query."""
    text: str
    filters: dict = Field(default_factory=dict)
    entity_types: list[EntityType] = Field(default_factory=list)
    geography: Optional[Geography] = None
    year_from: Optional[int] = None
    year_to: Optional[int] = None
    numerical_constraints: list[NumericalConstraint] = Field(default_factory=list)
    limit: int = 20


class SearchResult(BaseModel):
    """A single search result."""
    id: str
    title: str
    text: str
    score: float = 0.0
    source: str = ""
    doc_type: str = ""
    year: Optional[int] = None
    entities: list[ExtractedEntity] = Field(default_factory=list)
    relations: list[ExtractedRelation] = Field(default_factory=list)


class SearchResponse(BaseModel):
    """Full search response."""
    query: str
    answer: str = ""
    results: list[SearchResult] = Field(default_factory=list)
    entities_found: list[dict] = Field(default_factory=list)
    graph_data: dict = Field(default_factory=dict)
    total_results: int = 0
    processing_time: float = 0.0


# ============== Graph Schemas ==============

class GraphNode(BaseModel):
    """Node in the knowledge graph."""
    id: str
    label: str
    entity_type: EntityType
    properties: dict = Field(default_factory=dict)


class GraphEdge(BaseModel):
    """Edge in the knowledge graph."""
    source: str
    target: str
    relation_type: RelationType
    properties: dict = Field(default_factory=dict)


class GraphData(BaseModel):
    """Graph data for visualization."""
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)


# ============== API Response Schemas ==============

class DocumentUploadResponse(BaseModel):
    """Response after document upload."""
    doc_id: str
    filename: str
    chunks_count: int
    entities_count: int
    relations_count: int
    status: str = "processed"


class StatsResponse(BaseModel):
    """Dashboard statistics."""
    total_documents: int = 0
    total_entities: int = 0
    total_relations: int = 0
    total_chunks: int = 0
    entities_by_type: dict = Field(default_factory=dict)
    documents_by_type: dict = Field(default_factory=dict)
    documents_by_year: dict = Field(default_factory=dict)
    top_materials: list[dict] = Field(default_factory=list)
    top_processes: list[dict] = Field(default_factory=list)
    knowledge_gaps: list[dict] = Field(default_factory=list)


class ProcessingStatus(BaseModel):
    """Status of batch processing."""
    total_files: int = 0
    processed_files: int = 0
    failed_files: int = 0
    current_file: str = ""
    status: str = "idle"  # idle, processing, completed, error
    errors: list[str] = Field(default_factory=list)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
