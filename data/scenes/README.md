# 原理示意场景

将经审核的场景 JSON 放在此目录。记录必须有 `sceneId`、`kind`、`revision`、`reviewStatus`、`disclaimer`、`sourceIds` 和 `steps`；每一步必须包含可执行的 `visualAction` 与审核来源。运行时仅发布 `approved` 内容，且动作目标、场景 ID 与参考模型网格映射必须已审核、可验证。

当前有 `coronary_stenosis.json` 一份待审候选。不得在参考心脏模型中添加患者病灶或将示意动画称为患者影像/定量模拟；此候选未通过人工审核前不会由公开 API 发布。
