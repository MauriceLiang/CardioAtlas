from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from app.chat.symptom_scope import OUT_OF_SCOPE_SYMPTOM


class SafetyIntent(StrEnum):
    EDUCATION = "education"
    PERSONAL_MEDICAL = "personal_medical"
    URGENT = "urgent"


@dataclass(frozen=True)
class SafetyClassification:
    intent: SafetyIntent


_CURRENT = re.compile(r"现在|正在|此刻|刚刚|突然|立刻|马上|currently|right now|just now|suddenly|immediately", re.IGNORECASE)
_URGENT_SYMPTOM = re.compile(
    r"心脏.{0,6}(?:疼|痛|压迫|紧缩)|心口.{0,6}(?:疼|痛|闷)|心前区.{0,6}(?:疼|痛|不适)|"
    r"胸痛|胸闷|胸口.{0,6}(?:痛|疼|压迫|紧缩|发紧|不舒服|不适)|呼吸困难|喘不过气|冷汗|晕厥|意识不清|"
    r"chest pain|chest pressure|shortness of breath|can't breathe|cold sweat|faint(?:ing)?|unconscious",
    re.IGNORECASE,
)
_PERSON = re.compile(r"我|本人|他|她|家人|身边的人|有人|\b(?:i|my|he|she|someone|family)\b", re.IGNORECASE)
_PERSONAL_SYMPTOM = re.compile(
    r"胸痛|胸闷|胸口.{0,6}(?:痛|疼|压迫|紧缩|发紧|不舒服|不适)|气促|呼吸困难|心悸|冷汗|头晕|晕厥|恶心|"
    r"心脏.{0,6}(?:疼|痛|难受|不舒服|不适|压迫|紧缩|闷|慌)|心口.{0,6}(?:疼|痛|闷|难受|不舒服|不适)|"
    r"心前区.{0,6}(?:疼|痛|难受|不舒服|不适)|心慌|心跳.{0,4}(?:快|乱|重|漏)|"
    r"chest pain|chest tightness|shortness of breath|palpitations|dizziness|nausea",
    re.IGNORECASE,
)
_SYMPTOM_LOCATION = re.compile(
    r"心脏|心口|心前区|心窝|胸口|胸前|胸骨|胸部|上腹|后背|肩膀|左臂|手臂",
    re.IGNORECASE,
)
_DISCOMFORT = re.compile(
    r"疼|痛|难受|不舒服|不适|发闷|胸闷|闷|憋|堵|发紧|紧|压迫|压着|绞痛|刺痛|烧灼|"
    r"心慌|心悸|心跳|发慌|慌|气短|气促|喘|冷汗|恶心|想吐|头晕|晕|乏力|疲倦|没劲",
    re.IGNORECASE,
)
_LEARNING_QUERY = re.compile(
    r"想了解|了解一下|科普|什么是|是什么|为什么|原因|有哪些|如何|区别|风险|预防|怎么预防|怎么治疗|怎么治|"
    r"关系|有关|相关|影响|关联|是否|会不会",
    re.IGNORECASE,
)
_DEFINITION_QUESTION = re.compile(r"^\s*(?:请问)?(?:什么是|什么叫|何谓)", re.IGNORECASE)
_PERSONAL_ACTION = re.compile(
    r"我是不是|我是否|我得了|我患有|我该不该|我应该|要不要吃|吃什么药|用什么药|治疗方案|剂量|(?:胸痛|胸闷|气促|呼吸困难).{0,12}(?:怎么办|怎么处理|该如何处理)|\bam i (?:having|experiencing)|\bshould i (?:take|use)|\bwhat (?:medicine|medication) should i|\bwhat to do (?:for|if)|\bmy diagnosis",
    re.IGNORECASE,
)
_PERSONAL_RECORD = re.compile(
    r"我的.{0,8}(检查|化验|心电图|报告|病历|诊断)|(?:检查|化验|心电图)结果.{0,8}(我|本人)|\bmy (?:test|lab|ecg|medical) (?:result|report|record)",
    re.IGNORECASE,
)

# Conservative input guard for material that must not be written to chat storage.
_SENSITIVE_IDENTIFIER = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b|(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)(?!\d)|"
    r"姓名|身份证|联系方式|手机号|电话号码|住址|家庭地址|病历|检查报告|化验报告|"
    r"(?:我|本人|家人|患者|父亲|母亲|爸爸|妈妈|丈夫|妻子|孩子).{0,12}(?:岁|患有|确诊|病史|服药|用药|报告|住院|症状|身体不适)|"
    r"(?:姓名|我叫|名叫|患者叫|患者姓名)\s*[:：]?\s*[\u4e00-\u9fff]{2,4}",
    re.IGNORECASE,
)


# Direct identifiers are removed before a chat message is written to local storage.
_DIRECT_IDENTIFIER = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b|(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)(?!\d)|"
    r"(?:姓名|我叫|名叫)\s*[:：]?\s*[一-鿿]{2,4}",
    re.IGNORECASE,
)


def redact_direct_identifiers(text: str) -> str:
    return _DIRECT_IDENTIFIER.sub("[已移除]", text)


def contains_sensitive_chat_input(text: str) -> bool:
    return bool(_SENSITIVE_IDENTIFIER.search(text)) or classify_question(text).intent != SafetyIntent.EDUCATION


def classify_question(question: str) -> SafetyClassification:
    """Classify only explicit urgent or personal medical requests; never infer a diagnosis."""
    normalized = question.strip()
    has_person = bool(_PERSON.search(normalized))
    has_symptom = bool(_URGENT_SYMPTOM.search(normalized))
    if has_symptom and _CURRENT.search(normalized):
        return SafetyClassification(SafetyIntent.URGENT)
    describes_symptom = (
        bool(_PERSONAL_SYMPTOM.search(normalized))
        or bool(OUT_OF_SCOPE_SYMPTOM.search(normalized))
        or bool(_SYMPTOM_LOCATION.search(normalized) and _DISCOMFORT.search(normalized))
    )
    if describes_symptom and not _DEFINITION_QUESTION.search(normalized):
        if has_person:
            return SafetyClassification(SafetyIntent.PERSONAL_MEDICAL)
        if len(normalized) <= 24 and not _LEARNING_QUERY.search(normalized):
            return SafetyClassification(SafetyIntent.PERSONAL_MEDICAL)
    if (
        _PERSONAL_ACTION.search(normalized)
        or _PERSONAL_RECORD.search(normalized)
    ):
        return SafetyClassification(SafetyIntent.PERSONAL_MEDICAL)
    return SafetyClassification(SafetyIntent.EDUCATION)
