from __future__ import annotations

import html
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from app.graph import GraphRepository, RELATION_TYPES, load_graph_version

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_DIR = PROJECT_ROOT / "docs" / "evidence"
QUERY = """MATCH (from:Entity)-[relation]->(to:Entity)
WHERE type(relation) IN $relation_types
MATCH (statement:Statement {id: relation.statementId})-[:SUPPORTED_BY]->(source:Source)
RETURN from.id AS fromId,
       relation.id AS relationId,
       type(relation) AS relationType,
       to.id AS toId,
       statement.id AS statementId,
       collect(DISTINCT source.id) AS sourceIds,
       relation.reviewStatus AS reviewStatus
ORDER BY fromId, relationType"""


def write_html(report: dict[str, object]) -> None:
    rows = report["rows"]
    assert isinstance(rows, list)
    body = "\n".join(
        "<tr>"
        + "".join(f"<td>{html.escape(str(row[key]))}</td>" for key in ("fromId", "relationId", "relationType", "toId", "statementId"))
        + f"<td>{html.escape(', '.join(row['sourceIds']))}</td>"
        + f"<td><span class='draft'>{html.escape(row['reviewStatus'])}</span></td>"
        + "</tr>"
        for row in rows
    )
    query_html = html.escape(QUERY)
    document = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CardioAtlas Neo4j 查询证据</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;padding:34px;background:#f4f6f6;color:#202a2d;font:14px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif}}
main{{max-width:1480px;margin:0 auto}}header,.panel{{background:#fff;border:1px solid #dfe5e5;border-radius:10px}}
header{{padding:22px 26px;margin-bottom:16px}}.eyebrow{{color:#53726d;font-size:11px;font-weight:700;letter-spacing:.08em}}
h1{{margin:6px 0 8px;font-size:24px}}.meta{{color:#637076;font-size:12px}}.status{{display:inline-flex;padding:5px 8px;border-radius:5px;background:#f8f1e3;color:#765b2e;font-size:11px;font-weight:700}}
.panel{{padding:20px 22px;margin-bottom:14px}}h2{{margin:0 0 12px;font-size:15px}}pre{{margin:0;padding:14px;overflow:auto;border-radius:7px;background:#f5f7f7;color:#31464a;font:12px/1.6 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap}}
.result-head{{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}}.count{{color:#59666c;font-size:12px}}
table{{width:100%;border-collapse:collapse;font-size:11px}}th,td{{padding:10px 9px;text-align:left;vertical-align:top;border-bottom:1px solid #edf0f0}}th{{color:#68747a;font-weight:650;background:#fafbfb}}td{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere}}.draft{{padding:3px 6px;border-radius:4px;background:#fbf4e7;color:#775f33;font:10px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif}}
footer{{padding:10px 2px;color:#748087;font-size:10px}}
</style></head><body><main>
<header><div class="eyebrow">REAL NEO4J QUERY · SOURCE TRACE</div><h1>Neo4j 实际查询结果</h1>
<div class="meta">服务版本 {html.escape(str(report['neo4jVersion']))} · 图谱版本 {html.escape(str(report['graphVersion']))} · {html.escape(str(report['timestamp']))}</div>
<p><span class="status">草稿 · 未发布</span></p></header>
<section class="panel"><h2>实际执行的 Cypher</h2><pre>{query_html}</pre></section>
<section class="panel"><div class="result-head"><h2>关系、Statement 与来源追溯</h2><span class="count">Neo4j 返回 {len(rows)} 行</span></div>
<table><thead><tr><th>fromId</th><th>relationId</th><th>关系类型</th><th>toId</th><th>statementId</th><th>sourceIds</th><th>reviewStatus</th></tr></thead><tbody>{body}</tbody></table></section>
<footer>查询由 Neo4j Python Driver 直接执行并从本机数据库读取；本页仅展示真实结果，不是预制图谱样例。所有内容仍为 draft，等待医护审核。</footer>
</main></body></html>"""
    (EVIDENCE_DIR / "s1-cypher-report.html").write_text(document, encoding="utf-8")


def main() -> int:
    repository = GraphRepository.from_env()
    if repository is None:
        print("export_cypher_evidence: FAIL: missing Neo4j configuration", file=sys.stderr)
        return 1
    try:
        server = repository.verify()
        records, _, _ = repository.driver.execute_query(
            QUERY,
            relation_types=list(RELATION_TYPES),
            database_=repository.database,
        )
        rows = [record.data() for record in records]
        if len(rows) != 6 or any(row["reviewStatus"] != "draft" or not row["sourceIds"] for row in rows):
            raise RuntimeError("查询行数、审核状态或来源追溯与当前种子不一致")
        report = {
            "result": "PASS",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "neo4jVersion": server["version"],
            "database": repository.database,
            "graphVersion": load_graph_version(),
            "query": QUERY,
            "rowCount": len(rows),
            "allRowsRemainDraft": True,
            "sourceTracePresent": all(bool(row["sourceIds"]) for row in rows),
            "rows": rows,
        }
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        (EVIDENCE_DIR / "s1-cypher-results.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        write_html(report)
        print(json.dumps({key: report[key] for key in ("result", "timestamp", "neo4jVersion", "graphVersion", "rowCount", "allRowsRemainDraft", "sourceTracePresent")}, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"export_cypher_evidence: FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        repository.close()


if __name__ == "__main__":
    raise SystemExit(main())
