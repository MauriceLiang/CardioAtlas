# 外观单网格模型移除复核

> 历史记录：2026-11-22 用户澄清后已被 [模型恢复记录](model-restoration-2026-11-22.md) 取代；本文件如实记录 2026-11-21 当时的误解与执行状态，不代表当前资产状态。

**日期：** 2026-11-21  
**需求：** 用户反馈截图中的模型用途有限，要求移除。  
**范围：** 仅移除 Realistic Human Heart 外观展示资产；保留 HRA 解剖模型与 BodyParts3D 房室分区模型。

## 变更

- 删除 `frontend/public/assets/heart-realistic-neshallads.glb`（7,555,476 bytes，原 SHA-256：`5ca211d7ced50856a70cdd0df58e38e1ba3091b2007676d62b5f393ba5629ab7`）。此文件只有一个整体网格，无法按心腔、瓣膜或其他结构单独定位。
- 从当前 `model_asset_manifest.json` 移除对应资产项，并从首页与 3D 模型切换中删除该模式。
- 首页和 `/explore` 默认切换到 Human Reference Atlas 51 网格心脏模型；BodyParts3D 的 11 网格房室分区视图保留为可选模式。
- 更新后端资产校验器、恢复 smoke 的首页资产故障注入目标、当前署名、架构与交付说明。2026-11-17 的核验文档和日志保留为历史记录，并附当前已移除说明。

## 实际验证

| 检查 | 结果 |
|---|---|
| `cd frontend && npm run build` | **PASS**。Vue 类型检查与 Vite 生产构建完成。HeartCanvas chunk 646.34 kB，仍有超过 500 kB 的既有构建提醒。 |
| `cd frontend && npm run test:unit` | **PASS：3/3**。 |
| `cd backend && ./.venv/bin/python -m scripts.verify_asset` | **PASS**。HRA 文件 SHA-256 `738f4ef2…b49a946`，51 meshes、159,617 vertices、317,624 triangles；BodyParts3D 资产也通过 manifest/hash 清单核对。 |
| `cd backend && ./.venv/bin/python -m unittest discover -s tests -v` | **PASS：48 项**；Neo4j 集成测试 3 项因本机未配置 Neo4j 而跳过，共 51 项。 |
| 本机 Vite 开发服务器 | **PASS**。当前工作区运行于 `http://127.0.0.1:5175/explore`；HRA 和 BodyParts3D GLB 分别返回 HTTP 200，字节数与 manifest 一致。已删除模型的旧路径返回 SPA 的 HTML 回退页（不是 GLB 文件）。原有 5174 服务未中断。 |
| `cd frontend && CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' npm run test:recovery` | **未取得浏览器验证结果**。Chrome 在启动时以 `SIGABRT` 退出，测试尚未执行页面断言。没有据此宣称页面已人工核对。 |

## 验收边界

前端构建、静态类型、当前两份 GLB 的 hash/结构核验、本机后端测试和模型文件 HTTP 请求通过。由于这次运行的 Chrome 进程无法启动，首页画面与实际切换操作尚未截图级目视复核；没有伪造截图或 UI 结果。旧外观模型历史核验记录不能代表当前应用状态。
