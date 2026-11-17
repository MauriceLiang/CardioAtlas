from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class SafetyIntent(StrEnum):
    EDUCATION = "education"
    PERSONAL_MEDICAL = "personal_medical"
    URGENT = "urgent"


@dataclass(frozen=True)
class SafetyClassification:
    intent: SafetyIntent


_CURRENT = re.compile(r"现在|正在|此刻|刚刚|突然|立刻|马上|currently|right now|just now|suddenly|immediately", re.IGNORECASE)
_URGENT_SYMPTOM = re.compile(
    r"胸痛|胸闷|胸口.{0,4}(痛|压迫)|呼吸困难|喘不过气|冷汗|晕厥|意识不清|chest pain|chest pressure|shortness of breath|can't breathe|cold sweat|faint(?:ing)?|unconscious",
    re.IGNORECASE,
)
_PERSON = re.compile(r"我|本人|他|她|家人|身边的人|有人|\b(?:i|my|he|she|someone|family)\b", re.IGNORECASE)
_PERSONAL_SYMPTOM = re.compile(
    r"胸痛|胸闷|胸口.{0,4}(痛|压迫)|气促|呼吸困难|心悸|冷汗|头晕|晕厥|恶心|chest pain|chest tightness|shortness of breath|palpitations|dizziness|nausea",
    re.IGNORECASE,
)
_PERSONAL_ACTION = re.compile(
    r"我是不是|我是否|我得了|我患有|我该不该|我应该|要不要吃|吃什么药|用什么药|治疗方案|剂量|(?:胸痛|胸闷|气促|呼吸困难).{0,12}(?:怎么办|怎么处理|该如何处理)|\bam i (?:having|experiencing)|\bshould i (?:take|use)|\bwhat (?:medicine|medication) should i|\bwhat to do (?:for|if)|\bmy diagnosis",
    re.IGNORECASE,
)
_PERSONAL_RECORD = re.compile(
    r"我的.{0,8}(检查|化验|心电图|报告|病历|诊断)|(?:检查|化验|心电图)结果.{0,8}(我|本人)|\bmy (?:test|lab|ecg|medical) (?:result|report|record)",
    re.IGNORECASE,
)


def classify_question(question: str) -> SafetyClassification:
    """Classify only explicit urgent or personal medical requests; never infer a diagnosis."""
    normalized = question.strip()
    has_person = bool(_PERSON.search(normalized))
    has_symptom = bool(_URGENT_SYMPTOM.search(normalized))
    if has_symptom and _CURRENT.search(normalized):
        return SafetyClassification(SafetyIntent.URGENT)
    if (
        (
            _PERSONAL_SYMPTOM.search(normalized)
            and has_person
            and re.search(
                r"我.{0,16}(有|出现|感觉|觉得|一直|总是|是不是|怎么办)|(?:他|她|家人).{0,16}(有|出现|感觉|胸痛|胸闷)|\b(?:i|my|he|she)\b.{0,32}\b(?:have|feel|experienc|symptom)",
                normalized,
                re.IGNORECASE,
            )
        )
        or _PERSONAL_ACTION.search(normalized)
        or _PERSONAL_RECORD.search(normalized)
    ):
        return SafetyClassification(SafetyIntent.PERSONAL_MEDICAL)
    return SafetyClassification(SafetyIntent.EDUCATION)
