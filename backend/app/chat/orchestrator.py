from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.assistant import InvalidGeneration, validate_generation
from app.chat.clarification import build_clarification_text
from app.chat.intents import ChatClassification, ChatIntent, classify_chat_turn
from app.content import ContentCatalog
from app.graph import Neo4jError, load_graph_version
from app.provider import GeneratedAnswer, GeneratedAnswerPart, ProviderError
from app.retrieval import IndexUnavailable


logger = logging.getLogger(__name__)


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
            "你好！我是冠心病专病知识智能服务平台助手，可以基于当前可用的冠心病教学资料解释心脏结构、冠状动脉血流、相关症状术语和检查用途，也可以结合本轮对话回答追问。你想从什么主题开始？",
            intent,
            safety_notice="普通问候无需检索。不要输入姓名、联系方式、病历或检查报告。",
        )
    if intent == ChatIntent.CAPABILITY:
        return _empty_result(
            "我是冠心病专病知识智能服务平台助手，可以检索已发布的冠心病教学资料，提供带来源的知识解释，并在图谱服务可用时展示有来源支持的关系。我不作个人确诊、分诊、风险评分、处方或治疗决策。",
            intent,
            safety_notice="一般知识会话保存在本机数据库，可以删除；请勿输入个人健康或身份信息。",
        )
    if intent == ChatIntent.OUT_OF_SCOPE:
        return _empty_result(
            "这个平台专注于冠心病健康宣教，不能评估这类症状或判断个人原因。你可以改问冠心病相关的结构、血流、症状术语或检查知识。若症状突然出现、明显严重、持续加重或伴意识异常，请立即联系所在地急救服务，不要等待在线判断；其他担忧请咨询医疗专业人员。",
            intent,
            status="insufficient_evidence",
            safety_notice="平台范围仅限冠心病健康知识学习，不提供其他症状评估、个人诊断或治疗建议。",
        )
    if intent == ChatIntent.UNCLEAR and classification.needs_clarification:
        return _empty_result("你想了解哪个结构、疾病、症状术语或检查？请补充一个具体主题。", intent)
    return None


