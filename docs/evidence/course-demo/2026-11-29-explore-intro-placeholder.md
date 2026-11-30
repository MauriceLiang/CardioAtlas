# 心脏探索页介绍预留区调整

## 变更

“整体外观”模式下清空右侧详情区中的学习层级卡片、写实模型标题、网格统计和解剖定位跳转按钮，为后续心脏介绍留出空间。“细部定位”模式仍显示结构详情。写实模型的 Sketchfab 与 CC BY 4.0 署名保留在画布工具栏。

## 实际检查

| 命令 | 结果 |
|---|---|
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `npm run build`（`frontend/`） | **PASS**；类型检查与生产构建通过，仍有既存的 `HeartCanvas` 500 kB chunk 提示。 |
| `git diff --check` | **PASS**。 |
| `shasum -a 256 -c MANIFEST.sha256` | **PASS：230/230**（包含本记录文件）。 |

本轮未启动本机浏览器截取页面；已通过类型检查、生产构建和单测验证代码变更，实际布局仍需在运行中的页面目视复核。

## 2026-11-29 后续：补充心脏与冠心病介绍

按后续页面需求，保留右侧“学习层级”导航，并在其下新增心脏循环与冠心病一般机制两段说明及 NHLBI 来源链接；“细部定位”模式仍保留结构选择详情。冠心病说明仅介绍常见斑块机制及血管功能异常，不作个体诊断或狭窄程度判断。文案对照课程 manifest allowlist 中的 `source.nhlbi_heart_anatomy`、`source.nhlbi_heart_blood_flow`、`source.nhlbi_chd_causes` 与对应 statement；课程内容状态保持 `draft`，未修改 manifest allowlist。

| 命令 | 结果 |
|---|---|
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `npm run build`（`frontend/`） | **PASS**；Vue 类型检查与 Vite 生产构建通过；已有 `HeartCanvas` chunk 超过 500 kB 的提示。 |
| `UV_CACHE_DIR=/tmp/uv-cache-cardioatlas uv run --locked python -m scripts.validate_course_content`（`backend/`） | **PASS**；7 个来源、23 条 statement、20 条 relation、23 条来源支持关系、3 个 topic；100 条候选状态仍为 `draft`。 |
| `git diff --check` | **PASS**。 |

本次尝试另起 Vite 本地预览时，环境拒绝监听 `127.0.0.1:5174`（`listen EPERM`）；随后检查了 Safari 中已经运行的项目页面。浏览器截图与无障碍树确认：学习层级及两段介绍在“整体外观”和“细部定位”两种模式都显示，“细部定位”的结构详情仍位于介绍之后。截图在当前会话中目视核验，但未归档为 `docs/evidence/` 图片文件；此项不是课程 C1–C6 交付截图。

## 2026-11-29 后续：精简探索页工具栏

按页面反馈，从心脏探索工具栏移除 Sketchfab / CC BY 4.0 链接、前向/后向/左侧预设视角和“进入血流演示”跨页按钮。“重置视角”（整体外观）与“心脏聚焦”（细部定位）保留用于恢复默认构图；细部定位的“心内透视”保留。血流演示独立页面与其控件未改。第三方资产署名和许可记录仍保存在 `data/assets/ATTRIBUTION.md`、`docs/data/26_数据来源与素材授权.md` 及课程来源归属文档中。

| 命令/检查 | 结果 |
|---|---|
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `npm run build`（`frontend/`） | **PASS**；Vite 生产构建通过，保留已有 `HeartCanvas` chunk 超过 500 kB 的提示。 |
| `git diff --check` | **PASS**。 |
| Safari 实际页面（`/explore`，整体外观模式） | **已目视核验**：署名、三个预设视角和血流跳转控件不再显示；“重置视角”和学习内容正常显示。截图在会话内查看，未另存为证据文件。 |

## 2026-11-29 后续：按模式拆分侧栏并压缩工具栏

