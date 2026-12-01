from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from app.main import API_PREFIX, app

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = PROJECT_ROOT / "contracts" / "openapi.yaml"


def _resolve(schema: dict[str, Any], schemas: dict[str, Any]) -> dict[str, Any]:
    while True:
        if "anyOf" in schema:
            non_null_options = [option for option in schema["anyOf"] if option.get("type") != "null"]
            if len(non_null_options) == 1:
                schema = non_null_options[0]
                continue
        reference = schema.get("$ref")
        if not reference:
            return schema
        prefix = "#/components/schemas/"
        if not reference.startswith(prefix):
            raise AssertionError(f"不支持的 Schema 引用：{reference}")
        schema = schemas[reference.removeprefix(prefix)]


def _assert_schema_compatible(
    expected: dict[str, Any],
    actual: dict[str, Any],
    expected_schemas: dict[str, Any],
    actual_schemas: dict[str, Any],
    location: str,
) -> None:
    expected = _resolve(expected, expected_schemas)
    actual = _resolve(actual, actual_schemas)

    for key in ("type", "const", "enum", "pattern", "format", "minimum", "maximum", "minItems", "minLength", "maxLength"):
        if key in expected and actual.get(key) != expected[key]:
            raise AssertionError(f"{location}.{key} 不兼容：contract={expected[key]!r}, runtime={actual.get(key)!r}")

    if "required" in expected and set(actual.get("required", [])) != set(expected["required"]):
        raise AssertionError(f"{location}.required 与 contracts/openapi.yaml 不一致")

    expected_properties = expected.get("properties", {})
    actual_properties = actual.get("properties", {})
    if set(actual_properties) != set(expected_properties):
        raise AssertionError(f"{location}.properties 与 contracts/openapi.yaml 不一致")
    for name, expected_property in expected_properties.items():
        _assert_schema_compatible(
            expected_property,
            actual_properties[name],
            expected_schemas,
            actual_schemas,
            f"{location}.{name}",
        )

    if expected.get("additionalProperties") is False and actual.get("additionalProperties") is not False:
        raise AssertionError(f"{location} 必须禁止额外字段")
    if isinstance(expected.get("additionalProperties"), dict):
        _assert_schema_compatible(
            expected["additionalProperties"],
            actual.get("additionalProperties", {}),
            expected_schemas,
            actual_schemas,
            f"{location}.additionalProperties",
        )
    if "items" in expected:
        _assert_schema_compatible(
            expected["items"], actual.get("items", {}), expected_schemas, actual_schemas, f"{location}.items"
        )


