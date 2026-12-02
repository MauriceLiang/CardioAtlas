from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints

_CANONICAL_ID_PATTERN = r"^[a-z]+(\.[a-z0-9_]+)+$"
_SCENE_ID_PATTERN = r"^scene\.[a-z0-9_]+$"

CanonicalId = Annotated[str, StringConstraints(pattern=_CANONICAL_ID_PATTERN)]
SceneId = Annotated[str, StringConstraints(pattern=_SCENE_ID_PATTERN)]
T = TypeVar("T")


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EntityKind(StrEnum):
    ANATOMY = "anatomy"
    CONDITION = "condition"
    MECHANISM = "mechanism"
    SYMPTOM = "symptom"
    RISK_FACTOR = "risk_factor"
    TREATMENT = "treatment"


class ReviewStatus(StrEnum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    APPROVED = "approved"
    DEPRECATED = "deprecated"


class RenderMode(StrEnum):
    MESH = "mesh"
    DIAGRAM = "diagram"
    NONE = "none"


class RelationType(StrEnum):
    PART_OF = "PART_OF"
    SUPPLIES = "SUPPLIES"
    MAY_CONTRIBUTE_TO = "MAY_CONTRIBUTE_TO"
    MAY_PRESENT_WITH = "MAY_PRESENT_WITH"
    ILLUSTRATED_BY = "ILLUSTRATED_BY"
    SUPPORTED_BY = "SUPPORTED_BY"
    ABOUT = "ABOUT"


class Entity(StrictContract):
    id: CanonicalId
    kind: EntityKind
    zhName: str
    enName: str = Field(default=None)
    summary: str = Field(default=None)
    sourceIds: list[CanonicalId] = Field(min_length=1)
    renderMode: RenderMode
    visualSceneId: SceneId = Field(default=None)
    reviewStatus: ReviewStatus
    revision: str = Field(default=None)
    aliases: list[str] = Field(default=None)


class SourceRecord(StrictContract):
    id: CanonicalId
    title: str
    url: HttpUrl
    licenseNote: str
    checkedAt: date
    reviewStatus: ReviewStatus
    revision: str


class KnowledgeChunk(StrictContract):
    chunkId: CanonicalId
    sourceId: CanonicalId
    statementIds: list[CanonicalId] = Field(min_length=1)
    title: str = Field(min_length=1, max_length=200)
    url: HttpUrl
    textZh: str = Field(min_length=1, max_length=2000)
    entityIds: list[CanonicalId] = Field(default_factory=list, max_length=20)
    reviewStatus: ReviewStatus
    licenseNote: str = Field(min_length=1, max_length=500)
    checkedAt: date
    revision: str = Field(min_length=1, max_length=40)


class StatementRecord(StrictContract):
    id: CanonicalId
    textZh: str = Field(min_length=1)
    sourceIds: list[CanonicalId] = Field(min_length=1)
    checkedAt: date
    reviewStatus: ReviewStatus
    revision: str
    reviewer: str | None = None


class PublicSource(StrictContract):
    model_config = ConfigDict(extra="allow")

    id: CanonicalId
    title: str
    url: HttpUrl
    licenseNote: str
    checkedAt: str = Field(default=None)


class GraphNode(StrictContract):
    model_config = ConfigDict(extra="allow")

    id: CanonicalId
    kind: EntityKind
    label: str
    renderMode: RenderMode = Field(default=None)


class GraphEdge(StrictContract):
    id: CanonicalId
    fromId: CanonicalId
    toId: CanonicalId
    type: RelationType
    statementId: CanonicalId
    sourceIds: list[CanonicalId]


class GraphViewData(StrictContract):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    sources: list[PublicSource]
    graphVersion: str


class GraphPathData(StrictContract):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    found: bool


class GraphStatsData(StrictContract):
    entityCount: int = Field(ge=0)
    relationCount: int = Field(ge=0)
    sourceCount: int = Field(ge=0)
    graphVersion: str


class CatalogListData(StrictContract):
    items: list[Entity]
    total: int = Field(ge=0)
    page: int = Field(ge=1)


class SymptomListData(StrictContract):
    items: list[Entity]
    safetyNotice: str


class MechanismListData(StrictContract):
    items: list[Entity]


class PresentationTopicSummary(StrictContract):
    id: str
    title: str
    revision: str
    purpose: str | None = None


class TopicListData(StrictContract):
    items: list[PresentationTopicSummary]


class CourseEducationSection(StrictContract):
    heading: str = Field(min_length=1, max_length=80)
    paragraphs: list[str] = Field(min_length=1, max_length=5)


class CourseEducationData(StrictContract):
    revision: str = Field(min_length=1, max_length=40)
    checkedAt: date
    sourceIds: list[CanonicalId] = Field(min_length=1)
    sections: list[CourseEducationSection] = Field(min_length=2, max_length=6)


class EntityData(StrictContract):
    entity: Entity
    sourceIds: list[CanonicalId]
    visual: dict[str, object]
    courseEducation: CourseEducationData | None = Field(default=None)


class SourceListData(StrictContract):
    items: list[PublicSource]


class VisualMeshMapping(StrictContract):
    entityId: CanonicalId
    meshNames: list[str]
    renderMode: RenderMode


class VisualManifestData(StrictContract):
    assetVersion: str
    meshMappings: list[VisualMeshMapping]
    sceneIds: list[SceneId]
    license: str


class MeshEducationData(StrictContract):
    sourceConceptId: str = Field(pattern=r"^(UBERON|FMA):\d+$")
    title: str = Field(min_length=1, max_length=120)
    textZh: str = Field(min_length=1, max_length=1000)
    sourceIds: list[CanonicalId] = Field(min_length=1)
    sources: list[PublicSource] = Field(min_length=1)
    disclaimer: str = Field(min_length=1, max_length=300)


class Relation(StrictContract):
    id: CanonicalId
    fromId: CanonicalId
    toId: CanonicalId
    type: RelationType
    statementId: CanonicalId
    sourceIds: list[CanonicalId] = Field(min_length=1)
    reviewStatus: ReviewStatus
    revision: str = Field(default=None)


class VisualActionType(StrEnum):
    FOCUS_MESH = "focus_mesh"
    HIGHLIGHT_MESH = "highlight_mesh"
    OPEN_MECHANISM = "open_mechanism"
    SHOW_DIAGRAM = "show_diagram"
    NONE = "none"


class VisualAction(StrictContract):
    type: VisualActionType
    targetId: CanonicalId
    sceneId: SceneId = Field(default=None)
    parameters: dict[str, str] = Field(default=None)
    reviewed: bool = Field(default=None)


class SymptomAssociationData(StrictContract):
    symptom: Entity
    graph: GraphViewData
    explanations: list[str]
    nonDiagnostic: Literal[True]


class SceneStep(StrictContract):
    model_config = ConfigDict(extra="allow")

    stepId: str
    label: str
    visualAction: VisualAction
    sourceIds: list[str]


class SceneData(StrictContract):
    sceneId: str
    kind: str
    disclaimer: str
    steps: list[SceneStep]


class MechanismData(StrictContract):
    entity: Entity
    scene: SceneData
    steps: list[SceneStep]
    sourceIds: list[str]
    limitations: list[str]


class PresentationStep(StrictContract):
    id: str
    factIds: list[str]
    text: str
    sourceIds: list[str]
    visualAction: VisualAction


class PresentationTopicData(StrictContract):
    id: str
    revision: str
    title: str
    audience: Literal["patient", "professional"]
    steps: list[PresentationStep]
    teachBackQuestions: list[str]
    sourceIds: list[str]
    disclaimer: str


class HandoutSection(StrictContract):
    heading: str
    body: str


class HandoutData(StrictContract):
    title: str
    summary: str
    sections: list[HandoutSection]
    sources: list[PublicSource]
    revision: str
    disclaimer: str


class RetrievalRequest(StrictContract):
    query: str = Field(min_length=1, max_length=500)
    entityIds: list[CanonicalId] = Field(default_factory=list, max_length=20)
    topK: int = Field(default=6, ge=1, le=10)


class Evidence(StrictContract):
    model_config = ConfigDict(extra="allow")

    chunkId: CanonicalId
    sourceId: CanonicalId
    title: str | None = None
    sourceTitle: str | None = None
    sourceCheckedAt: str | None = None
    sourceRevision: str | None = None
    sourceLicenseNote: str | None = None
    url: HttpUrl
    passage: str
    score: float
    matchedModes: list[Literal["lexical", "vector", "graph"]] = Field(default_factory=list)
    statementIds: list[CanonicalId] = Field(min_length=1)
    entityIds: list[CanonicalId] = Field(default_factory=list)


class EvidenceListData(StrictContract):
    items: list[Evidence]
    queryMode: Literal["hybrid", "lexical_only", "vector_only", "unavailable"]
    indexVersion: str


class ExplainRequest(StrictContract):
    question: str = Field(min_length=1, max_length=500)
    contextEntityId: CanonicalId | None = None
    audience: Literal["student", "professional", "patient"] = "student"


class ExplainCitation(StrictContract):
    sourceId: CanonicalId
    chunkId: CanonicalId
    statementIds: list[CanonicalId] = Field(min_length=1)
    url: HttpUrl | None = None


class ExplainResult(StrictContract):
    status: Literal["ok", "degraded", "blocked", "insufficient_evidence"]
    answerMode: Literal["model", "excerpt", "blocked", "none", "clarification"]
    answer: str
    citations: list[ExplainCitation]
    evidence: list[Evidence]
    queryMode: Literal["hybrid", "lexical_only", "vector_only", "unavailable"]
    indexVersion: str
    visualActions: list[VisualAction]
    relatedEntityIds: list[CanonicalId]
    safetyNotice: str
    subgraph: GraphViewData | None = None


class ChatMessage(StrictContract):
    id: str = Field(min_length=1, max_length=128)
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)
    status: Literal["pending", "completed", "cancelled", "failed"]
    intent: str = Field(min_length=1, max_length=48)
    createdAt: datetime
    revision: int = Field(default=1, ge=1)
    snapshot: ExplainResult | None = None


