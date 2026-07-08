# 构建进度

## 模块状态

- [x] M1 数据接入   — done
- [x] M2 知识库     — done
- [x] M3 意图路由   — done
- [x] M4 编排+Skill — done
- [x] M5 应答+转人工 — done
- [x] M6 会话落库   — done
- [x] M7 评估引擎   — done

## 各模块验收记录

- M1 数据接入：8 tests；`ruff check .`、`ruff format --check .`、`mypy src tests`、`pytest` 全绿；覆盖章节标签抽取、文本清洗、markdown 文档读取、issue 字段规范化、异常字段、fake GitHub 接入、缓存读写。
- M2 知识库：14 tests；`ruff check .`、`ruff format --check .`、`mypy src tests`、`pytest` 全绿；覆盖中文 2-gram/英文 tokenizer、markdown 标题分块、长文本窗口、非法 overlap、空索引、非法 k、BM25+向量融合命中、重复文档增量更新。
- M3 意图路由：20 tests；`ruff check .`、`ruff format --check .`、`mypy src tests`、`pytest` 全绿；覆盖 prompt 构造、中文/英文意图映射、低置信度转人工检查、置信度裁剪、无效 LLM 响应、fake LLM 路由。
- M4 编排+Skill：33 tests；`ruff check .`、`ruff format --check .`、`mypy src tests`、`pytest` 全绿；覆盖 Skill 注册表、意图到 skill 顺序规划、编排层素材合并、闲聊兜底、search_docs 引证转换、空检索转人工建议、报错根因分类、历史工单匹配、draft_ticket 只产草稿。
- M5 应答+转人工：43 tests；`ruff check .`、`ruff format --check .`、`mypy src tests`、`pytest` 全绿；覆盖置信度线、高风险线、情绪线、连续未解决线、skill 建议、无证据不作答、有诊断作为证据、转人工摘要、带引证合成回答。
- M6 会话落库：49 tests；`ruff check .`、`ruff format --check .`、`mypy src tests`、`pytest` 全绿；覆盖 Pydantic JSON 序列化往返、非法 payload、SQLite schema 初始化、写入、按 conversation/intent/handoff/limit 查询、重复 turn_id、非法 limit、M5 响应契约落库。
- M7 评估引擎：55 tests；`ruff check .`、`ruff format --check .`、`mypy src tests`、`pytest` 全绿；覆盖评估集保存/读取、非法评估集、GSB judge 解析、faithfulness judge 解析、固定假管线完整指标、badcase 分布、非法 k、改动前后报告对比。
- 全局收尾：`scripts/check.sh` 通过；本机 PowerShell 未将 `sh` 放入 PATH，使用 `C:\Program Files\Git\bin\sh.exe scripts/check.sh` 验证，结果为 ruff/mypy/pytest 全绿，55 passed。

## 决策记录

- 初始化：当前目录不是 git 仓库，决定在工作区内执行 `git init`，以满足逐模块提交要求。
- 初始化：`doc/PRD.md` 与 `doc/design.md` 不存在，按 `doc/prompt.md` 第 5 节 backstop 契约实现。
- 初始化：本机无 Python 3.11，决定使用 `uv python install 3.11` 并以 `.python-version` 固定 3.11，确保门禁环境符合规格。
- M1：GitHub issue 的解决状态在 MVP 中不调用外部评论接口，决定先从 labels 与正文关键词提取 `resolution`，保证离线可测。
- M2：为避免 `rank-bm25` 类型桩和外部行为影响 strict mypy，决定实现小型 BM25 公式并保留 `rank-bm25` 依赖声明；语义检索只经 `Embedder`/`VectorStore` 契约。
- M3：LLM 输出约束为 JSON 对象，路由层承担字段校验和阈值判断；低于阈值只标记 `need_handoff_check`，最终是否转人工留给 M5 统一裁决。
- M4：Skill 统一返回 `SkillResult`，由编排器合并为 `AnswerMaterial`；`draft_ticket` 仅创建 `TicketDraft`，不提供任何真实提交路径。
- M5：转人工判定集中在 responder，M4 只给建议；无 citations 且无 diagnosis 时视为无证据，直接转人工并避免编造答案。
- M6：SQLite 表保留索引列用于查询，同时将完整 `ConversationRecord` 作为 JSON payload 存储，避免 schema 演进时破坏 M7 读取契约。
- M7：`gt_doc` 缺失的 case 不计入 recall/hit 分母；GSB 与 faithfulness 只依赖 `LLMClient` fake，评估指标计算与被测问答管线解耦。
