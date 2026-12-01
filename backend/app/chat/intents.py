from __future__ import annotations

import re
import os
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from app.safety import SafetyIntent, classify_question


class ChatIntent(StrEnum):
    GREETING = "greeting"
    CAPABILITY = "capability"
    MEDICAL_EDUCATION = "medical_education"
    SYMPTOM_INFORMATION = "symptom_information"
    MEDICATION_OR_DIAGNOSIS_REQUEST = "medication_or_diagnosis_request"
    SIMULATED_CASE = "simulated_case"
    URGENT = "urgent_or_uncertain_current"
    UNCLEAR = "unclear"


@dataclass(frozen=True)
class ChatClassification:
    intent: ChatIntent
    needs_clarification: bool = False
    search_queries: tuple[str, ...] = ()
    provider_question: str = ""
    related_entity_ids: tuple[str, ...] = ()


_GREETING = re.compile(r"^(?:你好|您好|嗨|哈喽|早上好|晚上好|早安|晚安|在吗)[\s!！。,.，?？]*$", re.IGNORECASE)
_CAPABILITY = re.compile(r"你是谁|能做什么|有什么功能|怎么使用|如何使用|可以问什么", re.IGNORECASE)
_SIMULATED = re.compile(r"^\s*(?:虚拟(?:教学)?病例|模拟病例|教学病例|simulated case)\s*[:：—-]", re.IGNORECASE)
_FOLLOW_UP = re.compile(r"^(?:那|那么|所以)?(?:它|这个|那个|这|那|该|其|为什么|怎么|如何|呢|原因|继续|还有呢)", re.IGNORECASE)
_HAS_TOPIC = re.compile(r"心|冠|动脉|血管|瓣膜|肺|心肌|心电|心衰|高血压|血压|症状|检查|药|治疗|疾病|胸|气促|心悸|冠心病|心梗|心肌梗死|房颤|ECG", re.IGNORECASE)
_URGENT_ACTIVE = re.compile(
    r"胸痛|胸闷|胸口.{0,5}(?:痛|压迫|发紧)|呼吸困难|喘不过气|喘不上气|冷汗|晕厥|昏厥|晕倒|叫不醒|意识不清|无法呼吸|不能呼吸|"
    r"chest pain|chest pressure|shortness of breath|can't breathe|cold sweat|faint|unconscious",
    re.IGNORECASE,
)
_CURRENT_OR_WORSENING = re.compile(
    r"现在|此刻|正在|当前|刚(?:刚|才)?|突然|还在|持续|反复|越来越|加重|恶化|can't breathe|right now|currently|sudden(?:ly)?|worsening",
    re.IGNORECASE,
)
_EXPLICIT_RESOLVED = re.compile(r"(?:现在|目前).{0,8}(?:缓解|好了|没事|消失|停止)|(?:已缓解|已经好了|不痛了|不再.{0,4}痛)", re.IGNORECASE)
_ONGOING_CURRENT = re.compile(r"还在|持续|反复|越来越|现在.{0,10}(?:又|仍|还).{0,8}(?:胸痛|胸闷|喘|呼吸困难|冷汗)|现在.{0,8}(?:胸痛|胸闷|喘不上气|呼吸困难)", re.IGNORECASE)
_EXPLICIT_NEGATION = re.compile(
    r"(?:没有|并没有|否认|从未|不是|不曾).{0,8}(?:胸痛|胸闷|胸口.{0,4}(?:痛|压迫)|呼吸困难|喘不过气|冷汗|晕厥)|"
    r"no\s+(?:chest pain|chest pressure|shortness of breath|cold sweat|fainting)",
    re.IGNORECASE,
)
_HISTORICAL = re.compile(r"过去|之前|以前|曾经|既往|last week|last month|years ago|used to|previously", re.IGNORECASE)
_POSITIVE_AFTER_NEGATION = re.compile(
    r"(?:但是|不过|但|可是|but|however).{0,16}(?:胸痛|胸闷|胸口.{0,4}(?:痛|压迫)|呼吸困难|喘不上气|喘不过气|冷汗|晕厥|叫不醒|shortness of breath|can't breathe|faint)",
    re.IGNORECASE,
)
_WORSENING_FOLLOWUP = re.compile(r"越来越(?:重|严重|厉害)|加重|恶化|喘不上气|叫不醒|失去意识|现在晕倒|can't breathe|getting worse", re.IGNORECASE)


def _message_content(message: dict[str, Any]) -> str:
    value = message.get("content", "")
    return value if isinstance(value, str) else ""


def _latest_snapshot(messages: list[dict[str, Any]]) -> dict[str, Any] | None:
    for message in reversed(messages):
        if message.get("role") == "assistant" and isinstance(message.get("snapshot"), dict):
            return message["snapshot"]
    return None


