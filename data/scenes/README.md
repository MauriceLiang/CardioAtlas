# 原理示意场景

场景 JSON 需包含 `sceneId`、`kind`、`revision`、`reviewStatus`、`disclaimer`、`sourceIds` 和 `steps`；每一步必须包含可执行的 `visualAction` 与来源。正式模式仅发布 `approved` 内容；课程演示模式仅展示 manifest 中列出的来源链完整场景，底层审核状态保持不变。网格动作必须对应当前 GLB 实际存在的网格。

当前有 `coronary_stenosis.json` 一份课程原理示意。不得在参考心脏模型中添加患者病灶或将示意动画称为患者影像/定量模拟。课程演示仅用于一般知识学习，不表示临床审核通过。
