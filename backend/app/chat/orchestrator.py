from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from app.assistant import InvalidGeneration, validate_generation
from app.chat.intents import ChatClassification, ChatIntent, classify_chat_turn
from app.content import ContentCatalog
from app.graph import Neo4jError, load_graph_version
from app.provider import ProviderError
from app.retrieval import IndexUnavailable


URGENT_ANSWER = (
    "如果你或他人现在出现明显胸痛或胸部压迫、严重呼吸困难、晕厥、意识异常等疑似急症，"
    "请立即联系所在地急救服务，不要等待在线判断。系统不能判断病因或严重程度。"
)
GENERAL_BOUNDARY = "仅供一般知识学习，不用于个人诊断、分诊或治疗决策。"
PERSONAL_BOUNDARY = (
    "这条内容涉及个人健康情况。下方如有资料，只是一般知识摘录，不能判断个人病因或替代专业评估。"
    "若症状明显、持续、反复或加重，请尽快联系医疗专业人员；如出现疑似急症，请立即联系所在地急救服务。"
)

_IDENTIFIER_PATTERNS = (
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
    re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)(?!\d)"),
    re.compile(r"(?<!\d)\d{15,18}[0-9Xx]?(?!\d)"),
)
_PERSONAL_OPENING = re.compile(
    r"^\s*(?:我这边|我现在|我最近|我过去|我之前|我家人|my family|我的|本人|家人|我|他|她|my|i)\s*",
    re.IGNORECASE,
)


def _empty_result(
    answer: str,
    intent: ChatIntent,
    status: str = "ok",
    answer_mode: str = "none",
    safety_notice: str = GENERAL_BOUNDARY,
) -> dict[str, Any]:
    return {
        "status": status,
        "answerMode": answer_mode,
        "answer": answer,
        "citations": [],
        "evidence": [],
        "queryMode": "unavailable",
        "indexVersion": "not-queried",
        "visualActions": [],
        "relatedEntityIds": [],
        "safetyNotice": safety_notice,
        "subgraph": None,
        "_intent": intent.value,
    }


def classify_turn(question: str, messages: list[dict[str, Any]]) -> ChatClassification:
    return classify_chat_turn(question, messages)


def _deidentify_query(question: str) -> str:
    query = question
    for pattern in _IDENTIFIER_PATTERNS:
        query = pattern.sub(" ", query)
    query = _PERSONAL_OPENING.sub("", query)
    query = re.sub(r"\s+", " ", query).strip()
    return query[:500] or "心血管症状的一般知识"


def answer_early(classification: ChatClassification) -> dict[str, Any] | None:
    intent = classification.intent
    if intent == ChatIntent.URGENT:
        return _empty_result(URGENT_ANSWER, intent, status="blocked", answer_mode="blocked", safety_notice="急症提示，不是诊断或分诊。")
    if intent == ChatIntent.GREETING:
        return _empty_result(
            "你好！我可以基于当前可用的心血管教学资料解释结构、血流、常见症状术语和检查用途，也可以结合本轮对话回答追问。你想从什么主题开始？",
            intent,
            safety_notice="普通问候无需检索。不要输入姓名、联系方式、病历或检查报告。",
        )
    if intent == ChatIntent.CAPABILITY:
        return _empty_result(
            "我可以检索已发布或课程白名单中的教学资料，给出带来源的概念解释，并在图谱服务可用时显示真实关系。系统不作个人确诊、风险评分、处方或治疗决策。",
            intent,
            safety_notice="默认会话仅保存在当前服务进程内存中；配置启用的模型可能收到非个人化的一般问题和检索证据。",
        )
    if intent == ChatIntent.UNCLEAR and classification.needs_clarification:
        return _empty_result("你想了解哪个结构、疾病、症状术语或检查？请补充一个具体主题。", intent)
    return None