将“重置视角”移到模型模式选择器同一行，压缩工具栏高度，并把操作提示缩短为“拖动旋转 · 滚轮缩放”。“整体外观”右侧保留学习层级导航，增加心脏腔室、瓣膜、肺循环/体循环及冠脉供血介绍，并补充冠心病斑块、血栓和冠脉功能异常的一般机制说明。“细部定位”右侧只显示当前选中结构的详情（HRA 源名称、概念编号及可用的已审知识关联）；未选择时显示简短提示，不再显示心脏/冠心病介绍或学习层级卡片。

医学文案依据课程 allowlist 中的 NHLBI 心脏结构、血液流动及冠心病成因来源整理。介绍注明为一般知识，不将模型用于个人诊断或狭窄判断；课程候选数据仍保持 `draft`，manifest allowlist 未扩大。

| 检查 | 结果 |
|---|---|
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `npm run build`（`frontend/`） | **PASS**；生产构建通过，仍有既存 `HeartCanvas` chunk 超过 500 kB 的提示。 |
| `UV_CACHE_DIR=/tmp/uv-cache-cardioatlas uv run --locked python -m scripts.validate_course_content`（`backend/`） | **PASS**；7 个 allowlist 来源、23 条 statement、20 条 relation、100 条候选内容；候选状态仍为 `draft`。 |
| `git diff --check` | **PASS**。 |
| Safari 页面检查 | **已目视核验**整体外观下工具栏同一行布局及新增介绍；无障碍树确认细部定位侧栏仅含选中结构详情/未选择提示。截图只在会话中查看，未另存为证据文件。 |

