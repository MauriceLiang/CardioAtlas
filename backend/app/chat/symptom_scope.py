from __future__ import annotations

import re


# The assistant is scoped to coronary heart disease education. These common
# symptoms should not be routed through the coronary discomfort questionnaire.
OUT_OF_SCOPE_SYMPTOM = re.compile(
    r"头痛|头疼|偏头痛|头部.{0,2}痛|headache|migraine|"
    r"腹痛|肚子疼|肚子痛|胃痛|腹泻|abdominal pain|stomachache|diarrhea|"
    r"腰痛|腰疼|膝盖痛|关节痛|joint pain|"
    r"发烧|发热|咳嗽|皮疹|鼻塞|流鼻涕|喉咙痛|失眠|fever|cough|rash|insomnia",
    re.IGNORECASE,
)

CARDIAC_CONTEXT = re.compile(
    r"冠心|冠状动脉|冠脉|心脏|心肌|心绞痛|心梗|心肌梗死|心血管|"
    r"胸痛|胸闷|胸口|胸部|心口|心前区|心悸|心慌|心律|心衰|"
    r"气促|呼吸困难|chest pain|coronary|cardiac|heart",
    re.IGNORECASE,
)

CARDIAC_SYMPTOM = re.compile(
    r"胸痛|胸闷|胸口.{0,5}(?:痛|闷|压迫|紧|不适)|心口.{0,5}(?:痛|闷|难受|不适)|"
    r"心脏.{0,5}(?:痛|疼|难受|不舒服|不适)|心前区.{0,5}(?:痛|疼|难受|不适)|"
    r"心悸|心慌|心跳.{0,4}(?:快|乱|重|漏)|气促|呼吸困难|"
    r"chest pain|chest tightness|palpitations|shortness of breath",
    re.IGNORECASE,
)


def is_out_of_scope_symptom(text: str, *, personal: bool = False) -> bool:
    """Keep unrelated symptoms out of coronary-specific clarification flows."""
    if not OUT_OF_SCOPE_SYMPTOM.search(text):
        return False
    if not CARDIAC_CONTEXT.search(text):
        return True
    return personal and not CARDIAC_SYMPTOM.search(text)
