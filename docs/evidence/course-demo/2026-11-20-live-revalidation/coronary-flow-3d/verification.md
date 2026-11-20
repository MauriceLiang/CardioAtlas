# 冠脉路径演示：当前实现验收

日期：2026-11-20

## 当前实现

用户反馈指出独立 CFD 几何替换了当前心脏，且难以辨认血管路线。本次改版已将入口设为 HRA 参考模型，并在该模型上标出可追踪路线：**升主动脉 → 左冠状动脉 → 左前降支**。流线沿现有 `heart.glb` 的三段命名三角网格生成；心腔半透明显示，入口、中间血管和终点在模型上分别标记。转动或缩放时，路径和标签随同一模型变换。

路线文件由 `scripts/generate_hra_coronary_flow_routes.py` 派生，浏览器校验 GLB 和路径 JSON 的 SHA-256。来源、算法与限制见 [`HRA_CORONARY_PATH.md`](../../../../delivery/course-demo/HRA_CORONARY_PATH.md)。

## 实际执行结果

- `cd frontend && npm run build`：PASS。Vue 类型检查和 Vite 生产构建通过；仍有既有 `HeartCanvas` 大于 500 kB 分包提示。
- `cd frontend && npm run test:unit`：PASS，3/3。
- `cd frontend && CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' npm run test:coronary-flow`：PASS。实际加载 HRA `heart.glb` 和配准路径 JSON（HTTP 200）；渲染 303,649 个三角面、360 个路径采样点、12 个动态路径粒子；入口、途中血管和终点文案、播放/暂停/从入口重播及速度切换通过；0 浏览器错误、0 外部请求。
- 原始结果：[`hra-coronary-path.json`](../hra-coronary-path/test-results/hra-coronary-path.json)。
- 浏览器截图：[`hra-coronary-path.png`](../hra-coronary-path/screenshots/hra-coronary-path.png)。

## 解释边界

这项实现是**与当前 HRA 模型网格配准的冠脉路径动画**。HRA GLB 不含管腔分割、速度场、压力边界或 CFD 解；五秒动画循环只是视觉播放时长，不是心动周期，也不代表真实流速或患者个体血流。因此不能将此演示称为在 HRA 模型上运行的真实 CFD。

先前版本的 VMR `0140_H_CORO_KD` 独立 CFD 几何和相应记录保留在同目录的 `actual-cfd/` 与 [`CORONARY_CFD_SOURCE.md`](../../../../delivery/course-demo/CORONARY_CFD_SOURCE.md) 中，作为历史验收记录；它**不再是当前页面实现，也不能证明流场映射到了 HRA 心脏**。
