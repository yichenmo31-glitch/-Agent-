# 构建总结

## 范围

本轮从零实现「智能客服 Agent + 评估闭环」MVP 核心链路 M1-M7。真实外部依赖均通过适配器隔离，测试只使用 fake/mock，可在离线、无密钥环境下通过。

## 模块

- M1 数据接入：本地 markdown 文档读取、GitHub issues 清洗、章节标签抽取、本地 JSON 缓存。
- M2 知识库：markdown 标题分块、中文 2-gram tokenizer、小型 BM25、向量检索接口、融合排序。
- M3 意图路由：LLM JSON 分类解析、中文/英文意图映射、置信度阈值。
- M4 编排+Skill：Skill 注册表、search_docs、diagnose_error、lookup_issue、draft_ticket、按意图编排。
- M5 应答+转人工：答案合成、置信度/高风险/情绪/连续未解决/无证据转人工规则。
- M6 会话落库：SQLite 稳定 schema、完整 `ConversationRecord` JSON payload、条件查询。
- M7 评估引擎：评估集版本化、假管线/假 judge 指标计算、GSB、faithfulness、badcase 分布、报告对比。

## 质量结果

- 测试数：55 passed。
- `ruff check .`：通过。
- `ruff format --check .`：通过。
- `mypy src tests`：通过。
- `pytest`：通过。

## 关键决策

- `doc/PRD.md` 与 `doc/design.md` 初始不存在，按 `doc/prompt.md` backstop 契约实现。
- 工作区初始不是 git 仓库，已执行 `git init` 并按要求逐模块提交。
- 本机无 Python 3.11，使用 `uv python install 3.11` 并通过 `.python-version` 固定。
- M2 为保持 strict mypy 稳定，自实现 BM25 公式，保留 `rank-bm25` 依赖声明。
- `draft_ticket` 只返回 `TicketDraft`，没有真实提交路径。
- M7 的 `gt_doc` 缺失 case 不计入 recall/hit 分母，避免指标虚高。
