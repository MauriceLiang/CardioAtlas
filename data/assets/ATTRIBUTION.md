# 3D 资产署名与边界

## 当前界面模型

当前界面使用两份用途不同的模型：Realistic Human Heart 用于首页和整体外观导览；HRA 51 网格模型用于细部定位及血流路径演示。它们是不同来源和拓扑的独立资产，不能将其描述成同一网格的剖切或医学验证结论。

### 首页与整体外观：Realistic Human Heart

项目文件 `frontend/public/assets/heart-realistic-neshallads.glb` 由用户提供。GLB metadata 标示标题 Realistic Human Heart、作者 neshallads、来源 Sketchfab、许可 CC BY 4.0。CardioAtlas 保留下载文件原样，不编辑几何或贴图。

SHA-256：`5ca211d7ced50856a70cdd0df58e38e1ba3091b2007676d62b5f393ba5629ab7`；大小 7,555,476 bytes；1 个整体网格、12,013 顶点、22,562 三角形；包含 2K base-color、metallic-roughness 和 normal 贴图。

建议署名：

> Realistic Human Heart by neshallads, via Sketchfab, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). CardioAtlas uses the downloaded GLB unchanged.

模型为一个整体外观网格，不能单独拾取心腔、瓣膜或血管；不含内切面或血流动画。CardioAtlas 仅用于整体形态与表面细节导览；结构搜索、显隐、定位和血流演示由 HRA 模式承担。该模型不构成临床解剖审核或诊断工具。

### 解剖定位：Human Reference Atlas

`/assets/heart.glb` 使用以下 Human Reference Atlas (HRA) 数据：

- **Heart, Male v1.3**，Kristen Browne、Heidi Schlehlein，HuBMAP；[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)；[数据记录与 DOI](https://doi.org/10.48539/HBM564.WKNG.249)。
- **Blood Vasculature, Male v1.3**，Kristen Browne、Heidi Schlehlein，HuBMAP；[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)；[数据记录与 DOI](https://doi.org/10.48539/HBM473.XTPP.725)。

建议署名文本：

> 3D 解剖模型：Human Reference Atlas (HuBMAP)，Kristen Browne、Heidi Schlehlein，CC BY 4.0。CardioAtlas 将男性心脏模型与其心脏血管子树合并为一个可交互场景，省略其他全身血管；保留源网格、标签和 ontology ID。

处理记录：

- 心脏 GLB 的全部结构与心脏血管 GLB 中 `VH_M_blood_vasculature_of_heart` 子树被合并；其他器官的血管未包含。
- GLB 转换只重排二进制 buffer 和索引以打包选中网格；未编辑网格形状、坐标、标签或颜色。
- 查看器会统一缩放和居中以适配画布；此变换仅影响显示，不修改资产几何。
- 解剖定位模式以 HRA 心脏子模型为中心；10 段远端大血管初始隐藏，但仍包含在资产和可搜索结构列表中。“全结构”会显示全部节点并适配全景。
- 输入地址、SHA-256、crosswalk、导出网格清单及本地资产哈希记录在 `model_asset_manifest.json`。
- CardioAtlas 的网格到知识实体映射按项目所有者指示作为正式教学资料发布；这不构成临床解剖审核。上游 HRA 的审核记录仅说明源资产情况。

边界：

- 模型来自单一男性 Visible Human 参考标本，不是患者影像，也不代表所有人的个体差异。
- 模型是静态解剖参考，不含病灶、心动周期、血流仿真、测量或诊疗用途。
- HRA 源模型中存在节点名与官方 label / ontology 信息不一致的个例。界面显示官方 crosswalk 的 label 与 ontology ID，不按节点名推断解剖含义。

## 官方来源

- HRA 3D Reference Library：https://humanatlas.io/3d-reference-library
- Heart, Male v1.3 GLB：https://cdn.humanatlas.io/digital-objects/ref-organ/heart-male/v1.3/assets/3d-vh-m-heart.glb
- Heart, Male v1.3 crosswalk：https://cdn.humanatlas.io/digital-objects/ref-organ/heart-male/v1.3/assets/crosswalk.csv
- Blood Vasculature, Male v1.3 GLB：https://cdn.humanatlas.io/digital-objects/ref-organ/blood-vasculature-male/v1.3/assets/3d-vh-m-blood-vasculature.glb
- Blood Vasculature, Male v1.3 crosswalk：https://cdn.humanatlas.io/digital-objects/ref-organ/blood-vasculature-male/v1.3/assets/crosswalk.csv
- CC BY 4.0：https://creativecommons.org/licenses/by/4.0/
- 旧模型来源与转换记录：https://github.com/organui/heart-3d/blob/main/docs/MODEL_PROVENANCE.md