async def answer_clarification(
    classification: ChatClassification,
    question: str,
    provider: Any = None,
    on_delta: Callable[[str], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    """Ask the configured model for validated follow-up questions; never diagnose."""
    description = classification.symptom_description or question
    text = await build_clarification_text(description, provider, on_delta)
    return _empty_result(
        text,
        classification.intent,
        status="ok",
        answer_mode="clarification",
        safety_notice="当前只补充信息，没有生成医学结论，也不能替代医生判断。",
    )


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


_FEATURE_RULES = (
    (r"压迫|压着", "压迫感"),
    (r"刺痛", "针刺感"),
    (r"烧灼", "烧灼感"),
    (r"绞痛", "绞痛"),
    (r"发闷|闷", "发闷"),
    (r"心慌|心悸", "心慌/心悸"),
    (r"胸骨", "胸骨后"),
    (r"左侧|心前区|心口", "心前区"),
    (r"放射|手臂|肩膀|肩背|下颌|后背", "向肩臂/下颌/背部放射"),
    (r"呼吸困难|气短|气促|喘", "伴呼吸困难"),
    (r"冷汗|出汗", "伴出汗"),
    (r"恶心|想吐", "伴恶心"),
    (r"头晕|晕厥|昏", "伴头晕/晕厥"),
)
_TOPIC_PRIORITY = (
    re.compile(r"心绞痛|angina"),
    re.compile(r"症状|表现|spectrum|symptom|variation"),
    re.compile(r"其他原因|other_causes"),
    re.compile(r"检查|评估|test|diagnosis|imaging"),
    re.compile(r"急症|紧急|urgent"),
)


def _mentioned(description: str, pattern: str) -> bool:
    for match in re.finditer(pattern, description):
        if not re.search(r"(?:没有|无|不|未|否认).{0,2}$", description[max(0, match.start() - 4):match.start()]):
            return True
    return False


def _described_features(description: str) -> list[str]:
    features: list[str] = []
    for pattern, phrase in _FEATURE_RULES:
        if _mentioned(description, pattern) and phrase not in features:
            features.append(phrase)
    duration = re.search(r"(\d+)\s*(分钟|小时|天|周|个月|年)", description)
    if duration:
        features.append(f"约{duration.group(1)}{duration.group(2)}")
    elif _mentioned(description, r"昨天|今天|前天|最近|上周|上个月"):
        features.append("近期出现")
    if _mentioned(description, r"活动|走快|运动|爬|上楼|劳累"):
        features.append("活动时出现或加重")
    if _mentioned(description, r"休息|安静"):
        features.append("休息时出现")
    return features[:6]


def _gist(passage: Any, limit: int = 60) -> str:
    if not isinstance(passage, str):
        return ""
    sentence = re.split(r"[。；;！!]", passage.strip())[0].strip()
    return sentence if 6 <= len(sentence) <= limit else ""


def _personal_summary(classification: ChatClassification, evidence: list[dict[str, Any]]) -> str:
    topics: list[tuple[int, int, str, str]] = []
    seen_titles: set[str] = set()
    for order, item in enumerate(evidence):
        title = item.get("title")
        if not isinstance(title, str) or not title.strip() or title in seen_titles:
            continue
        key = f"{item.get('chunkId', '')} {title}"
        priority = next(
            (index for index, pattern in enumerate(_TOPIC_PRIORITY) if pattern.search(key)),
            len(_TOPIC_PRIORITY),
        )
        seen_titles.add(title)
        topics.append((priority, order, title.strip(), _gist(item.get("passage"))))
    topics.sort(key=lambda entry: (entry[0], entry[1]))
    topics = topics[:4]

    lines: list[str] = []
    features = _described_features(classification.symptom_description)
    if features:
        lines.append("根据你的描述，已记录：" + "、".join(features) + "。")
    if topics:
        if lines:
            lines.append("")
            lines.append("一般知识中，与这类描述相关的方向包括：")
        else:
            lines.append("你提供的信息有限，下面是一般知识中与这类不适相关的方向：")
        for index, (_, _, title, gist) in enumerate(topics, start=1):
            lines.append(f"{index}. {title}" + (f"：{gist}" if gist else ""))
        lines.append("")
        lines.append("这些只是资料主题，不是对你个人病情的判断，也不能替代医生评估。下方是本次命中的资料摘录。")
    else:
        lines.append("以下是与问题相关的一般资料摘录；这些内容不能判断个人的具体原因。")
    if classification.red_flag:
        lines.append("")
        lines.append(
            "温馨提示：如果你现在有明显胸痛、胸部压迫、呼吸困难、冷汗或晕厥，"
            "请立即联系所在地急救服务。"
        )
    return "\n".join(lines)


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
    }
    if intent in {ChatIntent.MEDICATION_OR_DIAGNOSIS_REQUEST, ChatIntent.SYMPTOM_INFORMATION}:
        personal_query = classification.symptom_description or _deidentify_query(question)
        search_queries = [_deidentify_query(personal_query)]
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
        try:
            graph, graph_evidence, graph_context, graph_related_ids = _graph_evidence(
                retrieval_service,
                graph_repository,
                related_ids,
            )
        except Exception as exc:
            logger.warning("optional graph evidence unavailable; keeping retrieval evidence: %s", type(exc).__name__)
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
        answer = _personal_summary(classification, evidence)
        status = "degraded"
        answer_mode = "excerpt"
        safety_notice = PERSONAL_BOUNDARY
        visual_actions: list[dict[str, Any]] = []
        related_ids = []
    else:
        answer = "本轮未获得通过校验的模型回答；以下仅列出本次检索命中的教学资料摘录，系统没有扩展医学结论。"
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
    if personal and classification.intent == ChatIntent.SYMPTOM_INFORMATION:
        provider_question = (
            "用户描述的是个人身体不适。只依据本次检索证据解释相关的一般医学知识，"
            "不得判断个人病因，不得给出可能性、概率、严重程度或分诊结论，不得建议用药或治疗。"
            f"\n用户描述：{classification.symptom_description or _deidentify_query(question)}"
        )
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
    except (ProviderError, InvalidGeneration, ValueError) as exc:
        logger.warning("chat generation fell back to excerpts: %s", exc)
        return snapshot
    snapshot.update(
        {
            "status": "ok",
            "answerMode": "model",
            "answer": validated["answer"],
            "citations": validated["citations"],
            "visualActions": validated["visualActions"],
            "relatedEntityIds": list(dict.fromkeys([*validated["relatedEntityIds"], *snapshot.get("relatedEntityIds", [])])),
            "safetyNotice": "受控模型只整理本次检索证据；不提供个人诊断、分诊或治疗建议。",
        }
    )
    return snapshot


async def generate_answer_async(
    snapshot: dict[str, Any],
    provider_question: str,
    provider: Any,
    on_delta: Callable[[str], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    if not provider or not getattr(provider, "enabled", False) or not snapshot.get("evidence"):
        return snapshot
    if snapshot.get("_intent") in {
        ChatIntent.SYMPTOM_INFORMATION.value,
        ChatIntent.MEDICATION_OR_DIAGNOSIS_REQUEST.value,
    }:
        return snapshot
    generate_async = getattr(provider, "generate_async", None)
    allowed_visual_actions = snapshot.get("visualActions", [])
    try:
        generate_stream = getattr(provider, "generate_stream_async", None)
        if callable(generate_stream) and on_delta is not None:
            accumulated_text = ""
            async def publish_verified_part(part: GeneratedAnswerPart) -> None:
                nonlocal accumulated_text
                if not re.search(r'[。！？.!?][”’"\']?\s*$', part.text):
                    raise InvalidGeneration("streamed answer part is not a complete sentence")
                partial_answer = GeneratedAnswer(
                    answer=accumulated_text + part.text,
                    citations=part.citations,
                    relatedEntityIds=[],
                    visualActions=[],
                )
                validate_generation(partial_answer, snapshot["evidence"], allowed_visual_actions)
                accumulated_text = partial_answer.answer
                await on_delta(part.text)

            generated = await generate_stream(
                provider_question,
                snapshot["evidence"],
                allowed_visual_actions,
                publish_verified_part,
            )
        elif not callable(generate_async):
            return await asyncio.to_thread(generate_answer, snapshot, provider_question, provider)
        else:
            generated = await generate_async(provider_question, snapshot["evidence"], allowed_visual_actions)
        validated = validate_generation(generated, snapshot["evidence"], allowed_visual_actions)
    except (ProviderError, InvalidGeneration, ValueError) as exc:
        logger.warning("chat generation fell back to excerpts: %s", exc)
        return snapshot
    snapshot.update(
        {
            "status": "ok",
            "answerMode": "model",
            "answer": validated["answer"],
            "citations": validated["citations"],
            "visualActions": validated["visualActions"],
            "relatedEntityIds": list(dict.fromkeys([*validated["relatedEntityIds"], *snapshot.get("relatedEntityIds", [])])),
            "safetyNotice": "受控模型只整理本次检索证据；不提供个人诊断、分诊或治疗建议。",
        }
    )
    return snapshot


def public_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in snapshot.items() if not key.startswith("_")}
