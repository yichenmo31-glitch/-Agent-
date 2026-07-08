# 手动联调指南

本指南用于在人工提供真实凭据后跑一次端到端 smoke test。自动化测试仍然只使用 fake/mock，不依赖网络或 API key。

## 1. 准备环境

```bash
uv sync --dev
```

设置环境变量：

```bash
export DEEPSEEK_API_KEY="your-deepseek-key"
export GITHUB_TOKEN="your-github-token"
```

Windows PowerShell：

```powershell
$env:DEEPSEEK_API_KEY = "your-deepseek-key"
$env:GITHUB_TOKEN = "your-github-token"
```

## 2. 准备数据源

```bash
git clone https://github.com/datawhalechina/hello-agents.git data/hello-agents
```

真实 GitHub repo id：

```text
datawhalechina/hello-agents
```

## 3. 真实接入 M1

在临时脚本或 REPL 中组合：

```python
from pathlib import Path
from support_copilot.adapters.github import RequestsGitHubClient
from support_copilot.ingestion import ingest_sources

result = ingest_sources(
    repo_path=Path("data/hello-agents"),
    repo_id="datawhalechina/hello-agents",
    github_client=RequestsGitHubClient(token=os.environ["GITHUB_TOKEN"]),
    cache_dir=Path("data/cache"),
)
```

检查：

- `data/cache/ingestion_cache.json` 存在。
- documents 非空。
- issues 可为空，但不应报错。

## 4. 真实知识库 M2

当前 MVP 已提供 `FakeEmbedder` 与 `InMemoryVectorStore`。如需真实 embedding，可新增一个实现 `Embedder` 协议的适配器，内部调用 `sentence-transformers`：

```python
class SentenceTransformerEmbedder:
    def __init__(self, model_name: str = "BAAI/bge-small-zh-v1.5") -> None:
        self._model = SentenceTransformer(model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts, normalize_embeddings=True).tolist()
```

然后：

```python
from support_copilot.adapters.vectorstore import InMemoryVectorStore
from support_copilot.knowledge import HybridKnowledgeBase

kb = HybridKnowledgeBase(SentenceTransformerEmbedder(), InMemoryVectorStore())
kb.add_documents(result.documents)
print(kb.query("如何配置 Python 环境？", k=3))
```

## 5. 真实路由与编排 M3-M5

使用 `DeepSeekLLMClient` 替换 fake：

```python
from support_copilot.adapters.llm import DeepSeekLLMClient
from support_copilot.router import route_query

llm = DeepSeekLLMClient(api_key=os.environ["DEEPSEEK_API_KEY"])
route = route_query("安装依赖时报 ModuleNotFoundError 怎么办？", llm)
```

再注册 skill：

```python
from support_copilot.orchestrator import AgentOrchestrator, SkillRegistry
from support_copilot.orchestrator.skills import (
    DiagnoseErrorSkill,
    DraftTicketSkill,
    LookupIssueSkill,
    SearchDocsSkill,
)
from support_copilot.responder import synthesize_response
from support_copilot.models import ConfidenceBundle, ResponseInput

registry = SkillRegistry()
registry.register(SearchDocsSkill(kb))
registry.register(DiagnoseErrorSkill())
registry.register(LookupIssueSkill(result.issues))
registry.register(DraftTicketSkill())

material = AgentOrchestrator(registry).run("安装依赖时报 ModuleNotFoundError 怎么办？", route)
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

## 6. 会话落库 M6

```python
from datetime import UTC, datetime
from support_copilot.models import ConversationRecord
from support_copilot.store import ConversationStore

record = ConversationRecord(
    conversation_id="smoke-1",
    turn_id="smoke-1-turn-1",
    user_query="安装依赖时报 ModuleNotFoundError 怎么办？",
    route=route,
    material=material,
    response=response,
    created_at=datetime.now(UTC),
)

with ConversationStore(Path("data/session.db")) as store:
    store.initialize()
    store.add_record(record)
    print(store.query_records(conversation_id="smoke-1"))
```

## 7. 评估 M7

真实 smoke test 先用少量人工评估样例：

```python
from support_copilot.evaluation import evaluate_cases
from support_copilot.models import EvaluationCase, PipelineAnswer

class Pipeline:
    def answer(self, question: str) -> PipelineAnswer:
        route = route_query(question, llm)
        material = AgentOrchestrator(registry).run(question, route)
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
        return PipelineAnswer(
            route=route,
            response=response,
            retrieved_docs=[citation.source for citation in material.citations],
        )

cases = [
    EvaluationCase(
        case_id="smoke-install",
        question="如何配置 Python 环境？",
        gt_answer="应说明 Python/虚拟环境/依赖安装步骤。",
        gt_doc="README.md",
    )
]
print(evaluate_cases(cases, Pipeline(), llm))
```

## 8. 退出标准

- 真实 M1 能写入缓存。
- M2 query 能返回带来源结果。
- M3-M5 能输出最终回答与 citations。
- M6 能写入并读回 smoke conversation。
- M7 能产出 `EvaluationReport`。
- 任一步失败时，保留输入、输出、traceback 与环境变量名，不要提交真实 key。
