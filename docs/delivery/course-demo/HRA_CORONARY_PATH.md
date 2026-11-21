# 当前 HRA 模型上的冠脉路径演示

> 历史记录：本文描述 2026-11-20 的单条升主动脉至左前降支实现。当前全心循环与冠脉演示已扩展为多个教学阶段，旧版路径资产已从当前发行内容移除；实施方法、来源和限制以 [`HRA_HEART_FLOW.md`](HRA_HEART_FLOW.md) 为准。

## 目标与呈现

血流入口位于 3D 探索页。开启“冠脉血流演示”后，应用继续使用当前 HRA 心脏模型 `frontend/public/assets/heart.glb`，不替换成另一套病例几何。心腔降低不透明度，路径使用发光线和动态粒子叠加在 HRA 网格上；模型上的标签指出入口、经过的血管和终点：

**升主动脉 → 左冠状动脉 → 左前降支**

右侧控制卡和 3D 标签均显示路线名称。动画支持暂停、从入口重播、0.5× / 1× / 2×速度，并可继续旋转和缩放同一模型。

## 数据与生成方法

- 原始模型：Human Reference Atlas（HRA）男性心脏与血管参考 GLB，来源及许可信息见 `data/assets/model_asset_manifest.json`；许可为 CC BY 4.0。
- 模型 SHA-256：`738f4ef251728c2d52e9abb00191efa0e7d1f1b4079dc0a5451855130b49a946`。
- 路径源网格：`VH_M_ascending_aorta`、`VH_M_left_coronary_artery`、`VH_M_left_anterior_descending_artery`。
- `scripts/generate_hra_coronary_flow_routes.py` 读取 GLB 层级变换和三角网格；在每段网格上用 VTK Dijkstra 最短表面路径计算路径，再在相邻血管网格最近接点之间连接，按弧长重采样为 360 个动画采样点。
- 生成数据：`frontend/public/assets/hra-coronary-flow-routes.json`；浏览器同时校验模型 SHA-256、路径文件 SHA-256 和路径引用的网格名称。路径 JSON SHA-256：`f14310ff7c5d0692364630a8ff772b46164cf79ec4973fb5d2084f30a0cec087`。
- 重新生成需要 Python 3、NumPy、VTK：

```sh
python3 -m pip install numpy vtk
python3 scripts/generate_hra_coronary_flow_routes.py
```

## 边界和未实现项

这是一条沿**源网格表面几何配准**的路径动画，不是对血流进行的三维 CFD 求解。HRA GLB 未附管腔分割、血流速度场、压力/流量边界条件或患者级测量；当前 5 秒循环和粒子移动速度仅控制视觉播放，不代表心动周期或真实流速。动画不能用于个人诊断、分诊或治疗决策。

当前只展示拓扑连续且能从升主动脉追踪至左前降支的路径。HRA 右冠状动脉网格包含断开的连通片段；没有在缺少网格连接证据时把这些片段人为拼成流路，所以右冠分支动画尚未加入。连通分量和网格距离记录见[右冠网格连通性检查](../../evidence/course-demo/2026-11-20-live-revalidation/hra-coronary-path/test-results/hra-coronary-connectivity.json)。

要实现真正的模型内 CFD，需要先为当前模型准备可验证的冠脉管腔体积网格，确认入口/出口与壁面边界，再运行并校验求解器。该交付尚未包含这些工作，页面不会将本路径动画称作真实 CFD 流场。
