# 面向冠心病健康宣教与医患沟通的可视化智能辅助平台技术说明

## 1. 项目目标与边界

CardioAtlas 是面向冠心病健康宣教与医患沟通的可视化智能辅助平台。它把心脏三维解剖、医学知识图谱、来源可追溯检索与安全问答整合为一个学习工作区。平台不提供医疗服务，不用于个人诊断、分诊、风险评分、处方或治疗决策。

项目所有者已指定当前仓库内现有资料统一作为正式数据使用。正式状态 `approved` 只表示项目发布状态，不表示医护审核、临床验证或真实用户研究。未填写的审核人员信息保持为空，不作推断。

## 2. 功能组成

1. 首页与工作区导航。
2. 3D 解剖探索、结构检索、显隐和定位。
3. 心脏与冠状动脉血流路径说明。
4. 医学百科目录与实体详情。
5. Neo4j 知识关系图。
6. 本地 FTS5 和可选向量检索。
7. 带证据引用的智能问答、急症拦截和本地会话管理。

## 3. 系统架构

```text
Vue 3 + TypeScript + Vite
        │ /api/v1
        ▼
FastAPI + Pydantic
   ├── Neo4j：Entity / Relation / Statement / Source
   ├── SQLite FTS5：正式知识索引
   ├── 本地 JSONL：百科、来源摘要、网格科普和场景
   └── Three.js：GLB 网格加载、结构显隐和定位
```

API 统一使用 `/api/v1`，成功响应为 `{data, meta}`，失败响应为 `{error, meta}`，每次请求附 `request_id`。所有有效知识与辅助资料走同一正式数据路径，不存在独立白名单、演示数据库或运行开关。

## 4. 当前正式数据

| 类型 | 数量 | 位置 |
|---|---:|---|
| Source | 24 | `data/seeds/sources.jsonl` |
| Entity | 81 | `data/seeds/entities.jsonl` |
| Statement | 198 | `data/seeds/statements.jsonl` |
| Relation | 105 | `data/seeds/relations.jsonl` |
| KnowledgeChunk | 92 | `data/knowledge_chunks.jsonl` |
| Scene | 1 | `data/scenes/` |
| 百科条目 | 81 | `data/encyclopedia_articles.jsonl` |
| 网格科普 | 45 | `data/heart_mesh_education.jsonl` |
| 来源组织稿 | 14 | `data/corpus/` |
| QA 案例 | 33 | `data/qa/qa_cases.jsonl` |

当前有效内容状态均为 `approved`。来源包含 NIH/NHLBI、NLM/MedlinePlus、NCBI Bookshelf、AHA、AHRQ 和开放获取期刊；内容以来源元数据和原创概述组成，不复制未经许可的全文或媒体。

## 5. 检索与问答

SQLite FTS5 提供词法检索；可选本地 FastEmbed/ONNX 模型生成向量，由 FAISS 或 SQLite exact cosine 排序，并使用 RRF 融合。问答引用 `KnowledgeChunk → Statement → Source`。LLM 默认关闭；模型不可用时保留检索摘录和证据不足状态。

当前索引与检索质量须以本次提交下的实际构建和评估记录为准。历史评估值只代表当时的数据与环境，不代表本次修改后的实时结果。

## 6. 三维模型

写实整体模型用于外观展示；HRA 51 网格参考模型用于结构定位与路径说明。参考模型来自单一男性标本，不是患者影像或个体解剖。冠状动脉狭窄剖面属于原理示意，不显示个体病灶、定量狭窄或仿真血流。来源和许可证见 [`data/assets/ATTRIBUTION.md`](../../../data/assets/ATTRIBUTION.md)。

## 7. 隐私与安全

系统不得进行诊断、分诊、严重程度评分、疾病概率评估、自动开药或治疗决策。不要录入真实个人健康信息。对话在本机去标识化存储并可删除；如果用户启用远端 LLM，去标识的问题可能发送至所配置的模型服务。急症内容优先显示联系当地紧急医疗服务的提示。

## 8. 运行与验收

完整配置、正式数据导入、索引和启动命令见[从零复现与部署运维](../32_从零复现与部署运维.md)。旧运行记录仍在 `docs/evidence/`，只说明当时提交、数据和设备状态。2026-12-03 的正式化变更尚未执行测试或完整端到端浏览器旅程；未测项不据历史结果标记为通过。

## 9. 资料来源与署名

医学来源及资产许可说明见 [`SOURCE_ATTRIBUTION.md`](SOURCE_ATTRIBUTION.md) 和 [`data/assets/ATTRIBUTION.md`](../../../data/assets/ATTRIBUTION.md)。本报告不声称真实医生/医院审核、临床有效性研究、医疗器械认证或真实患者用户研究。
