# 写实心脏模型恢复与简化模型移除记录

**日期：** 2026-11-22
**触发：** 用户澄清要删除的是截图中的粉色/浅褐色 BodyParts3D 房室分区模型，并恢复此前移除的写实心脏模型。

## 处理结果

- 从 2026-11-21 误删资产的父提交 `dbd2da9^` 恢复 `frontend/public/assets/heart-realistic-neshallads.glb`；恢复文件与先前资产记录一致，SHA-256 为 `5ca211d7ced50856a70cdd0df58e38e1ba3091b2007676d62b5f393ba5629ab7`。
- 删除 `frontend/public/assets/heart-bodyparts3d-v4-original.glb`，并从模型清单、画布模式、首页/探索入口和资源失败检查中移除这套简化分区模型。
- 首页重新把 Realistic Human Heart 作为主要外观模型展示；`/explore` 的“整体外观”使用该模型，“细部定位”和全心血流继续使用 HRA 51 网格模型。
- 恢复模型是单一整体网格，只用于外形与表面细节观察，不提供独立心腔、瓣膜拾取、剖切或血流模拟。HRA 与写实模型是不同的独立资产，不宣称网格之间存在一一对应。
- 署名保留 neshallads、Sketchfab 来源和 CC BY 4.0；使用用户提供的 GLB 原文件。

## 实际核验

| 命令/检查 | 结果 |
|---|---|
| `shasum -a 256 frontend/public/assets/heart-realistic-neshallads.glb` | PASS；`5ca211d7ced50856a70cdd0df58e38e1ba3091b2007676d62b5f393ba5629ab7` |
| `cd backend && ./.venv/bin/python -m scripts.verify_asset` | PASS；HRA `heart.glb` 为 51 网格、159,617 顶点、317,624 三角形；写实资产为 1 网格、12,013 顶点、22,562 三角形、7,555,476 bytes。 |
| `cd backend && ./.venv/bin/python -m unittest tests.test_s0.SprintZeroTests.test_actual_model_and_coronary_mappings_match_hash` | PASS；1/1。 |
| `cd frontend && npm run test:unit` | PASS；3/3。 |
| `cd frontend && npm run build` | PASS；Vue 类型检查和 Vite 生产构建完成。HeartCanvas 分包为 644.66 kB，超过 500 kB 建议值。 |
| 生产产物模型文件清单 | PASS；`frontend/dist/assets/` 包含 `heart-realistic-neshallads.glb` 和 `heart.glb`，不包含 BodyParts3D GLB。 |
| `git diff --check` | PASS。 |

## 未完成核验

- **浏览器视觉验收：未测。** 内置浏览器初始化调用等待 30 秒后超时；随后尝试启动本地 Vite 服务时，受限环境返回 `listen EPERM`。本记录不声称已在页面中目视确认模型尺寸、首页布局或交互。需要在可运行本地服务的浏览器环境中补做首页和 `/explore` 的模型载入、旋转缩放与路由切换截图。
- 目标设备帧率、首次加载性能和演示录屏未在本次工作中复测；这些仍属于项目 G0/课程验收待办。

## 相关资产与说明

- 当前模型许可与边界：[资产署名](../../data/assets/ATTRIBUTION.md)、[来源与许可清单](../data/26_数据来源与素材授权.md)
- 当前模型设计：[三维模型与动画资产设计](../architecture/10_三维模型与动画资产设计.md)
- 2026-11-21 的操作历史：[模型移除记录](model-retirement-2026-11-21.md)