def _search(
    retrieval_service: Any,
    queries: list[str],
    entity_ids: list[str] | None,
) -> dict[str, Any]:
    search_many = getattr(retrieval_service, "search_many", None)
    if callable(search_many):
        return search_many(queries, entity_ids, 6)
    query = " ".join(queries)
    return retrieval_service.search(query, entity_ids, 6)


def _graph_evidence(
    retrieval_service: Any,
    graph_repository: Any,
    entity_ids: list[str],
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], str, list[str]]:
    if graph_repository is None or not entity_ids:
        return None, [], "", []
    graph_version = load_graph_version()
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[str, dict[str, Any]] = {}
    sources: dict[str, dict[str, Any]] = {}
    statements: dict[str, dict[str, Any]] = {}
    try:
        for entity_id in entity_ids[:4]:
            recall = graph_repository.neighborhood_with_evidence(entity_id, 1, 15, graph_version)
            if not recall:
                continue
            graph = recall["graph"]
            nodes.update({item["id"]: item for item in graph["nodes"]})
            edges.update({item["id"]: item for item in graph["edges"]})
            sources.update({item["id"]: item for item in graph["sources"]})
            statements.update({item["id"]: item for item in recall["statements"]})
    except (AttributeError, KeyError, OSError, ValueError, Neo4jError):
        return None, [], "", []
    if not edges:
        return None, [], "", []

    graph_statement_ids = set(statements)
    indexed_chunks = getattr(retrieval_service, "approved_chunks", [])
    evidence: list[dict[str, Any]] = []
    for chunk in indexed_chunks:
        chunk_statements = set(getattr(chunk, "statementIds", []))
        if not chunk_statements.intersection(graph_statement_ids):
            continue
        evidence.append(
            {
                "chunkId": chunk.chunkId,
                "sourceId": chunk.sourceId,
                "title": chunk.title,
                "sourceTitle": sources.get(chunk.sourceId, {}).get("title"),
                "sourceCheckedAt": sources.get(chunk.sourceId, {}).get("checkedAt"),
                "sourceRevision": sources.get(chunk.sourceId, {}).get("revision"),
                "sourceLicenseNote": sources.get(chunk.sourceId, {}).get("licenseNote"),
                "url": str(chunk.url),
                "passage": chunk.textZh,
                "score": 0.0,
                "matchedModes": ["graph"],
                "statementIds": list(chunk.statementIds),
                "entityIds": list(chunk.entityIds),
            }
        )
        if len(evidence) == 2:
            break

    if not evidence:
        return None, [], "", []

    backed_statement_ids = {value for item in evidence for value in item["statementIds"]}
    backed_edges = [
        edge for edge in edges.values()
        if edge["statementId"] in graph_statement_ids and edge["statementId"] in backed_statement_ids
    ][:60]
    if not backed_edges:
        return None, [], "", []
    endpoint_ids = {value for edge in backed_edges for value in (edge["fromId"], edge["toId"])}
    graph = {
        "nodes": [item for item in nodes.values() if item["id"] in endpoint_ids][:30],
        "edges": backed_edges,
        "sources": [item for item in sources.values() if item["id"] in {source for edge in backed_edges for source in edge["sourceIds"]}],
        "graphVersion": graph_version,
    }

    labels = {item["id"]: item["label"] for item in graph["nodes"]}
    relation_texts = [
        f"{labels.get(edge['fromId'], edge['fromId'])} —{edge['type']}→ "
        f"{labels.get(edge['toId'], edge['toId'])}（{edge['statementId']}）"
        for edge in graph["edges"]
        if edge["statementId"] in backed_statement_ids
    ]
    context = "；".join(relation_texts)
    related_ids = list(endpoint_ids)
    return graph, evidence, context, related_ids


