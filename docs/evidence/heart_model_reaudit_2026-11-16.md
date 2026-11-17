# HRA 心脏模型复核记录

**日期：** 2026-11-17  
**复核范围：** 官方来源与许可、输入/输出完整性、模型结构、桌面页面加载与取景。  
**结论：** 新资产 hash 与结构清单一致；浏览器能够加载并切换心脏聚焦/全结构视图。项目内解剖语义映射尚未审核，Canvas 鼠标拾取和目标设备性能仍需复核，因此不宣布 G0/G1 完成。

## 来源与许可

当前模型由两份 Human Reference Atlas (HuBMAP) 男性 v1.3 GLB 合并：

| 来源 | DOI | 输入 SHA-256 | 使用范围 |
|---|---|---|---|
| 3D Reference Organ for Heart, Male v1.3 | [10.48539/HBM564.WKNG.249](https://doi.org/10.48539/HBM564.WKNG.249) | `689df039c8bc264ea06a44cd926762976f0666c0ff2dc532d046409b185e6b0c` | 官方心脏模型全部 14 个结构网格 |
| 3D Reference Organ for Blood Vasculature, Male v1.3 | [10.48539/HBM473.XTPP.725](https://doi.org/10.48539/HBM473.XTPP.725) | `3a9fe60549769f3a27c15a0901a055e7c4fd3a9f4a37f39a77f5047f0166d4c3` | 官方 GLB 中 `VH_M_blood_vasculature_of_heart` 心脏血管子树的 37 个结构网格 |

两项均按 HRA 数据记录标注 CC BY 4.0。CardioAtlas 合并模型并保留源节点名、crosswalk 标签、ontology ID、材质和几何；合并过程重排 GLB 二进制 buffer，不重新建模或修改顶点。来源 crosswalk 的下载地址和 hash 记录在 `data/assets/model_asset_manifest.json`，可用 `backend/scripts/prepare_heart_asset.py` 复现。

**来源元数据差异：** Blood Vasculature 的一处 metadata 描述文字写有 “female”，但数据记录标题、官方 URL、GLB 节点前缀和 crosswalk 均标注 Male v1.3。界面与本记录依照这些一致字段标记来源，并保留该差异供复核。

## 资产与页面结果

| 项目 | 当前结果 |
|---|---|
| 当前 GLB | `frontend/public/assets/heart.glb` |
| 当前资产 SHA-256 | `738f4ef251728c2d52e9abb00191efa0e7d1f1b4079dc0a5451855130b49a946` |
| 大小 | 6,917,536 bytes |
| 网格 / 顶点 / 三角形 | 51 / 159,617 / 317,624 |
| 原始模型回退 | `heart-bodyparts3d-v4-original.glb`，保留原始 SHA-256 `b80a727d022a4ab07ccfcf15caccc228eaccb6d69ec0e72923324946ac35a946` |
| 资产校验 | `uv run --env-file .env --locked python -m scripts.verify_asset` 通过；GLB、manifest、mesh map、必需冠脉映射和 SHA-256 一致 |
| 前端类型检查 | `npm run typecheck` 通过 |
| 浏览器状态 | Chrome 1440×1000 打开 `/explore`；模型状态 `ready`，51 个网格载入，无页面或控制台错误 |
| 心脏聚焦 | 默认隐藏 10 段延伸至颈部/下方的远端大血管，显示 41/51；心脏、瓣膜、冠脉和近端血管位于初始视野 |
| 全结构视图 | 点击“全结构”后显示 51/51，并将完整心脏血管模型置入视野；“心脏聚焦”可恢复初始视图 |

![HRA 心脏聚焦视图](heart-model-acceptance-2026-11-16.png)

![HRA 全结构视图](heart-model-full-view-2026-11-16.png)

本次视图复核是本地桌面 Chrome 的可视检查，不代表目标设备性能基准，也不替代鼠标点击/射线拾取的独立回归。前端服务为 `http://127.0.0.1:5174/`，后端为 `http://127.0.0.1:8001/`。后端健康接口显示 Neo4j `ok`、`visual_asset=verified`；整体 `degraded` 是因为内容仍待审核、检索索引为空且向量检索/LLM 未配置。

后续增加的“心内透视”控件用于将四个心腔表面设为半透明；该变更通过 `npm run typecheck` 和生产构建，透视效果尚未目视验收。

## 映射和使用边界

- CardioAtlas mesh 到知识实体的两条冠脉映射继续为 `draft`；未经真实审核人核对，不会把 HRA 来源标签视为项目已审核的医学结论。
- GLB 节点名与官方 crosswalk 标签存在不一致的实例。界面使用 crosswalk 标签和 ontology ID，不按节点名自行推断。
- 该模型来自单一男性 Visible Human 参考标本，适用于静态解剖定位，不是患者影像，不包含病灶、心动周期、血流模拟或诊疗功能。
- 原 `docs/evidence/asset_audit.md` 记录的是已完成的 BodyParts3D 回退资产审计，本文件作为 HRA 当前模型的追加记录，不覆盖历史证据。

## 尚未关闭

1. 复核模型 Canvas 上直接点选网格的射线拾取和旋转/缩放后朝向。
2. 在目标桌面与窄屏设备记录加载性能、帧率及显存数据，并保存最终演示录屏。
3. 由真实审核人逐项审核两条 coronary mesh 映射和关联教学内容，补齐审核记录。
