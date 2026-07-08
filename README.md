# Support Copilot Agent

智能客服 Agent + 评估闭环 MVP。项目围绕课程/文档问答场景，实现从数据接入、知识库检索、意图路由、Agent Skill 编排、应答与转人工、会话落库，到评估报告生成的核心链路。

当前版本是 Python 库/API 形态，不包含 Web UI 或命令行产品入口。所有外部依赖都通过适配器隔离，单元测试使用 fake/mock，可在离线、无 API key 环境下通过。

## 功能如何使用

### 1. 安装依赖

项目使用 Python 3.11 和 `uv`。

```bash
uv sync --dev
```

如果本机没有 Python 3.11，可用：

```bash
uv python install 3.11
```

### 2. 运行质量检查

macOS/Linux/Git Bash：

```bash
scripts/check.sh
```

Windows PowerShell 可使用 Git 自带 `sh.exe`：

```powershell
& 'C:\Program Files\Git\bin\sh.exe' scripts/check.sh
```

也可以逐条运行：

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv run pytest
```

预期结果：

```text
ruff check passed
ruff format --check passed
mypy passed
pytest 55 passed
```

### 3. 代码中组合一次问答

下面示例使用 fake/内存实现，不需要网络或真实 key。

```python
from support_copilot.adapters.embedding import FakeEmbedder
from support_copilot.adapters.llm import FakeLLMClient
from support_copilot.adapters.vectorstore import InMemoryVectorStore
from support_copilot.knowledge import HybridKnowledgeBase
from support_copilot.models import ConfidenceBundle, Document, ResponseInput
from support_copilot.orchestrator import AgentOrchestrator, SkillRegistry
from support_copilot.orchestrator.skills import (
    DiagnoseErrorSkill,
    DraftTicketSkill,
    LookupIssueSkill,
    SearchDocsSkill,
)
from support_copilot.responder import synthesize_response
from support_copilot.router import route_query

documents = [
    Document(
        doc_id="install",
        chapter_path="docs/install.md",
        text="# 章节 1\n安装依赖前请先激活虚拟环境。",
    )
]

kb = HybridKnowledgeBase(FakeEmbedder(), InMemoryVectorStore())
kb.add_documents(documents)

llm = FakeLLMClient(
    responses={
        "安装": '{"intent":"环境配置排障","chapter":"章节1","confidence":0.9}'
    }
)
query = "安装依赖失败怎么办？"
route = route_query(query, llm)

registry = SkillRegistry()
registry.register(SearchDocsSkill(kb))
registry.register(DiagnoseErrorSkill())
registry.register(LookupIssueSkill([]))
registry.register(DraftTicketSkill())

material = AgentOrchestrator(registry).run(query, route)
response = synthesize_response(
    ResponseInput(
        answer_points=material.answer_points,
        citations=material.citations,
        diagnosis=material.diagnosis,
        suggest_handoff=material.suggest_handoff,
        confidences=ConfidenceBundle(
            route_confidence=route.confidence,
            retrieval_confidence=0.8,
            generation_confidence=0.8,
        ),
        intent=route.intent,
    )
)

print(response.final_answer)
```

### 4. 真实联调

真实 DeepSeek、GitHub、embedding 模型联调不进入自动测试。详见：

- `doc/manual_smoke_test.md`

该文档包含 GitHub token、DeepSeek key、`datawhalechina/hello-agents` 数据源、M1-M7 手动 smoke test 的组合方式。

## 使用流程

典型使用链路如下：

1. 数据接入：读取课程仓库 markdown 文档，拉取 GitHub issues，并落本地缓存。
2. 知识库构建：将文档按标题/窗口分块，建立 BM25 + 向量索引。
3. 用户提问：输入 query。
4. 意图路由：LLM 分类为课程答疑、环境排障、代码报错诊断、内容纠错或闲聊兜底。
5. Agent 编排：根据意图选择并执行 Skill。
6. 应答生成：合成答案、附引用来源，并按规则判断是否转人工。
7. 会话落库：将完整会话记录写入 SQLite。
8. 评估闭环：用固定评估集和 judge 计算指标与 badcase 分布。

```mermaid
flowchart LR
    A["Docs + GitHub Issues"] --> B["M1 Ingestion"]
    B --> C["M2 Knowledge Base"]
    U["User Query"] --> D["M3 Intent Router"]
    D --> E["M4 Agent Orchestrator + Skills"]
    C --> E
    B --> E
    E --> F["M5 Responder + Handoff"]
    F --> G["M6 SQLite Store"]
    G --> H["M7 Evaluation"]
    C --> H
