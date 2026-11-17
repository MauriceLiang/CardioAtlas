# 3D 模型由外到内的讲解层级

日期：2026-11-17

`/explore` 的可见层级名称改为“整体外观 → 房室分区 → 细部定位”，不再以版本先后介绍中间层。

1. **整体外观**：Sketchfab 写实心脏单一整体网格，用于观察外形与表面血管；不含切面和独立心腔网格。
2. **房室分区**：BodyParts3D 派生的 11 个网格，呈现左右心房、心室壁与心室腔、近端大血管和部分冠脉。当前是静态分区展示，不含瓣膜，也不提供逐网格点选或隐藏。
3. **细部定位**：HRA 参考资产的 51 个源网格，包含心腔、瓣膜、乳头肌和心脏血管，支持结构选择与显隐；本项目网格映射仍待审核。

![房室分区层页面](/Users/maurice/Documents/code/CardioAtlas/CardioAtlas_v1.3_Agent_交付包/docs/evidence/model-learning-path-2026-11-17.png)

验证：`npm run build`（`frontend/`）通过；Vite 仍提示 HeartCanvas 产物超过 500 KB 默认 chunk 提示阈值。
