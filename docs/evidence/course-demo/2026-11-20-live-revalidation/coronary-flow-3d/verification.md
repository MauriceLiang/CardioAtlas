# 冠脉供血演示整合至 3D 工作区

日期：2026-11-20
入口：`/explore?mode=previous&demo=coronary_stenosis`；旧 `/mechanism` 路由兼容重定向。

## 实现范围

- 演示进入包含升主动脉、左冠状动脉树、右冠状动脉树实际独立网格的 BodyParts3D 分区心脏。
- 3D 场景对三段血管网格做按路径顺序的脉冲高亮，视觉提示“升主动脉 → 左/右冠状动脉树”；高亮仅帮助定位，不宣称是实时血流模拟。
- 四个步骤、播放/暂停、重置、来源和剖面原理图整合在同一 3D 工作区；剖面的斑块与变窄只属于独立概念图，不是模型病灶。
- 旧 `/mechanism?sceneId=...&step=...` 链接保留场景与步骤并跳转到 3D 工作区。没有通过此调整改变内容的 `draft` 状态、mesh manifest 或医学来源。

## 实测与检查

- 内置浏览器：加载 `/explore?mode=previous&demo=coronary_stenosis`，确认 BodyParts3D 模型呈现、主动脉与左右冠脉网格高亮、四步图文控件可用；通畅、斑块、变窄、供血受限步骤均已切换。
- 深链：打开 `/mechanism?sceneId=scene.coronary_stenosis&step=narrowed`，确认跳转至 `/explore` 并保留 `step=narrowed`。
- Playwright 隔离夹具：`cd frontend && CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' node scripts/s4-mechanism-diagram-smoke.mjs`：**PASS**，验证旧路由跳转、模型模式、四步切换、上/下一步、播放/暂停、重置和来源卡；0 外部请求、0 页面错误。脚本使用 fixture 场景和 fixture 来源，不代表真实 API/课程数据验收；原始 JSON 与截图见 [`automated-fixture/`](./automated-fixture/)。
- `cd frontend && npm run build`：通过；Vue 类型检查和 Vite 生产构建通过。仍提示 `HeartCanvas` 分包超过 500 kB。
- `cd frontend && npm run test:unit`：3/3 通过。
- 完整 `course-demo-journey.mjs` 课程端到端旅程本轮未重跑；该夹具结果不替代课程六项 C1–C6 全量签收。
- 内置浏览器中的 3D 视图已现场复核；Playwright fixture 截图已保存为仓库证据，内置浏览器的交互截图未另存。生产级流体仿真、患者病灶以及临床评估均不在本次实现范围内。