class ChatSessionSummary(StrictContract):
    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=120)
    createdAt: datetime
    updatedAt: datetime
    version: int = Field(ge=0)
    persist: bool = False


class ChatSessionData(ChatSessionSummary):
    messages: list[ChatMessage] = Field(max_length=80)


class ChatSessionResponse(StrictContract):
    session: ChatSessionData


class ChatSessionListData(StrictContract):
    sessions: list[ChatSessionSummary]


class ChatSessionListResponse(StrictContract):
    sessions: list[ChatSessionSummary]


class ChatSessionDeleted(StrictContract):
    deleted: bool


class ChatSessionCancelResult(StrictContract):
    cancelled: bool


class CreateChatSessionRequest(StrictContract):
    title: str | None = Field(default=None, max_length=120)


class RenameChatSessionRequest(StrictContract):
    title: str = Field(min_length=1, max_length=120)


class ChatTurnRequest(StrictContract):
    clientMessageId: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    content: str = Field(min_length=1, max_length=4000)
    expectedVersion: int = Field(ge=0)
    webMode: bool = False


class ChatCancelRequest(StrictContract):
    requestId: str = Field(min_length=1, max_length=64)


class ErrorCode(StrEnum):
    INVALID_INPUT = "INVALID_INPUT"
    NOT_FOUND = "NOT_FOUND"
    CONTENT_NOT_APPROVED = "CONTENT_NOT_APPROVED"
    GRAPH_UNAVAILABLE = "GRAPH_UNAVAILABLE"
    INDEX_UNAVAILABLE = "INDEX_UNAVAILABLE"
    LLM_UNAVAILABLE = "LLM_UNAVAILABLE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    CONFLICT = "CONFLICT"
    ASSET_NOT_VERIFIED = "ASSET_NOT_VERIFIED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class Meta(StrictContract):
    request_id: str
    schema_version: Literal["1.3.0"]


class HealthData(StrictContract):
    status: Literal["ok", "degraded", "unavailable"]
    services: dict[str, str]
    versions: dict[str, str]


class SuccessEnvelope(StrictContract, Generic[T]):
    data: T
    meta: Meta


class ErrorBody(StrictContract):
    code: ErrorCode
    message: str
    details: dict[str, object] = Field(default_factory=dict)


class FailureEnvelope(StrictContract):
    error: ErrorBody
    meta: Meta