```

## 技术架构

### 基础技术

- Python 3.11
- `uv` 包管理
- `pydantic` 数据模型
- SQLite 会话持久化
- `requests` 真实 HTTP 适配器
- `chromadb`、`sentence-transformers` 作为真实向量库/embedding 扩展依赖
- `pytest`、`mypy --strict`、`ruff` 质量门禁

### 分层设计

```text
src/support_copilot/
├── adapters/        # 外部依赖适配器：LLM / Embedding / VectorStore / GitHub
├── ingestion/       # M1 数据接入
├── knowledge/       # M2 知识库检索
├── router/          # M3 意图路由
├── orchestrator/    # M4 Agent 编排
│   └── skills/      # search_docs / diagnose_error / lookup_issue / draft_ticket
├── responder/       # M5 应答与转人工
├── store/           # M6 SQLite 会话落库
├── evaluation/      # M7 评估引擎
├── models.py        # 跨模块契约模型
└── config.py        # 配置与阈值
```

### 适配器原则

外部系统不直接写入业务模块，而是通过协议/接口访问：

- `GitHubClient`：读取 GitHub issues。
- `Embedder`：文本向量化。
- `VectorStore`：向量写入与查询。
- `LLMClient`：LLM 生成与 judge。

测试默认使用：

- `FakeGitHubClient`
- `FakeEmbedder`
- `InMemoryVectorStore`
- `FakeLLMClient`

因此自动测试不依赖网络、不依赖真实 API key。

## 分模块设计

### M1 数据接入与预处理

职责：

- 读取本地 markdown 文档。
- 拉取 GitHub issues。
- 清洗空白字符与核心字段。
- 用正则抽取 `章节X.X` / `Chapter X.X` 标签。
- 将 `Document`、`Issue` 写入本地 JSON 缓存。

核心文件：

- `src/support_copilot/ingestion/pipeline.py`

主要契约：

- 输入：本地 repo path、GitHub repo id、`GitHubClient`。
- 输出：`IngestionResult(documents, issues)`。

### M2 知识库引擎

职责：

- 按 markdown 标题切分文档。
- 对长文本做窗口分块。
- 用中文 2-gram + 英文 token 做 BM25 检索。
- 通过 `Embedder` + `VectorStore` 做语义检索。
- 融合 BM25 与向量分数，返回带来源 top-k。

核心文件：

- `src/support_copilot/knowledge/engine.py`

主要契约：

- 输入：`list[Document]`、query、k。
- 输出：`list[SearchResult]`。

### M3 意图识别与路由

职责：

- 构造少样本分类 prompt。
- 解析 LLM JSON 输出。
- 将中文/英文意图映射为稳定枚举。
- 根据置信度阈值标记是否需要转人工检查。

意图集合：

- `course_qa`
- `env_troubleshooting`
- `code_error_diagnosis`
- `content_correction`
- `chitchat_fallback`

核心文件：

- `src/support_copilot/router/intent.py`

主要契约：

- 输入：query、可选上下文、`LLMClient`。
- 输出：`RouteDecision`。

### M4 Agent 编排 + Skill 层

职责：

- 根据 M3 路由结果规划 Skill 调用顺序。
- 执行 Skill 并合并为 `AnswerMaterial`。
- 保证写类 Skill 只生成草稿，不执行外部提交。

Skill：

- `search_docs`：调用 M2 检索文档。
- `diagnose_error`：基于 traceback/报错文本做根因分类。
- `lookup_issue`：匹配历史 issue。
- `draft_ticket`：生成 `TicketDraft`，不真实提交。

核心文件：

- `src/support_copilot/orchestrator/agent.py`
- `src/support_copilot/orchestrator/registry.py`
- `src/support_copilot/orchestrator/skills/`

主要契约：

- 输入：query、`RouteDecision`。
- 输出：`AnswerMaterial`。

### M5 应答与转人工

职责：

- 将 M4 素材合成为最终回答。
- 保留 citations。
- 判断是否转人工。
- 无证据时不编造答案。

转人工规则：

- 置信度低。
- 高风险意图。
- 负向情绪。
- 连续多轮未解决。
- Skill 建议转人工。
- 无 citations 且无 diagnosis。

核心文件：

- `src/support_copilot/responder/response.py`

主要契约：

- 输入：`ResponseInput`。
- 输出：`FinalResponse`。

### M6 会话落库

职责：

- 用 SQLite 持久化完整会话。
- 保留稳定索引列用于查询。
- 将完整 `ConversationRecord` 作为 JSON payload 存储。

核心文件：

- `src/support_copilot/store/sqlite_store.py`

主要契约：

- 写入：`ConversationRecord`。
- 查询：按 conversation id、intent、handoff、limit 返回 `list[ConversationRecord]`。

### M7 评估引擎

职责：

- 保存/读取版本化评估集。
- 调用统一 QA pipeline。
- 用 judge `LLMClient` 计算 GSB 与 faithfulness。
- 输出完整评估报告。
- 支持改动前后报告对比。

指标：

- `intent_acc`
- `recall@k`
- `hit_rate`
- `gsb`
- `faithfulness`
- `badcase_dist`

核心文件：

- `src/support_copilot/evaluation/engine.py`

主要契约：

- 输入：`list[EvaluationCase]`、`QAPipeline`、judge `LLMClient`。
- 输出：`EvaluationReport`。

## 项目质量

当前自动化门禁：

- `ruff check .`
- `ruff format --check .`
- `mypy src tests`
- `pytest`

当前测试覆盖：

- 55 个测试通过。
- 外部依赖全部使用 fake/mock。
- 不需要网络。
- 不需要真实 GitHub token 或 LLM key。

## 相关文档

- `doc/progress.md`：构建进度与验收记录。
- `doc/build_summary.md`：构建总结。
- `doc/manual_smoke_test.md`：真实服务手动联调指南。
- `doc/prompt.md`：原始自主构建启动 prompt。