def compare_openapi_contract() -> dict[str, Any]:
    contract = yaml.safe_load(CONTRACT_PATH.read_text(encoding="utf-8"))
    generated = app.openapi()
    implemented_operations = [
        ("/health", "get"),
        ("/catalog/entities", "get"),
        ("/catalog/entities/{entity_id}", "get"),
        ("/catalog/sources", "get"),
        ("/catalog/sources/{source_id}", "get"),
        ("/symptoms", "get"),
        ("/symptoms/{symptom_id}/associations", "get"),
        ("/mechanisms", "get"),
        ("/mechanisms/{mechanism_id}", "get"),
        ("/present/topics", "get"),
        ("/present/topics/{topic_id}", "get"),
        ("/present/topics/{topic_id}/handout", "get"),
        ("/visual/manifest", "get"),
        ("/visual/mesh-education", "get"),
        ("/visual/scenes/{scene_id}", "get"),
        ("/graph/neighborhood", "get"),
        ("/graph/path", "get"),
        ("/graph/stats", "get"),
        ("/retrieval/search", "post"),
        ("/assistant/explain", "post"),
        ("/chat/sessions", "post"),
        ("/chat/sessions", "get"),
        ("/chat/sessions/{session_id}", "get"),
        ("/chat/sessions/{session_id}", "patch"),
        ("/chat/sessions/{session_id}", "delete"),
        ("/chat/sessions/{session_id}/messages", "post"),
        ("/chat/sessions/{session_id}/cancel", "post"),
    ]
    for expected_path, method in implemented_operations:
        runtime_path = f"{API_PREFIX}{expected_path}"
        expected_operation = contract["paths"][expected_path][method]
        actual_operation = generated["paths"][runtime_path][method]
        if expected_operation["operationId"] != actual_operation["operationId"]:
            raise AssertionError(f"{method.upper()} {expected_path} operationId 与机器契约不一致")

        for status in expected_operation["responses"]:
            if status not in actual_operation["responses"]:
                raise AssertionError(f"{method.upper()} {expected_path} 缺少契约响应状态：{status}")
            expected_content = expected_operation["responses"][status].get("content", {})
            actual_content = actual_operation["responses"][status].get("content", {})
            if "text/event-stream" in expected_content:
                if "text/event-stream" not in actual_content:
                    raise AssertionError(f"{method.upper()} {expected_path} 缺少 SSE 响应媒体类型")
                expected_schema = expected_content["text/event-stream"]["schema"]
                actual_schema = actual_content["text/event-stream"]["schema"]
            else:
                expected_schema = expected_content["application/json"]["schema"]
                actual_schema = actual_content["application/json"]["schema"]
            _assert_schema_compatible(
                expected_schema,
                actual_schema,
                contract["components"]["schemas"],
                generated["components"]["schemas"],
                f"{method.upper()} {runtime_path} {status}",
            )

        if method in {"post", "patch"}:
            expected_body = expected_operation.get("requestBody")
            actual_body = actual_operation.get("requestBody")
            if not expected_body or not actual_body or expected_body["required"] != actual_body["required"]:
                raise AssertionError(f"POST {expected_path} requestBody required 与机器契约不一致")
            expected_schema = expected_body["content"]["application/json"]["schema"]
            actual_schema = actual_body["content"]["application/json"]["schema"]
            _assert_schema_compatible(
                expected_schema,
                actual_schema,
                contract["components"]["schemas"],
                generated["components"]["schemas"],
                f"POST {runtime_path} requestBody",
            )

        expected_parameters = {parameter["name"]: parameter for parameter in expected_operation.get("parameters", [])}
        actual_parameters = {parameter["name"]: parameter for parameter in actual_operation.get("parameters", [])}
        if set(expected_parameters) != set(actual_parameters):
            raise AssertionError(f"{method.upper()} {expected_path} 参数集合与机器契约不一致")
        for name, expected_parameter in expected_parameters.items():
            actual_parameter = actual_parameters[name]
            if expected_parameter["in"] != actual_parameter["in"]:
                raise AssertionError(f"{method.upper()} {expected_path} 参数 {name} 位置与机器契约不一致")
            if expected_parameter["required"] != actual_parameter["required"]:
                raise AssertionError(f"{method.upper()} {expected_path} 参数 {name} required 与机器契约不一致")
            _assert_schema_compatible(
                expected_parameter["schema"],
                actual_parameter["schema"],
                contract["components"]["schemas"],
                generated["components"]["schemas"],
                f"{method.upper()} {runtime_path} parameter {name}",
            )

    expected_server = contract["servers"][0]["url"].rstrip("/")
    if not expected_server.endswith(API_PREFIX):
        raise AssertionError("contracts/openapi.yaml server URL 未使用唯一 API 前缀")

    contract_operation_count = sum(len(methods) for methods in contract["paths"].values())
    return {
        "result": "PASS",
        "checkedPaths": [f"{API_PREFIX}{path}" for path, _ in implemented_operations],
        "checkedOperationCount": len(implemented_operations),
        "unimplementedContractPaths": contract_operation_count - len(implemented_operations),
    }


if __name__ == "__main__":
    print(json.dumps(compare_openapi_contract(), ensure_ascii=False, indent=2))