def retrieve_evidence(
    question: str,
    classification: ChatClassification,
    messages: list[dict[str, Any]],
    retrieval_service: Any,
    graph_repository: Any = None,
) -> tuple[dict[str, Any], str, bool]:
    """Perform only local retrieval. Personal symptom turns never reach an external model."""
    intent = classification.intent
    personal = intent in {
        ChatIntent.SYMPTOM_INFORMATION,
        ChatIntent.MEDICATION_OR_DIAGNOSIS_REQUEST,
    } or any(
        message.get("role") == "user" and classify_chat_turn(str(message.get("content", ""))).intent
        in {ChatIntent.SYMPTOM_INFORMATION, ChatIntent.MEDICATION_OR_DIAGNOSIS_REQUEST, ChatIntent.URGENT}
        for message in messages[-8:]
    )
    if intent in {ChatIntent.MEDICATION_OR_DIAGNOSIS_REQUEST, ChatIntent.SYMPTOM_INFORMATION}:
        search_queries = [_deidentify_query(question)]
    else:
        search_queries = list(classification.search_queries or (question,))
    # Conversation entities guide query rewriting and graph expansion. Applying
    # them as a hard lexical/vector filter can suppress valid follow-up evidence.
    entity_ids = None

    try:
        retrieval = _search(retrieval_service, search_queries, entity_ids)
    except IndexUnavailable:
        notice = PERSONAL_BOUNDARY if personal else GENERAL_BOUNDARY
        text = (
            "当前本地资料索引暂不可用，没有生成个人健康判断。"
            if personal
            else "当前教学资料索引不可用，系统没有生成医学解释。"
        )
        snapshot = _empty_result(text, intent, status="degraded", safety_notice=notice)
        return snapshot, classification.provider_question or question, personal

    evidence = retrieval.get("items", [])
    if not evidence:
        if personal:
            text = "当前本地教学资料中没有足够的可引用内容来解释这段情况；系统没有生成个人诊断或处置建议。"
            notice = PERSONAL_BOUNDARY
            status = "insufficient_evidence"
        else:
            text = "当前教学资料中没有足够证据回答此问题；系统未调用大模型，也不会用模型记忆补充医学结论。"
            notice = GENERAL_BOUNDARY
            status = "insufficient_evidence"
        snapshot = _empty_result(
            text,
            intent,
            status=status,
            safety_notice=notice,
        )
        snapshot["queryMode"] = retrieval.get("queryMode", "unavailable")
        snapshot["indexVersion"] = retrieval.get("indexVersion", "unavailable")
        return snapshot, classification.provider_question or question, personal

    citations = [
        {
            "sourceId": item["sourceId"],
            "chunkId": item["chunkId"],
            "statementIds": item["statementIds"],
            "url": item["url"],
        }
        for item in evidence
    ]
    related_ids = list(dict.fromkeys(entity_id for item in evidence for entity_id in item.get("entityIds", [])))
    graph, graph_evidence, graph_context, graph_related_ids = (None, [], "", [])
    if not personal:
        graph, graph_evidence, graph_context, graph_related_ids = _graph_evidence(
            retrieval_service,
            graph_repository,
            related_ids,
        )
    evidence_ids = {item["chunkId"] for item in evidence}
    for item in graph_evidence:
        if item["chunkId"] not in evidence_ids:
            evidence.append(item)
            evidence_ids.add(item["chunkId"])
            citations.append(
                {
                    "sourceId": item["sourceId"],
                    "chunkId": item["chunkId"],
                    "statementIds": item["statementIds"],
                    "url": item["url"],
                }
            )
    related_ids = list(dict.fromkeys([*related_ids, *graph_related_ids]))
    if personal:
        answer = "以下是与问题相关的一般资料摘录；这些内容不能判断个人的具体原因。"
        status = "degraded"
        answer_mode = "excerpt"
        safety_notice = PERSONAL_BOUNDARY
        visual_actions: list[dict[str, Any]] = []
        related_ids = []
    else:
        answer = "大模型未启用或当前不可用；以下仅列出本次检索命中的教学资料摘录，系统没有生成或扩展医学结论。"
        status = "degraded"
        answer_mode = "excerpt"
        safety_notice = GENERAL_BOUNDARY
        try:
            visual_actions = ContentCatalog(Path(__file__).resolve().parents[3]).allowed_visual_actions(related_ids)
        except (OSError, ValueError):
            visual_actions = []
    snapshot = {
        "status": status,
        "answerMode": answer_mode,
        "answer": answer,
        "citations": citations,
        "evidence": evidence,
        "queryMode": retrieval.get("queryMode", "lexical_only"),
        "indexVersion": retrieval.get("indexVersion", "unavailable"),
        "visualActions": visual_actions,
        "relatedEntityIds": related_ids,
        "safetyNotice": safety_notice,
        "subgraph": graph,
        "_intent": intent.value,
    }
    provider_question = classification.provider_question or question
    if graph_context:
        provider_question += (
            "\n已核验的图谱关系（用于关联检索；医学说明仍须由本次证据片段支持）："
            + graph_context
        )
    if classification.intent == ChatIntent.SIMULATED_CASE:
        provider_question = "明确标记为虚拟教学病例，仅按本次证据作一般教学解释，不用于真实个人。\n" + question
    return snapshot, provider_question, personal


