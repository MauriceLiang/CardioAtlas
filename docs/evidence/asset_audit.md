# Sprint 0 / G0 模型素材审计

**审计日期：** 2026-11-15  
**结论：** G0 素材来源、许可、文件完整性、网格清单与冠脉浏览器点选通过。该结论不等同于临床解剖审核。

## 文件与来源

| 项目 | 实测值 |
|---|---|
| 本地文件 | `frontend/public/assets/heart.glb` |
| GLB 版本 / 字节数 | glTF 2 / 2,524,400 bytes |
| SHA-256 | `b80a727d022a4ab07ccfcf15caccc228eaccb6d69ec0e72923324946ac35a946` |
| 本地获取日期 | 2026-11-15 |
| 直接来源 | [OrganUI Heart GLB](https://raw.githubusercontent.com/organui/heart-3d/main/public/models/heart.glb) |
| 来源与转换记录 | [OrganUI 模型来源文档](https://github.com/organui/heart-3d/blob/main/docs/MODEL_PROVENANCE.md) |
| 上游原始素材 | BodyParts3D 4.0 IS-A OBJ 子集；[官方许可](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html)为 CC BY 4.0 |
| GLB 内版权字段 | `BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International` |

`shasum -a 256 frontend/public/assets/heart.glb` 与后端 glTF 头/JSON chunk 审计均得到同一 hash。上游转换了 BodyParts3D 子集并提供来源映射；CardioAtlas 复制上游 GLB，未改动网格。MIT 许可适用于上游应用代码，不用于替代模型自身的 CC BY 4.0 许可。署名文本见 `data/assets/ATTRIBUTION.md`。

## 实际结构清单

本地 glTF JSON 含 11 个顶层节点、11 个 mesh；11 个节点均无子节点，节点名与 mesh 名相同。总计 56,404 个顶点、96,724 个三角形、11 个材质。下表数值由本地 GLB accessor 计数；源概念编号来自上游来源清单。

| GLB 节点 / mesh 名 | 来源概念 | 顶点 | 三角形 | 说明 |
|---|---:|---:|---:|---|
| `right-atrium` | FMA9457 | 9,887 | 17,784 | |
| `left-atrium` | FMA9531 | 4,284 | 7,544 | |
| `ventricular-wall` | FMA13884 | 21,053 | 37,442 | |
| `right-ventricle` | FMA9291 | 973 | 1,918 | 腔面表示，不表示心肌组织 |
| `left-ventricle` | FMA9466 | 879 | 1,722 | 腔面表示，不表示心肌组织 |
| `ascending-aorta` | FMA3736 | 229 | 396 | |
| `aortic-arch` | FMA3768 | 381 | 670 | |
| `pulmonary-trunk` | FMA8612 | 871 | 1,302 | |
| `superior-vena-cava` | FMA4720 | 318 | 598 | |
| `left-coronary` | FMA50040 | 8,008 | 12,666 | 左冠脉树为一个 mesh 组 |
| `right-coronary` | FMA50039 | 9,521 | 14,682 | 右冠脉树为一个 mesh 组 |

冠脉映射以实际 mesh 名写入 `data/assets/mesh_map.json`：左侧 `anatomy.left_coronary_artery` → `left-coronary`，右侧 `anatomy.right_coronary_artery` → `right-coronary`。两个映射保留 `draft`，尚未经过临床解剖专家审核。

## 运行验证

- `uv run python -m scripts.verify_asset`：PASS；本地 hash、长度、GLB 版本、节点/mesh 名、数量和映射一致。
- `npm run test:g0`：使用本机 Google Chrome Headless / SwiftShader，在 1440×900 视口加载模型；通过实际鼠标拾取验证左右冠脉稳定 ID、高亮、视角旋转、10 次连续选择/重置、路由离开时移除 canvas、重新进入时恢复加载；浏览器控制台和 HTTP 错误为空。
- 屏幕证据：`docs/evidence/g0-home.png`、`docs/evidence/g0-heart-explorer.png`；交互录屏：`docs/evidence/g0-demo.webm`；指标与运行时间：`docs/evidence/g0-browser-results.json`。

## 范围和未完成审核

- 此模型为简化成人男性参考解剖，不是患者特定模型；缺少瓣膜、多个静脉和其他结构，冠脉分支不能逐支点选。
- 模型不含斑块或狭窄几何。狭窄只能在独立原理示意中表达，不可在参考模型上添加患者病灶。
- 没有取得临床解剖专家审核；映射保持 `draft`，不可用于临床解释或个人诊断。
- 软件渲染 FPS 只代表当前 Headless/SwiftShader 环境。NFR-02 的桌面 GPU ≥30 FPS 目标尚未验证；需在目标硬件上另测，不能由本结果推断。
