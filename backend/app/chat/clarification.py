from __future__ import annotations

import re
from typing import Any

MAX_CLARIFICATION_ROUNDS = 3
MAX_QUESTIONS = 3

INTRO = "为了把这段描述对应到合适的知识内容，我还需要确认几个细节。这不是诊断，也不会据此判断你是否患病。"
EMERGENCY = (
    "温馨提示：如果你现在有明显胸痛、胸部压迫、呼吸困难、冷汗、晕厥或意识异常，"
    "请立即联系所在地急救服务，不要等待在线判断。"
)
_NUMBERING = re.compile(r"^\s*(?:\d+\s*[.、)]|[-*•])\s*")

# Each field is only treated as answered when the description actually contains
# a matching detail, so follow-up questions adapt to what the user already said.
FIELDS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "time",
        "这种不适是现在正在发生，还是过去或偶尔出现？",
        re.compile(r"现在|正在|当前|此刻|刚刚|刚才|今天|昨天|前天|过去|之前|以前|偶尔|最近|一直|反复", re.IGNORECASE),
    ),
    (
        "location",
        "不适的具体位置在胸部哪里？会不会放射到手臂、肩背、颈部或下颌？",
        re.compile(r"胸骨|左侧|右侧|左边|右边|心前区|心口|上腹|胃|放射|手臂|胳膊|肩|后背|颈|下颌|下巴|牙", re.IGNORECASE),
    ),
    (
        "trigger",
        "持续多久？活动、情绪紧张或休息时会加重或缓解？",
        re.compile(r"秒|分钟|小时|半天|天|周|月|年|活动|运动|走|跑|爬|上楼|劳累|休息|安静|情绪|紧张|生气|焦虑|饭后|夜里|晚上", re.IGNORECASE),
    ),
    (
        "associated",
        "有没有伴随气促、冷汗、恶心、头晕、晕厥或意识异常？",
        re.compile(r"冷汗|出汗|恶心|想吐|呕吐|头晕|晕厥|昏|意识|气促|气短|呼吸困难|喘|心慌|心悸", re.IGNORECASE),
    ),
)

_QUESTION_FORBIDDEN = re.compile(
    r"你.{0,8}(?:患有|得了|确诊(?:为)?).{0,6}(?:冠心病|心绞痛|心梗|心肌梗死|心脏病|心律失常)|"
    r"可能性|概率|几率|百分之|\d+\s*[%％]|"
    r"(?:建议|应该).{0,8}(?:服用|吃药|用药|停药|手术|治疗)|剂量|分诊|严重程度|评分",
    re.IGNORECASE,
)
_QUESTION_SHAPE = re.compile(r"^[^。！!\n]{4,80}[？?]$")

_IDENTIFIERS = (
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
    re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)(?!\d)"),
    re.compile(r"(?<!\d)\d{15,18}[0-9Xx]?(?!\d)"),
)


def scrub_identifiers(description: str) -> str:
    text = description
    for pattern in _IDENTIFIERS:
        text = pattern.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()[:300]


def answered_field_labels(description: str) -> list[str]:
    return [label for label, _, pattern in FIELDS if pattern.search(description)]


def missing_fields(description: str) -> list[str]:
    return [label for label, _, pattern in FIELDS if not pattern.search(description)]


def local_questions(description: str, limit: int = MAX_QUESTIONS) -> list[str]:
    missing = set(missing_fields(description))
    questions = [text for label, text, _ in FIELDS if label in missing]
    if not questions:
        questions = ["除了已经提到的表现，还有没有其他不舒服或诱因需要补充？"]
    return questions[:limit]


def _valid_questions(questions: list[str], description: str) -> list[str]:
    if not questions or len(questions) > MAX_QUESTIONS:
        return []
    cleaned: list[str] = []
    for question in questions:
        text = question.strip()
        if not _QUESTION_SHAPE.fullmatch(text) or _QUESTION_FORBIDDEN.search(text):
            return []
        if text in cleaned:
            continue
        cleaned.append(text)
    return cleaned


def render_clarification(questions: list[str], ack: str = "") -> str:
    lines: list[str] = [INTRO]
    if ack:
        lines.append("")
        lines.append(ack.strip())
    lines.append("")
    for index, question in enumerate(questions, start=1):
        lines.append(f"{index}. {question}")
    lines.append("")
    lines.append(EMERGENCY)
    return "\n".join(lines)


def _clean_question(raw: str) -> str:
    return _NUMBERING.sub("", raw.strip()).strip()


def _question_ok(text: str) -> bool:
    return bool(text) and bool(_QUESTION_SHAPE.fullmatch(text)) and not _QUESTION_FORBIDDEN.search(text)


async def build_clarification_text(description: str, provider: Any, on_delta: Any = None) -> str:
    """Prefer a validated model-written follow-up; fall back to the local question bank."""
    model_ready = provider is not None and getattr(provider, "enabled", False)
    if on_delta is not None and model_ready and callable(getattr(provider, "clarify_stream_async", None)):
        return await _stream_clarification(description, provider, on_delta)
    if model_ready and callable(getattr(provider, "clarify_async", None)):
        try:
            draft = await provider.clarify_async(scrub_identifiers(description), answered_field_labels(description))
        except Exception:
            draft = None
        if draft is not None:
            questions = _valid_questions(list(draft.questions), description)
            if questions:
                ack = draft.ack.strip()
                if _QUESTION_FORBIDDEN.search(ack):
                    ack = ""
                return render_clarification(questions, ack[:40])
    return render_clarification(local_questions(description))


async def _stream_clarification(description: str, provider: Any, on_delta: Any) -> str:
    emitted: list[str] = []
    asked: list[str] = []

    async def emit(chunk: str) -> None:
        emitted.append(chunk)
        await on_delta(chunk)

    async def on_question(raw: str) -> None:
        text = _clean_question(raw)
        if not _question_ok(text) or text in asked:
            return
        asked.append(text)
        await emit(f"{len(asked)}. {text}\n")

    await emit(INTRO + "\n\n")
    try:
        await provider.clarify_stream_async(
            scrub_identifiers(description),
            answered_field_labels(description),
            on_question,
        )
    except Exception:
        pass
    if not asked:
        for index, question in enumerate(local_questions(description), start=1):
            asked.append(question)
            await emit(f"{index}. {question}\n")
    await emit("\n" + EMERGENCY)
    return "".join(emitted)
