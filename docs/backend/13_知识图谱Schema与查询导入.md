# 13 Neo4j 知识图谱：Schema、导入、查询和追溯

## 1. 节点与关系

节点：`Anatomy`（心脏解剖）、`Condition`（冠心病等一般性医学概念）、`Mechanism`（斑块、狭窄、供血变化）、`Symptom`（常见表现）、`Statement`（可审核事实）、`Source`（权威出处）、`VisualScene`（原理示意）。公共 `id,zhName,reviewStatus,revision`；`Statement` 包含 `textZh,sourceIds`。

关系：`PART_OF`, `SUPPLIES`, `AFFECTS`, `MAY_CONTRIBUTE_TO`, `MAY_PRESENT_WITH`, `ILLUSTRATED_BY`, `SUPPORTED_BY`, `ABOUT`。`AFFECTS` 表示疾病或机制影响解剖结构/功能，用于连接疾病簇与解剖簇。关系属性 `relId,statementId,sourceIds,reviewStatus`；**方向是语义约束**，不得因 Cypher 无向便利而输出反向因果。

## 2. 示例合理路径（示意，须逐边审校）

`condition.coronary_heart_disease → MAY_PRESENT_WITH → symptom.chest_discomfort`；`mechanism.plaque_buildup → MAY_CONTRIBUTE_TO → mechanism.coronary_stenosis → MAY_CONTRIBUTE_TO → mechanism.reduced_myocardial_perfusion`；`anatomy.left_coronary_artery → SUPPLIES → anatomy.myocardium`。

严禁 `symptom.chest_discomfort → DIAGNOSES → condition.coronary_heart_disease`；严禁对“狭窄程度→心梗概率”创建虚构关系。

## 3. Cypher 约束与初始化

```cypher
CREATE CONSTRAINT anatomy_id IF NOT EXISTS FOR (n:Anatomy) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT condition_id IF NOT EXISTS FOR (n:Condition) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT mechanism_id IF NOT EXISTS FOR (n:Mechanism) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT symptom_id IF NOT EXISTS FOR (n:Symptom) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT source_id IF NOT EXISTS FOR (n:Source) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT statement_id IF NOT EXISTS FOR (n:Statement) REQUIRE n.id IS UNIQUE;
```

## 4. 读查询：预设实体 1–2 跳

```cypher
MATCH (n {id: $entity_id})
WHERE n.reviewStatus = 'approved'
OPTIONAL MATCH p=(n)-[r*1..2]-(m)
WHERE ALL(rel IN relationships(p) WHERE rel.reviewStatus = 'approved')
RETURN n, p
LIMIT $limit;
```

**注**：以上为教学示意，生产实现需处理 p 为空、每条关系的 source/statement 验证和 `limit` 的路径膨胀；API 层指定 `depth∈{1,2}`, `limit≤100`。Cypher 中 `*1..2` 上下界固定，不允许拼接用户输入。对于语义路径需使用限定关系类型、按方向 MATCH，而不是把无向展示路径当因果链。

## 5. 导入管线

1. 按 Schema 校验 CSV/JSON：ID 唯一、relation 引用的实体存在、source URL 非空、审核状态 approved、关系类型合法、无方向颠倒。
2. `seed_graph.py` 先建约束，再按节点类型 `MERGE`，后按关系 ID `MERGE`；需生成 dry-run diff。
3. 关系向 `Statement` 绑定 `statementId`，Statement 使用 `SUPPORTED_BY` 指向 `Source`；每条医学边至少一处来源。
4. 导入后执行 `assert_consistency.py`：孤儿节点、缺失 statement、未审节点、重复 ID、未定义关系类型为 0。
5. 记录数据 hash、graphVersion、节点/边/来源数量、种子 commit，在日志输出摘要而非患者信息。

## 6. GraphService 出参

```json
{"nodes":[{"id":"mechanism.coronary_stenosis","kind":"mechanism","label":"冠状动脉狭窄","renderMode":"diagram"}],"edges":[{"id":"rel.example","fromId":"mechanism.coronary_stenosis","toId":"mechanism.reduced_myocardial_perfusion","type":"MAY_CONTRIBUTE_TO","statementId":"statement.restricted_supply","sourceIds":["source.nhlbi_chd_causes"]}],"sources":[{"id":"source.nhlbi_chd_causes","url":"https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes"}],"graphVersion":"TO_BE_FILLED"}
```

图谱关系查询失败必须真实报告，禁止返回预先绘制的“Neo4j 实时结果”图。静态图谱 demo 应单独标注离线样例。

## 7. 测试重点

错误方向、非法 relation type、未审节点、相似中文同义词映射、缺少来源、重复 seed、Neo4j 断线和路径无结果。图谱规模按实际导入统计，不把目标数当已实现数。
