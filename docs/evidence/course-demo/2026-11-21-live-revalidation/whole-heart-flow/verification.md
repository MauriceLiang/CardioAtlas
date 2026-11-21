# 全心循环与冠脉血流路径验收

**实测日期：** 2026-11-21（Asia/Shanghai）
**范围：** 课程演示功能，不是临床仿真或临床验证。

## 实际执行

| 命令 | 结果 |
| --- | --- |
| `PYTHONPATH=/private/tmp/cardioatlas-cfd-py:/private/tmp/cardioatlas-vtk python3 scripts/generate_hra_heart_flow_routes.py` | PASS；NumPy 2.5.5、VTK 9.7.2；10 阶段、22 条路线、41 个不同路径网格；最大相邻网格间距 2.629 mm（生成器拒绝超过 3.5 mm 的路线）。详情见 [`path-generation.json`](test-results/path-generation.json)。 |
| `cd frontend && npm run test:unit` | PASS；3/3 前端单元测试通过，包括知识动作跳转到全心血流入口。 |
| `cd frontend && npm run build` | PASS；Vue 类型检查和 Vite 生产构建通过。构建提示 `HeartCanvas` 分包为 648.20 KB，超过 500 KB 建议阈值。 |
| `cd frontend && CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' npm run test:heart-flow` | PASS；Playwright + Chrome WebGL/SwiftShader；检查全心 7 阶段和冠脉 3 阶段切换、路线映射、汇流/分支拆分、模型外循环说明、四步冠脉剖面、播放/暂停/重播/速度、资源载入和页面错误。原始结果见 [`whole-heart-flow.json`](test-results/whole-heart-flow.json)。 |
| `shasum -a 256 -c MANIFEST.sha256` | PASS；222 项文件 SHA-256 校验全部通过。 |

## 浏览器结果

- 当前模型使用 HRA `heart.glb`，模型文件和路径资产均 HTTP 200；页面渲染 626,033 个三角形。
- 全心循环 7 个阶段和冠脉循环 3 个阶段共引用 22 条配准路径：上下腔静脉分别回到右心房；右心流出步骤由右心侧分向左右肺动脉，不建立腔静脉与肺动脉的一对一配对；四支肺静脉分别汇入左心房，左心流出路线独立开始于左心房；主动脉体循环输出和模型外组织交换/静脉回流另分步骤说明。冠脉模式另含 4 个概念剖面步骤。验收实际点击主导航“血流演示”，并检查旧 `/mechanism` 深链和 `demo=coronary_stenosis` 查询跳转到新演示。
- 30 个移动标记可随播放控制沿当前阶段路径前进；切换阶段时只显示该阶段路线。
- 页面 JavaScript/console 错误 0，外部网络请求 0。Smoke fixture 对健康检查和视觉 manifest 使用本地 mock；验收重点为真实 3D 资产、画布渲染和路径交互，不代表后端或 Neo4j 旅程复测。

## 截图

- [体静脉回流到右心房](screenshots/whole-heart-systemic-venous-return.png)
- [右心流出并分向左右肺动脉](screenshots/whole-heart-right-heart-pulmonary-outflow.png)
- [肺部气体交换（模型外说明）](screenshots/whole-heart-lung-exchange-off-model.png)
- [四支肺静脉汇入左心房](screenshots/whole-heart-pulmonary-veins-left-atrium.png)
- [左心经主动脉瓣流出](screenshots/whole-heart-left-heart-aortic-output.png)
- [主动脉输出与体循环](screenshots/whole-heart-aortic-output.png)
- [体循环组织交换和静脉回流（模型外说明）](screenshots/whole-heart-systemic-return-off-model.png)
- [冠状动脉供血](screenshots/coronary-arterial-supply.png)
- [冠脉狭窄原理四步剖面](screenshots/coronary-stenosis-principle.png)
- [心肌微循环（模型外说明）](screenshots/coronary-microcirculation-off-model.png)
- [冠状静脉回流](screenshots/heart-flow-coronary-venous-return.png)

## 医学核对与模型边界

循环方向、心腔瓣膜、冠脉起源、肺静脉和冠状静脉回流依据 NHLBI、NCBI Bookshelf 资料整理，链接及逐阶段表述见 [`HRA_HEART_FLOW.md`](../../../../delivery/course-demo/HRA_HEART_FLOW.md)。

路径贴合源模型可见网格表面；心腔和瓣膜连接处使用模型几何中心引导的方向示意线，未验证为腔内中心线。源 GLB 没有可验证的血管管腔分割、压力边界、速度场或心动周期数据，因此验收不把动画称为 CFD 或管腔内的实测血流。肺部、全身微循环、冠脉微循环及模型未连通的冠脉分支作文字说明，不用直线伪造连续流路。红/蓝表示相对含氧状态，真实血液不是蓝色。

本轮浏览器使用 SwiftShader，不用于推断目标 Mac GPU 性能；没有教师用户测试或临床审核。
