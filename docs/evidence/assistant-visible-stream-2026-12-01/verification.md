# 问答可见流式效果验证

日期：2026-12-01

- 使用当前 `127.0.0.1:5174` 页面及其 8001 后端，在 Chrome 中发送“心脏有哪四个腔？”。浏览器监测到回答正文 13 次不同的可见更新，随后显示完整回答、引用和图谱入口。
- `CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_EVIDENCE_DIR=docs/evidence/assistant-visible-stream-2026-12-01 npm run test:assistant-chat`：通过；详细断言与截图见 [assistant-chat-smoke.json](assistant-chat-smoke.json)。首次未指定 Chrome 路径时因缺少 Playwright 自带浏览器未运行，指定本机 Chrome 后通过。
- `npm run build` 与 `npm run test:unit` 通过（12 项）。
- 8001 当前进程启动于本次后端流式实现之前。本次浏览器实测验证了页面展示效果；新的模型上游流式实现此前在独立 8002 服务与真实模型上验证，相关记录见 [实时流式验收](../assistant-live-stream-2026-12-01/verification.md)。重启后端可加载新实现。