来源： [NHLBI 心脏结构](https://www.nhlbi.nih.gov/health/heart/anatomy)、[NHLBI 血液流动](https://www.nhlbi.nih.gov/health/heart/blood-flow?c=METABOLISM)、[NHLBI 冠心病成因](https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes)。

## 2026-11-29 后续：医学百科顶部与筛选控件优化

依据用户给出的医学百科截图，收紧页面顶部与目录标题间距，并缩小子导航及内容区的纵向占用。将内容类型原生下拉替换为有明确可访问名称的暗色主题选择器；桌面搜索框/选择器统一为 40px 高，窄屏统一为 36px 高，查询按钮缩至 60×40px / 56×36px。保持查询参数、数据与详情逻辑不变。

| 检查 | 结果 |
|---|---|
| Chromium，1440×900 / 390×844 | **PASS**：顶部头部分别为 105px / 94px；控件尺寸一致；窄屏无页面横向溢出。 |
| Safari 当前项目页 | **目视 PASS**：筛选尺寸与页面布局正常。 |
| 筛选交互 | **PASS**：键盘筛选“解剖结构”显示 15 条；搜索“冠状动脉”显示 3 条；清除后回到 23 条。 |
| 页面错误 | **PASS**：Playwright 页面错误为 0。 |
| MauForma 扫描 | 整页仍为 `REVIEW_REQUIRED / NOT_VERIFIED`；滚动行/分页候选经截图人工复核未发现绘制遮挡，但工具告警保留。详见筛选界面验收记录。 |
| 构建、单元测试、`git diff --check` | 最终结果记录于[筛选界面验收](./2026-11-29-encyclopedia-filter-layout/verification.md)。 |

修改前后截图、视口尺寸、交互 URL 和结果数见[归档目录](./2026-11-29-encyclopedia-filter-layout/)。该记录不代表 C1–C6 或整站 E2E 验收。

## 2026-11-29 后续：移除医学百科重复标题区

按用户截图删除医学百科共享工作区中的重复大标题与说明文字，保留子导航及具体子页面标题。移除标题后取消子导航顶部额外间距；`atlas-workspace` 继续有“医学百科”可访问名称。

| 检查 | 结果 |
|---|---|
| Chromium，1440×900 / 390×844 | **PASS**：标题区由 105px / 94px 收至 37px；具体页标题分别上移 68px / 57px；窄屏无横向溢出。 |
| 内容与无障碍 | **PASS**：共享重复标题和介绍节点不存在，子页标题仍保留，工作区名称仍可访问。 |
| 浏览器页面错误 | **PASS：0**。 |
| `npm run build`（`frontend/`） | **PASS**：类型检查与生产构建通过；保留既存 `HeartCanvas` chunk 大于 500 kB 的提示。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `git diff --check` | **PASS**。 |

桌面和窄屏实际截图、布局测量及完整记录见[医学百科标题区精简证据](./2026-11-29-encyclopedia-header-cleanup/verification.md)。本轮未执行整站 E2E 或课程 C1–C6 验收。

## 2026-11-29 后续：为每个解剖网格补充医学知识

在“细部定位”选择任意网格时，侧栏现按 HRA `sourceConceptId` 加载结构介绍，并展示匹配来源链接和一般解剖知识说明。介绍记录覆盖模型清单中的 45 个唯一概念编号、共 51 个网格；例如瓣膜、腔室、乳头肌、冠脉分支、肺血管、冠状静脉和腔静脉都有对应文案。内容放在 `data/demo/heart_mesh_education.jsonl`，其概念编号由课程 manifest 精确 allowlist；9 个新增 NCBI Bookshelf 来源、所有来源和介绍记录均保留 `draft` 状态。正式模式仍不会发布草稿。介绍为项目原创短摘要，不复制来源原文。

模型元数据中的 `FMA:8636` 同时出现中文“左前降支”与英文“Anterior descending branch of left pulmonary artery”。对应文案说明该名称冲突，只给出有来源支持的候选解读和肺循环背景，不把网格身份说成已经校准。

| 命令/检查 | 结果 |
|---|---|
| `UV_CACHE_DIR=/tmp/uv-cache-cardioatlas uv run --locked python -m unittest discover -s tests -p 'test_mesh_education.py'`（`backend/`） | **PASS：3/3**；逐一请求全部 51 个真实模型网格概念（45 个唯一概念），并验证正式模式不会返回草稿和无效概念编号会被拒绝。 |
| `UV_CACHE_DIR=/tmp/uv-cache-cardioatlas uv run --locked python -m scripts.validate_course_content`（`backend/`） | **PASS**；课程 allowlist、45 个概念介绍、51 个网格覆盖、来源域名与来源链全部通过；审核状态未改变。 |
| `UV_CACHE_DIR=/tmp/uv-cache-cardioatlas uv run --locked python -m scripts.verify_openapi_contract`（`backend/`） | **PASS：20 条 API 操作**；新结构介绍路由与 `/api/v1` 机器契约一致。 |
| `npm run build`（`frontend/`） | **PASS**；Vue 类型检查及 Vite 生产构建通过；保留既存 HeartCanvas chunk 超过 500 kB 的提示。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `git diff --check` | **PASS**。 |

**初次检查时的中间状态：接口尚未重新载入**。Safari 当时仍连着旧 API，查询新路由返回 `NOT_FOUND`；后续已重新启动课程版服务并完成浏览器验证，最终状态见本记录末尾。

医学事实按 [NHLBI 心脏结构](https://www.nhlbi.nih.gov/health/heart/anatomy)、[NHLBI 血液流动](https://www.nhlbi.nih.gov/health/heart/blood-flow)、[NCBI Bookshelf 心脏解剖](https://www.ncbi.nlm.nih.gov/books/NBK538140/)、[NCBI Bookshelf 乳头肌](https://www.ncbi.nlm.nih.gov/books/NBK557802/)、[NCBI Bookshelf 心脏静脉](https://www.ncbi.nlm.nih.gov/books/NBK549786/)、[NCBI Bookshelf 肺静脉](https://www.ncbi.nlm.nih.gov/books/NBK545205/)等公开资料核对；项目内部未声称临床审核。

## 2026-11-29 后续：移除全局底栏并限制页面滚动

移除应用全局底部免责声明/版本栏，并一并去掉只为该栏请求健康状态的代码。应用框架和各页面现在占用浏览器可视高度，文档本身不做上下滚动；结构目录、详情介绍、百科内容、问答/图谱侧栏等长内容在各自面板中滚动。较窄视口下仍将区域约束在页面内并按纵向空间分配。

| 检查 | 结果 |
|---|---|
| Safari 页面（`http://127.0.0.1:5174/explore`） | **已目视核验**：全局底栏不再显示。对右侧介绍区域滚动后，仅该栏内容位置改变，模型画布与页面框架保持不动。截图在当前会话中查看，未归档为图片。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `npm run build`（`frontend/`） | **PASS**；Vue 类型检查与 Vite 生产构建通过，保留既存 `HeartCanvas` chunk 超过 500 kB 的提示。 |
| `git diff --check` | **PASS**。 |
| `shasum -a 256 -c MANIFEST.sha256` | **PASS：230/230**；本次更新后的文件哈希纳入清单。 |

本轮只在 Safari 中目视复核 `/explore` 的页面框架和右侧内部滚动；其余路由及窄屏设备未逐页实机检查，不据此声称完成全站端到端验收。

## 2026-11-29 后续：将重置视角改为刷新图标

探索页工具栏的视角重置按钮改为圆形刷新图标，继续调用原有的重置视角/心脏聚焦行为；按钮保留动态 `aria-label` 与悬停提示，在整体外观模式下标为“重置视角”，细部定位模式下标为“心脏聚焦”。

| 检查 | 结果 |
|---|---|
| Safari 页面（`/explore`） | **已目视核验**刷新图标替代可见文字；无障碍树仍显示按钮名称“重置视角”。截图在会话中查看，未另存为证据文件。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `npm run build`（`frontend/`） | **PASS**；类型检查与 Vite 生产构建通过，保留既存 `HeartCanvas` chunk 超过 500 kB 的提示。 |
| `git diff --check` | **PASS**。 |

## 2026-11-29 后续：实机核对每个网格的医学介绍

课程演示服务已通过一键 Python 启动器重新启动（`scripts/start-course-demo.py --no-browser`）。健康检查确认前端 `5174`、API `8001` 可用，Neo4j 保持运行。启动时发现 `uv run --locked uvicorn` 在当前环境无法找到 `uvicorn` 可执行文件，因此启动器改用 `uv run --locked python -m uvicorn`；之后启动流程成功。

Safari 实际打开 `/explore?mode=reference` 并选择结构列表中的三尖瓣和左心室前乳头肌，均出现对应结构标题、原创解剖介绍、一般知识/非诊断提示及来源链接（前者链接 NHLBI 血液流动，后者链接 NCBI Bookshelf 乳头肌解剖）。这验证了两类概念通过同一侧栏呈现不同的匹配内容。完整 51 个网格的逐项 API 覆盖由后端测试验证；Safari 截图在当前会话中查看，未另存为仓库图片。

| 命令/检查 | 结果 |
|---|---|
| `UV_CACHE_DIR=/tmp/uv-cache-cardioatlas uv run --locked python -m unittest discover -s tests -p 'test_mesh_education.py'`（`backend/`） | **PASS：3/3**；逐一核对全部 51 个模型网格（45 个唯一概念），并检查正式模式不会发布草稿。 |
| `UV_CACHE_DIR=/tmp/uv-cache-cardioatlas uv run --locked python -m scripts.validate_course_content`（`backend/`） | **PASS**；45 个概念、51 个网格，allowlist 和来源链匹配，课程候选状态仍为 `draft`。 |
| `UV_CACHE_DIR=/tmp/uv-cache-cardioatlas uv run --locked python -m scripts.verify_openapi_contract`（`backend/`） | **PASS：20 条 API 操作**。 |
| `npm run build`、`npm run test:unit`（`frontend/`） | **PASS**；类型检查和生产构建通过，单元测试 6/6；构建仍报告既存 `HeartCanvas` chunk 大于 500 kB。 |
| 一键启动 `UV_CACHE_DIR=/tmp/uv-cache-cardioatlas /Users/maurice/.local/share/uv/python/cpython-3.11.16-macos-aarch64-none/bin/python3.11 scripts/start-course-demo.py --no-browser` | **PASS**；前端和 API 健康检查通过，Neo4j 保持运行。 |
| `git diff --check` | **PASS**。 |
| `shasum -a 256 -c MANIFEST.sha256` | **PASS：235/235**。 |

## 2026-11-29 后续：统一血流演示与心脏探索页面布局

血流演示现在与心脏探索共用桌面三栏宽度、无间距分栏、满高工作区和窄屏断点。两页侧栏改为贴合分栏边界的面板；模型工具栏收为单行，并以刷新图标重置视角；画布底部重复署名条及模型角标移除，来源和许可仍保留在右侧说明区。血流阶段选择、路线说明和播放控制仍在原处。血流页使用带路线覆盖的 HRA 参考模型，探索页截图展示写实外观模型，因此模型外观与各自相机配置保持页面用途所需的差异。

| 命令/检查 | 结果 |
|---|---|
| Safari `/explore` 与 `/flow?mode=whole&phase=systemic-venous-return` 桌面页面并行目视核验（截图显示设备屏幕 3440×1946） | **PASS**：三栏边界和侧栏宽度基本一致；血流工具栏单行展示且含刷新按钮；无画布角标及底部重复署名条。截图只在当前会话中查看，未归档为图片。 |
| `npm run build`（`frontend/`） | **PASS**：Vue 类型检查及 Vite 生产构建通过；仍有既存 `HeartCanvas` chunk 超过 500 kB 的提示。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `git diff --check` | **PASS**。 |

本轮未在窄屏设备或其他浏览器逐一实机检查；未据此声称完成全设备端到端验收。

## 2026-11-29 后续：统一血流阶段选择卡片

左侧阶段选项改为填满列表可用宽度，统一卡片高度、编号栏、左右留白和卡片间距。标题最长显示两行，避免长短标题把按钮撑成不同宽度；当前阶段以蓝色编号块和左侧强调线标识，其他阶段在悬停时提供轻微反馈。阶段列表仍在左侧栏内部滚动，窄屏横向阶段列表保留。

| 命令/检查 | 结果 |
|---|---|
| 本地浏览器 `/flow?mode=whole&phase=systemic-venous-return`（视口 896×852） | **PASS**：读取全部 7 张阶段卡片 DOM 尺寸，均为 **190×64 px**；截图目视确认编号和标题对齐、选中态清晰。截图仅在本会话查看，未归档为图片。 |
| `npm run build`（`frontend/`） | **PASS**：Vue 类型检查与 Vite 构建通过；保留既存 `HeartCanvas` chunk 大于 500 kB 的提示。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `git diff --check` | **PASS**。 |

窄屏横向卡片只按现有 CSS 断点保留，本轮未在窄屏设备实机核对。

## 2026-11-29 后续：医学百科窄屏目录与三视图复核

继续优化知识目录、症状学习与专题讲解三种医学百科视图。浏览器复核发现窄屏目录搜索框、筛选、结果、长列表和分页都在同一个滚动区中；滚动到条目时筛选区会离开视野。将目录卡片调整为固定筛选与结果摘要、独立滚动条目列表、固定分页，并压缩窄屏控件高度、优先给目录分配可用空间。保持详情面板、技术编号按需展开以及现有来源和知识关系数据不变。

页面修整还保留专题双栏主从关系、空状态引导、通用/专业讲解切换和症状条目关系；机器编号默认收起，症状关系显示中文标签“可能伴随”。

| 实际检查 | 结果 |
|---|---|
| Chrome 实际页面，桌面 `1440×900` | **PASS**：目录、症状和专题页的文档宽高均与视口一致；专题列表/详情为 `480×541`、`855×541px`，症状列表/详情为 `480×541`、`854×541px`。长专题内容在详情卡片内滚动。 |
| Chrome 实际页面，窄屏 `390×844` | **PASS**：三页文档尺寸均为 `390×844`，无页面级横向或纵向溢出。目录卡片为 `364×268px`，筛选与结果摘要保持可见，条目列表自身滚动（`70px` 可视区、`1059px` 内容）；列表滚动时卡片及筛选区不移动。 |
| 窄屏专题 / 症状面板 | **PASS**：专题列表和详情卡片分别为 `364×156`、`364×172px`，较长内容在详情面板内滚动；症状列表和关联分别为 `364×144`、`364×176px`，关联内容在面板内滚动。 |
| 交互 | **PASS**：选择“主动脉”显示详情，条目编号可按需展开；专题可选中、切换专业版并前后翻步，引用来源返回 2 条资料；症状关系显示“可能伴随”，关系编号默认隐藏、可展开查看。 |
| 页面错误 | **PASS**：无浏览器控制台错误或页面异常。 |
| `npm run build`（`frontend/`） | **PASS**：Vue 类型检查和生产构建通过；保留既有 `HeartCanvas` chunk 超过 500 kB 的提示。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `git diff --check` | **PASS**。 |

最终真实页面截图：

- 目录：[桌面](2026-11-29-encyclopedia-polish/catalog-desktop.png) · [窄屏](2026-11-29-encyclopedia-polish/catalog-mobile.png)
- 专题：[桌面](2026-11-29-encyclopedia-polish/topics-desktop.png) · [窄屏](2026-11-29-encyclopedia-polish/topics-mobile.png)
- 症状：[桌面](2026-11-29-encyclopedia-polish/symptoms-desktop.png) · [窄屏](2026-11-29-encyclopedia-polish/symptoms-mobile.png)

MauForma 的标题前缀扫描没有发现候选，表面边缘扫描未发现问题；整页组合审查状态仍为 `REVIEW_REQUIRED / NOT_VERIFIED`，候选包括导航与内容区域宽度差异、主从卡片等高、页面标题与激活导航标签重复，以及短操作按钮的比例。标签几何扫描仍对滚动列表行和收起详情中的文本给出候选；已人工查看默认可见的桌面与窄屏截图，未发现文字遮挡。该扫描不能替代完整视觉核验，故未将其标记为通过。页面仍使用原生内容类型下拉框，筛选行为已在浏览器中操作；操作系统弹出菜单的真实外观、200% 字体缩放和其他浏览器尚未核验。因本轮没有匹配的修改前浏览器审查报告，未运行 MauForma 修改前后设计审查校验器；不声明整页设计门槛已完成。

## 2026-11-29 后续：MauForma 血流演示界面优化

本页主要任务是让学习者选择循环阶段、查看 HRA 路线并阅读对应解释；保留既有三栏桌面工作区、深色配色、3D 模型、血流模式和医学资料。真实页面检查发现两项需要修复的问题：右侧说明正文字号为 11px，阅读层级偏弱；760px 断点下三栏规则仍覆盖堆叠布局，左栏被压到约 24px 宽，页面下方出现大片无内容区域。

本轮提高右侧标题、正文和来源链接的层级与行距，并把播放区与阶段说明区分开；阶段选中态保留背景、完整边框和编号块，移除贴在卡片边缘的内阴影色条；模型外阶段提示改为普通说明文字。将血流演示的窄屏规则移到独立的顶层断点，避免嵌套媒体查询覆盖堆叠布局；窄屏中阶段列表横向滚动、右侧长说明在自身面板内滚动。动画、阶段切换、速度控制、来源链接和模型边界说明均保留。

| 检查 | 结果 |
|---|---|
| 本地浏览器全心循环页面，`1280×720` | **PASS**：三栏宽度为 `296/604/380px`；右侧正文为 13px、来源为 12px；HRA 模型与课程信息仍可见。 |
| 本地浏览器全心循环及冠脉循环页面，`760×860` | **PASS**：工作区单列堆叠，三块高度约 `214/269/264px`；七张阶段卡保持等宽等高；文档尺寸等于视口，无页面级横向或纵向溢出。 |
| 右侧面板滚动到底 | **PASS**：资料来源和许可可到达，页面框架及其他列不随之滚动。 |
| 键盘焦点与选中态 | **PASS**：Tab 可移动到阶段按钮并显示 2px 焦点框；选中阶段为完整边框、无内阴影色条。实际 DOM 检查的非均匀侧边框/内阴影候选为 0。 |
| `npm run build`（`frontend/`） | **PASS**：类型检查及 Vite 生产构建通过；仍有既存 `HeartCanvas` chunk 大于 500 kB 的提示。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `git diff --check` | **PASS**。 |
| 自动化 Playwright 表面/文字扫描 | **未运行**：本机缺少 Playwright Chromium 可执行文件；未为此次优化下载浏览器。改用本地实际页面截图、DOM 尺寸和焦点状态核对。 |

浏览器实机截图仅在本会话查看，未保存到仓库。200% 文字缩放及其他浏览器未实测。

## 2026-11-29 后续：血流演示资料来源提示

将右侧长资料来源列表收起为带 `aria-label` 的信息图标按钮；点击后在图标旁弹出来源卡片，列出原医学参考链接、HRA 模型来源及 CC BY 4.0 许可。弹层采用当前深色主题，按钮有键盘焦点样式；点击按钮可关闭，支持滚动查看。

| 检查 | 结果 |
|---|---|
| 本地浏览器交互 | **PASS**：点击“查看资料来源”后弹层出现在图标附近，医学来源和模型许可可见；再次点击按钮关闭弹层。 |
| `npm run build`（`frontend/`） | **PASS**：类型检查与生产构建通过；仍有既存 `HeartCanvas` chunk 大于 500 kB 的提示。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `git diff --check` | **PASS**。 |

浏览器截图仅在本会话查看，未保存到仓库。

## 2026-11-29 后续：医学百科知识目录界面优化

依据用户提供的医学百科页面截图检查初始知识目录状态。主要问题是右侧详情面板初始只有两行居中提示，宽大的空区域没有说明选择条目后能看到什么；“知识目录”同时出现在当前标签和内容标题中；搜索控件、目录行与详情空状态的层级较弱。保留深色主题、医学百科三项导航、知识条目数据、来源、筛选行为及症状自测边界说明。

将内容标题调整为“浏览知识条目”；细化搜索控件、结果行、分类标签、选中态及分页控件的间距与状态；把详情初始状态改为可说明其用途的引导区，展示条目说明、知识关联和来源资料三项内容提示。选中条目后的详情结构与导航行为保持原样。

| 检查 | 结果 |
|---|---|
| 用户提供的医学百科截图 | **已检查**：确认空详情区视觉信息不足，标题与导航标签重复。该截图作为修改前证据；未保存截图副本。 |
| 浏览器修改后复核 | **未测试**：本轮 CUA 浏览器状态连续超时，无法获取修改后的页面截图；未将静态检查冒充浏览器验收。 |
| `npm run build`（`frontend/`） | **PASS**：类型检查与 Vite 生产构建通过；仍有既存 `HeartCanvas` chunk 大于 500 kB 的提示。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `git diff --check` | **PASS**。 |

窄屏、选中详情状态、200% 文字缩放及最终截图均待浏览器恢复后复核。

## 2026-11-29 后续：医学百科目录行层级

继续依据用户截图检查目录列表。列表每个可点击条目都带完整边框，并嵌套在目录面板内；重复边界削弱了名称、类型和 ID 的扫描节奏。将目录项改为由分隔线组织的轻量列表行，以整行背景显示悬停/选中状态，不使用贴边色条；提高名称权重，并突出结果数量。保留技术 ID、类型和路由选择行为。

| 检查 | 结果 |
|---|---|
| 用户提供的医学百科截图 | **已检查**：确认目录项重复描边、面板内卡片层级较多。 |
| 浏览器修改后复核 | **未测试**：浏览器状态接口再次超时，无法采集修改后的真实截图或检查窄屏。 |
| `npm run build`（`frontend/`） | **PASS**：类型检查与生产构建通过；仍有既存 `HeartCanvas` chunk 大于 500 kB 的提示。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `git diff --check` | **PASS**。 |
