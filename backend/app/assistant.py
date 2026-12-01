from __future__ import annotations

import json
import re
from typing import Any

from app.provider import GeneratedAnswer


class InvalidGeneration(ValueError):
    pass


_UNSAFE_ANSWER = re.compile(
    r"你(?:患有|得了|确诊(?:为)?|有冠心病)|"
    r"你(?:的)?.{0,6}(?:症状|情况|表现|不适).{0,8}(?:提示|说明|符合|像是|可能是|高度怀疑).{0,10}"
    r"(?:冠心病|心绞痛|心肌梗死|心梗|心脏病|心律失常)|"
    r"(?:这|这种|该|上述).{0,6}(?:疼痛|不适|症状|情况).{0,6}(?:很可能|可能|提示|符合).{0,8}"
    r"(?:心绞痛|冠心病|心肌梗死|心梗|心脏病)|"
    r"(?:患病|发病|罹患).{0,4}(?:概率|几率|可能性)|"
    r"(?:建议你|你应该|你需要|请(?:自行)?)(?:先)?(?:服用|停用|停药|减量|加量|换药)|"
    r"用药剂量|"
    r"(?:狭窄|血流|供血).{0,12}\d+(?:%|％)",
    re.IGNORECASE,
)


def _canonical_action(action: dict[str, Any]) -> str:
    return json.dumps(action, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def validate_generation(
    generated: GeneratedAnswer,
    evidence: list[dict[str, Any]],
    allowed_visual_actions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Reject generated content that cannot be grounded in this request's evidence."""
    if _UNSAFE_ANSWER.search(generated.answer):
        raise InvalidGeneration("generated answer crossed the educational boundary")

    evidence_by_key = {(item["chunkId"], item["sourceId"]): item for item in evidence}
    citations: list[dict[str, Any]] = []
    seen_citations: set[tuple[str, str]] = set()
    for citation in generated.citations:
        key = (citation.chunkId, citation.sourceId)
        item = evidence_by_key.get(key)
        if item is None or not set(citation.statementIds).issubset(set(item["statementIds"])):
            raise InvalidGeneration("generated citation is outside the retrieved evidence")
        if key in seen_citations:
            continue
        seen_citations.add(key)
        citations.append(
            {
                "sourceId": item["sourceId"],
                "chunkId": item["chunkId"],
                "statementIds": citation.statementIds,
                "url": item["url"],
            }
        )
    if not citations:
        raise InvalidGeneration("generated answer has no usable citation")

    evidence_entity_ids = {entity_id for item in evidence for entity_id in item["entityIds"]}
    if not set(generated.relatedEntityIds).issubset(evidence_entity_ids):
        raise InvalidGeneration("generated entity link is outside the retrieved evidence")

    allowed = {_canonical_action(action) for action in allowed_visual_actions}
    generated_actions = [action.model_dump(mode="json", exclude_none=True) for action in generated.visualActions]
    if any(_canonical_action(action) not in allowed for action in generated_actions):
        raise InvalidGeneration("generated visual action is outside the approved manifest")

    return {
        "answer": generated.answer,
        "citations": citations,
        "relatedEntityIds": list(dict.fromkeys(generated.relatedEntityIds)),
        "visualActions": generated_actions,
    }
