# 正式化变更 G0 浏览器记录 — 2026-12-03

## 运行结果

`g0-browser-smoke.mjs` 通过。验证覆盖首页旧课程横幅缺席、写实模型首屏载入、左右冠脉选择及对应正式实体映射、右冠脉 Canvas 拾取、内部瓣膜透视、十轮重复选择与重置、离开/返回探索页后的画布释放与恢复。浏览器错误与 HTTP 失败数为 0。

## 环境与结果

- 浏览器：Headless Chrome 158，SwiftShader（Vulkan）。
- 视口：1440 × 900。
- 首页模型载入：2346 ms；解剖模型总载入：4517 ms。
- 右冠脉 Canvas 拾取：通过；十轮选择/重置后的材质数稳定。
- 模型：6,917,536 bytes、51 个网格；录得 8 FPS。SwiftShader 帧率不代表目标 GPU 性能。
- 横幅检查：页面未出现“课程演示模式”文本。

## 复现

```bash
cd backend
LLM_ENABLED=false VECTOR_SEARCH_ENABLED=false CHAT_DATABASE_PATH=/tmp/cardioatlas-g0-chat.sqlite3 uv run --locked python -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```

```bash
cd frontend
CARDIOATLAS_API_PROXY_TARGET=http://127.0.0.1:8002 ./node_modules/.bin/vite --host 127.0.0.1 --port 5175 --strictPort
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_BASE_URL='http://127.0.0.1:5175' CARDIOATLAS_EVIDENCE_DIR='docs/evidence/formalization-2026-12-03/g0' node scripts/g0-browser-smoke.mjs
```

## 工件

- `test-results/g0-browser-results.json`：实际运行结果。
- `screenshots/`：首页、内部结构透视和探索页截图。
- `traces/g0-structure-picking.webm`：浏览器录屏。

本次没有运行全站图谱旅程；本机 Neo4j 端口未运行。该记录不代表 Safari、目标 GPU、用户研究或临床有效性验证。
