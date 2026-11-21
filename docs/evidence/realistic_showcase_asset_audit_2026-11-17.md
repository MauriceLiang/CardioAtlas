# 写实首页模型资产核验记录

> 历史核验记录：此文件记录 2026-11-17 的资产核验和当时界面状态。Realistic Human Heart 于 2026-11-21 被误移除，并于 2026-11-22 根据用户澄清恢复；当前资产状态以 `data/assets/model_asset_manifest.json` 和 `data/assets/ATTRIBUTION.md` 为准。

**日期：** 2026-11-17  
**用途：** 首页外观展示、3D 外观观察与简要导览  
**文件：** `frontend/public/assets/heart-realistic-neshallads.glb`

## 文件来源与完整性

- 该 GLB 由用户提供，CardioAtlas 将文件原样复制进项目，没有重导出或修改网格与贴图。
- GLB 内 metadata 标示标题 `Realistic Human Heart`、作者 `neshallads`、来源 [Sketchfab 模型页](https://sketchfab.com/3d-models/realistic-human-heart-3f8072336ce94d18b3d0d055a1ece089) 和许可 `CC-BY-4.0`。界面与署名文档保留作者、来源和 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 链接。
- SHA-256：`5ca211d7ced50856a70cdd0df58e38e1ba3091b2007676d62b5f393ba5629ab7`。
- 文件大小：7,555,476 bytes；GLB 2.0；1 个 scene、5 个 node、1 个 mesh 和 1 个 triangle primitive。

## 实际内容摘要

| 项目 | 文件检查结果 |
|---|---:|
| 顶点 / 三角形 | 12,013 / 22,562 |
| Mesh node 名 | `hart:ZBrush_defualt_group_Heart Tex_0` |
| Material | `Heart_Tex` |
| Base color | 2048 × 2048 PNG，1,997,931 bytes |
| Metallic-roughness | 2048 × 2048 PNG，69,273 bytes |
| Normal | 2048 × 2048 PNG，4,444,940 bytes |
| Animations / external texture URI | 0 / 0 |

模型为一个整体的外观网格，mesh 不能单独点击选择心腔、瓣膜或血管。文件不含内切面、可定位的内部结构或血流动画。首页因此只讲解可见的整体外形和表面细节；需要结构名、显隐与定位时，引导至 Human Reference Atlas 解剖模式。

## 集成范围与待验收项

- 已接入首页和 `/explore` 默认“写实外观”模式；原 BodyParts3D 外观模型保留为可选的“上一版”对照；HRA 51 网格继续承担解剖定位。
- `data/assets/model_asset_manifest.json` 保存来源、许可、hash、byte length、网格和贴图摘要；`data/assets/ATTRIBUTION.md` 保存完整署名和使用边界。
- 本地 GLB 解析、SHA-256 与 manifest 对照由 `backend/app/assets.py` 的资产检查器执行。
- 本地浏览器已在 908×927 视口确认模型加载及页面导览；跨设备性能、Canvas 拾取和用户教学效果仍需后续验收。本记录不代表临床解剖审核或教学效果研究。
