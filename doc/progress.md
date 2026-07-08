# 构建进度

## 模块状态

- [x] M1 数据接入   — done
- [ ] M2 知识库     — todo
- [ ] M3 意图路由   — todo
- [ ] M4 编排+Skill — todo
- [ ] M5 应答+转人工 — todo
- [ ] M6 会话落库   — todo
- [ ] M7 评估引擎   — todo

## 各模块验收记录

- M1 数据接入：8 tests；`ruff check .`、`ruff format --check .`、`mypy src tests`、`pytest` 全绿；覆盖章节标签抽取、文本清洗、markdown 文档读取、issue 字段规范化、异常字段、fake GitHub 接入、缓存读写。

## 决策记录

- 初始化：当前目录不是 git 仓库，决定在工作区内执行 `git init`，以满足逐模块提交要求。
- 初始化：`doc/PRD.md` 与 `doc/design.md` 不存在，按 `doc/prompt.md` 第 5 节 backstop 契约实现。
- 初始化：本机无 Python 3.11，决定使用 `uv python install 3.11` 并以 `.python-version` 固定 3.11，确保门禁环境符合规格。
- M1：GitHub issue 的解决状态在 MVP 中不调用外部评论接口，决定先从 labels 与正文关键词提取 `resolution`，保证离线可测。
