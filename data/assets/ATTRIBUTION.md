# 3D 资产署名与边界

## 当前界面模型

`/explore` 按由外到内的三层路径呈现模型：整体外观 → 房室分区 → 细部定位。第一层使用写实整体模型，第二层使用 BodyParts3D 派生的分区展示模型，第三层由 HRA 51 个源网格提供细部定位和结构显隐。三层使用不同资产，不能将它们描述成同一网格的剖切或医学验证结论。

### 首页与默认外观：Realistic Human Heart

项目文件 `frontend/public/assets/heart-realistic-neshallads.glb` 由用户提供。GLB 内的资产 metadata 标示标题 Realistic Human Heart、作者 neshallads、来源 Sketchfab、许可 `CC-BY-4.0`；来源记录为 [Sketchfab 模型页](https://sketchfab.com/3d-models/realistic-human-heart-3f8072336ce94d18b3d0d055a1ece089)。CardioAtlas 保留下载文件原样，未编辑几何或贴图。

建议署名：

> Realistic Human Heart by neshallads, via Sketchfab, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). CardioAtlas uses the downloaded GLB unchanged.

SHA-256：`5ca211d7ced50856a70cdd0df58e38e1ba3091b2007676d62b5f393ba5629ab7`；大小 7,555,476 bytes；1 个整体网格、12,013 顶点、22,562 三角形；包含 2K base-color、metallic-roughness 和 normal 贴图。单一整体网格不可按心腔或瓣膜拾取；模型本身不含切面、内部独立结构或血流动画。CardioAtlas 将其用于首页外观展示和简要导览，不把它用作结构定位或医学结论。

### 第二层：房室分区展示：BodyParts3D

`frontend/public/assets/heart-bodyparts3d-v4-original.glb` 来自 [OrganUI Heart](https://github.com/organui/heart-3d)，底层素材来自 BodyParts3D 4.0 子集，CC BY 4.0。SHA-256：`b80a727d022a4ab07ccfcf15caccc228eaccb6d69ec0e72923324946ac35a946`。

建议署名：

> BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International. GLB distributed by OrganUI Heart.

此模型用于从整体外观深入到房室和近端血管分区，不接入 HRA mesh-to-entity 映射。它包含右/左心房、心室壁与心室腔、近端大血管及部分冠脉共 11 个命名网格，静态呈现，不含瓣膜、患者特定结构或病灶。当前页面在这一层提供整体旋转浏览，不提供逐网格点选；更细的结构定位由下一层 HRA 模式承担。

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
- CardioAtlas 的网格到知识实体映射仍为 `draft`，需要本项目审核；上游 HRA 的审核记录不代替 CardioAtlas 审核。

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
- Realistic Human Heart（neshallads）：https://sketchfab.com/3d-models/realistic-human-heart-3f8072336ce94d18b3d0d055a1ece089
- 旧模型来源与转换记录：https://github.com/organui/heart-3d/blob/main/docs/MODEL_PROVENANCE.md
