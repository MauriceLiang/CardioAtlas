# 心脏模型选型复核

> 历史记录：此复核记录的是 2026-11-17 的选型状态。Realistic Human Heart 曾于 2026-11-21 被误移除，并于 2026-11-22 恢复；BodyParts3D 模型同期移除。当前资产和界面以[模型恢复记录](model-restoration-2026-11-22.md)为准。

**日期：** 2026-11-17  
**触发原因：** 用户要求将其提供的 Realistic Human Heart 用作首页外观展示和简要讲解。  
**结论：** 首页和 `/explore` 默认加载写实模型；上一版 BodyParts3D 保留为对照；HRA 51 网格模型继续负责结构定位。

## 模型用途

| 模型 | 用途 | 几何规模 | 范围 |
|---|---|---:|---|
| Realistic Human Heart by neshallads | 首页和 `/explore` 写实外观、入门导览 | 1 mesh；12,013 顶点 / 22,562 三角形 | 单一外观网格；不含可拾取内部结构或切面 |
| BodyParts3D / OrganUI Heart | `/explore` 上一版外观对照 | 11 mesh；56,404 顶点 / 96,724 三角形 | 保留上一版外观，不复用 HRA 映射 |
| Human Reference Atlas | `/explore` 解剖定位 | 51 mesh；159,617 顶点 / 317,624 三角形 | 搜索、显隐、选择及 Entity 深链接 |

Sketchfab metadata 标注 Realistic Human Heart 为 neshallads 创作、CC BY 4.0。该模型拥有 base-color、metallic-roughness 和 normal 三张 2K 贴图；用户提供文件的完整 hash、材质摘要与范围检查见 [写实首页模型资产核验记录](realistic_showcase_asset_audit_2026-11-17.md)。

## 当前实现

首页包含写实 3D 模型、旋转/缩放提示和外部形态、表面贴图、内部结构范围说明；署名与许可链接可见。`/explore` 将写实模型与上一版 BodyParts3D 放在同一外观切换组，HRA 解剖定位单独呈现。目标 GLB 通过 hash 检查并加载后，当前模型淡出、目标模型淡入并轻微缩放；这是场景切换，不表示两个网格之间存在结构对应。带 `entityId` 的深链接自动进入 HRA；任一外观模型加载失败时会提示并切换到 HRA。外观模式不注册解剖拾取。

## 资产校验记录

| 资产 | 路径 | SHA-256 | 网格 / 顶点 / 三角形 | 当前用途 |
|---|---|---|---:|---|
| Realistic Human Heart | `frontend/public/assets/heart-realistic-neshallads.glb` | `5ca211d7ced50856a70cdd0df58e38e1ba3091b2007676d62b5f393ba5629ab7` | 1 / 12,013 / 22,562 | 首页和默认外观展示 |
| BodyParts3D 派生模型 | `frontend/public/assets/heart-bodyparts3d-v4-original.glb` | `b80a727d022a4ab07ccfcf15caccc228eaccb6d69ec0e72923324946ac35a946` | 11 / 56,404 / 96,724 | 上一版对照 |
| HRA 男性参考模型 | `frontend/public/assets/heart.glb` | `738f4ef251728c2d52e9abb00191efa0e7d1f1b4079dc0a5451855130b49a946` | 51 / 159,617 / 317,624 | 解剖定位 |

本轮 `npm run typecheck`、Vite 生产构建和 `scripts.verify_asset` 通过。908×927 本地浏览器视口确认首页模型和讲解已显示，三种模型切换正常；从写实外观切入 HRA 时，观察到新模型载入后淡入、旧模型淡出的过渡，控制台无错误。截图见 [首页模型展示](home-realistic-showcase-2026-11-17.jpg) 和 [写实外观切换到解剖定位的过渡帧](model-transition-showcase-to-reference-2026-11-17.jpg)。Canvas 结构拾取、其他目标设备性能和用户教学效果仍需实际复核。