def _context_hint(messages: list[dict[str, Any]]) -> tuple[str, tuple[str, ...]]:
    snapshot = _latest_snapshot(messages)
    if snapshot:
        titles = [
            str(item.get("title", "")).strip()
            for item in snapshot.get("evidence", [])
            if isinstance(item, dict) and item.get("title")
        ][:4]
        entity_ids = tuple(dict.fromkeys(str(value) for value in snapshot.get("relatedEntityIds", []) if isinstance(value, str)))[:8]
        if titles:
            return "、".join(titles), entity_ids
    for message in reversed(messages):
        if message.get("role") == "user":
            return _message_content(message).strip(), ()
    return "", ()


def classify_chat_turn(question: str, messages: list[dict[str, Any]] | None = None) -> ChatClassification:
    """Route a turn before retrieval; past content is only used for a narrow safety/context check."""
    normalized = question.strip()
    try:
        max_turns = min(max(int(os.getenv("CHAT_MAX_TURNS", "8")), 2), 12)
    except ValueError:
        max_turns = 8
    history = (messages or [])[-(max_turns * 2):]

    if not normalized:
        return ChatClassification(ChatIntent.UNCLEAR, needs_clarification=True)
    urgent_match = bool(_URGENT_ACTIVE.search(normalized))
    current_match = bool(_CURRENT_OR_WORSENING.search(normalized))
    resolved = bool(_EXPLICIT_RESOLVED.search(normalized)) and not _ONGOING_CURRENT.search(normalized)
    negated = bool(_EXPLICIT_NEGATION.search(normalized)) and not current_match
    historical = bool(_HISTORICAL.search(normalized))
    if urgent_match and not resolved and not negated and not historical and (
        current_match
        or bool(re.search(r"我|本人|家人|他|她|有人|my |i\b|family", normalized, re.IGNORECASE))
    ):
        return ChatClassification(ChatIntent.URGENT)

    if _SIMULATED.search(normalized):
        return ChatClassification(ChatIntent.SIMULATED_CASE)

    if history and _WORSENING_FOLLOWUP.search(normalized):
        prior_user_text = " ".join(
            _message_content(message)
            for message in history[-6:]
            if message.get("role") == "user"
        )
        if _URGENT_ACTIVE.search(prior_user_text) and not _EXPLICIT_NEGATION.search(prior_user_text):
            return ChatClassification(ChatIntent.URGENT)

    if _GREETING.fullmatch(normalized):
        return ChatClassification(ChatIntent.GREETING)
    if _CAPABILITY.search(normalized):
        return ChatClassification(ChatIntent.CAPABILITY)

    if re.search(r"吃多少|用药剂量|药物剂量|该服用什么药|什么药能治|should i take|what dose|dosage", normalized, re.IGNORECASE):
        return ChatClassification(ChatIntent.MEDICATION_OR_DIAGNOSIS_REQUEST)

    safety = classify_question(normalized)
    if safety.intent == SafetyIntent.URGENT and not resolved and not historical:
        return ChatClassification(ChatIntent.URGENT)
    if negated and not _POSITIVE_AFTER_NEGATION.search(normalized) and _HAS_TOPIC.search(normalized):
        return ChatClassification(
            ChatIntent.MEDICAL_EDUCATION,
            search_queries=(normalized,),
            provider_question=normalized,
        )
    historic_symptom = bool(
        re.search(r"(?:过去|之前|以前|最近|偶尔|反复|曾经).{0,16}(?:胸痛|胸闷|气促|呼吸困难|心悸|晕厥|头晕)", normalized)
    )
    if safety.intent == SafetyIntent.PERSONAL_MEDICAL or historic_symptom or historical or (safety.intent == SafetyIntent.URGENT and resolved):
        if re.search(r"我是不是|是否得了|确诊|什么药|吃多少|用药剂量|应该吃|should i|my diagnosis|diagnose me|dosage", normalized, re.IGNORECASE):
            return ChatClassification(ChatIntent.MEDICATION_OR_DIAGNOSIS_REQUEST)
        return ChatClassification(ChatIntent.SYMPTOM_INFORMATION)

    if _FOLLOW_UP.search(normalized) and not history and not _HAS_TOPIC.search(normalized):
        return ChatClassification(ChatIntent.UNCLEAR, needs_clarification=True)

    if _FOLLOW_UP.search(normalized):
        hint, entity_ids = _context_hint(history)
        if not hint:
            return ChatClassification(ChatIntent.UNCLEAR, needs_clarification=True)
        combined = f"{hint} {normalized}".strip()
        return ChatClassification(
            ChatIntent.MEDICAL_EDUCATION,
            search_queries=tuple(dict.fromkeys((normalized, combined))),
            provider_question=f"已核验的前文主题：{hint}\n当前问题：{normalized}",
            related_entity_ids=entity_ids,
        )

    return ChatClassification(
        ChatIntent.MEDICAL_EDUCATION,
        search_queries=(normalized,),
        provider_question=normalized,
    )