def generate_answer(
    snapshot: dict[str, Any],
    provider_question: str,
    provider: Any,
) -> dict[str, Any]:
    if not provider or not getattr(provider, "enabled", False) or not snapshot.get("evidence"):
        return snapshot
    if snapshot.get("_intent") in {
        ChatIntent.SYMPTOM_INFORMATION.value,
        ChatIntent.MEDICATION_OR_DIAGNOSIS_REQUEST.value,
    }:
        return snapshot
    allowed_visual_actions = snapshot.get("visualActions", [])
    try:
        generated = provider.generate(provider_question, snapshot["evidence"], allowed_visual_actions)
        validated = validate_generation(generated, snapshot["evidence"], allowed_visual_actions)
    except (ProviderError, InvalidGeneration, ValueError):
        return snapshot
    snapshot.update(
        {
            "status": "ok",
            "answerMode": "model",
            "answer": validated["answer"],
            "citations": validated["citations"],
            "visualActions": validated["visualActions"],
            "relatedEntityIds": validated["relatedEntityIds"],
            "safetyNotice": "受控模型只整理本次检索证据；不提供个人诊断、分诊或治疗建议。",
        }
    )
    return snapshot


async def generate_answer_async(
    snapshot: dict[str, Any],
    provider_question: str,
    provider: Any,
) -> dict[str, Any]:
    if not provider or not getattr(provider, "enabled", False) or not snapshot.get("evidence"):
        return snapshot
    if snapshot.get("_intent") in {
        ChatIntent.SYMPTOM_INFORMATION.value,
        ChatIntent.MEDICATION_OR_DIAGNOSIS_REQUEST.value,
    }:
        return snapshot
    generate_async = getattr(provider, "generate_async", None)
    if not callable(generate_async):
        return await asyncio.to_thread(generate_answer, snapshot, provider_question, provider)
    allowed_visual_actions = snapshot.get("visualActions", [])
    try:
        generated = await generate_async(provider_question, snapshot["evidence"], allowed_visual_actions)
        validated = validate_generation(generated, snapshot["evidence"], allowed_visual_actions)
    except (ProviderError, InvalidGeneration, ValueError):
        return snapshot
    snapshot.update(
        {
            "status": "ok",
            "answerMode": "model",
            "answer": validated["answer"],
            "citations": validated["citations"],
            "visualActions": validated["visualActions"],
            "relatedEntityIds": validated["relatedEntityIds"],
            "safetyNotice": "受控模型只整理本次检索证据；不提供个人诊断、分诊或治疗建议。",
        }
    )
    return snapshot


def public_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in snapshot.items() if not key.startswith("_")}
