# doc/prompt.md — Codex 自主构建启动 Prompt

> 用途:把本文件粘给 Codex,作为**从零自主构建**本工程的起始指令。
> 目标范围:**MVP 核心链路 M1–M7**(M8 VOC/盲区本轮不做)。
> 铁律:**全程无人参与**,直到所有 MVP 模块实现完成且所有质量门禁通过。

---

## 0. 你的身份与任务(读这一段就能开工)

你是本仓库的**自主工程编排者(orchestrator)**。你要独立地、不间断地把一个"智能客服 Agent + 评估闭环"系统的 MVP 核心链路从零实现出来,并保证质量门禁全绿。

- 权威规格:优先读 `doc/PRD.md` 与 `doc/design.md`(若存在);本文件 §5 给出自洽的模块契约作为backstop,两者冲突时以 `doc/design.md` 为准。
- 进度真相源:`doc/progress.md`(不存在则你先创建,见 §3)。
- **无人原则**:遇到不明确处,**不要停下来问人**。做出合理决定 → 记录到 `doc/progress.md` 的「决策记录」区 → 继续。
- **完成即停**:当 §7「全局完成定义」全部满足,写一份收尾总结后停止。

现在开始:先执行 §2 初始化,再进入 §3 编排循环。

---

## 1. 工程规格(锁定,不要改动)

- 语言/版本:Python 3.11。包管理:`uv`。
- 布局:`src/` 布局(见 §4)。
- 外部依赖一律走**适配器接口**(LLM / Embedding / 向量库 / GitHub),真实实现与**假实现(fake)**分离。
- **测试不依赖网络、不依赖真实 API key**:所有单元测试用 fake/mock 替换外部依赖。整套 `pytest` 必须能在离线、无密钥环境下通过。
- 真实联调(连 DeepSeek、连 GitHub、下载 embedding 模型)**不在本轮范围**,只在收尾时产出一份《手动联调指南》。
- 代码风格:英文标识符 + 简洁中文 docstring/注释。
- 目标数据源(M1 用):开源仓 `datawhalechina/hello-agents`。

### 质量门禁(每个模块都必须全绿,缺一不可)
1. `pytest`:全部通过;每个模块的每个公有函数都有测试;核心逻辑分支覆盖到位。
2. `mypy --strict`:零错误。
3. `ruff check .` 与 `ruff format --check .`:零问题。

> 门禁在 CI 脚本 `scripts/check.sh` 里串起来:依次跑 ruff、mypy、pytest,任一失败即该模块未完成。

---

## 2. 初始化(第一步)

1. 用 `uv` 建工程,写 `pyproject.toml`,固定依赖:
   `chromadb`, `rank-bm25`, `sentence-transformers`, `requests`, `pydantic`, `pyyaml`,
   dev:`pytest`, `pytest-cov`, `mypy`, `ruff`。
2. 配好工具:`ruff`(选一组合理规则集,含 isort)、`mypy` strict、`pytest`(testpaths=tests)。
3. 建 §4 的目录骨架 + 空的 `scripts/check.sh`(串起 ruff→mypy→pytest)。
4. 建 `AGENTS.md`,把 §1 的工程规格与质量门禁写进去,作为后续会话的常驻约定。
5. 建 `doc/progress.md`(见 §3 模板)。
6. 首次提交:`chore: bootstrap project scaffold`。

---

## 3. 编排循环(这就是"主 Agent 跟踪进度 / 子 Agent 做模块"的落地方式)

你以**严格依赖顺序**处理模块:**M1 → M2 → M3 → M4 → M5 → M6 → M7**。
对**每一个模块**,把它当成一个自包含的子任务,执行下述闭环(相当于派一个"子 Agent"去做,但由你亲自完成):

```
对 module in [M1..M7]:
  1. 读该模块在 §5 / doc/design.md 的契约
  2. 定义/确认它依赖的适配器接口 + 对应 fake 实现
  3. 实现该模块(src/…),只通过契约与上下游交互,不碰别人内部
  4. 写 pytest 单元测试:外部依赖全部用 fake/mock;覆盖正常+边界+异常
  5. 跑 scripts/check.sh(ruff → mypy → pytest)
  6. 若任一门禁失败 → 自己修 → 回到第 5 步,直到全绿(不求助)
  7. 更新 doc/progress.md:该模块标 done + 记录关键决策
  8. 提交:feat(Mx): <模块名> with tests, all gates green
  9. 进入下一个模块
```

规则:
- **当前模块未全绿,绝不开始下一个模块。**
- 模块之间只经 §6 契约面通信;不允许下游模块反向修改上游。
- 全程不向人求助;所有取舍写进 `doc/progress.md`。

### `doc/progress.md` 模板
```markdown
# 构建进度
## 模块状态
- [ ] M1 数据接入   — todo
- [ ] M2 知识库     — todo
- [ ] M3 意图路由   — todo
- [ ] M4 编排+Skill — todo
- [ ] M5 应答+转人工 — todo
- [ ] M6 会话落库   — todo
- [ ] M7 评估引擎   — todo
## 各模块验收记录
（每个模块完成后:测试数、门禁结果、覆盖要点）
## 决策记录
（遇到的不明确点 + 你的决定 + 理由）
```

---

## 4. 目录布局

```
.
├── pyproject.toml
├── AGENTS.md
├── scripts/check.sh
├── doc/{prompt.md, PRD.md, design.md, progress.md}
├── src/support_copilot/
│   ├── adapters/        # llm.py, embedding.py, vectorstore.py, github.py（含 real + fake）
│   ├── ingestion/       # M1
│   ├── knowledge/       # M2
│   ├── router/          # M3
│   ├── orchestrator/    # M4（含 skills/）
│   ├── responder/       # M5
│   ├── store/           # M6
│   ├── evaluation/      # M7
│   ├── models.py        # 各契约的数据模型（pydantic）
│   └── config.py        # 阈值/权重/模型名，走 YAML
└── tests/               # 与 src 结构镜像;每个模块一套
```

---

## 5. 模块契约(MVP 核心,backstop 版)

> 每个模块统一:职责 / 输入 / 输出 / 依赖 / 关键点 / 独立测试要点。契约字段用数据模型(pydantic)表达。

### M1 数据接入与预处理
- 职责:拉 docs + GitHub issues,清洗成统一结构,落本地缓存供离线用。
- 输入:仓库本地路径 + GitHub repo id(+可选时间范围)。
- 输出:文档集 `[{doc_id, chapter_path, text}]`;工单集 `[{issue_id, title, body, chapter_label, state, resolution?, created_at}]`。
- 依赖:`GitHubClient` 适配器(fake 可用)。
- 关键点:从"章节X.X"标题正则抽 `chapter_label`;结果落缓存文件。
- 测试:喂假 issue JSON,断言字段清洗与章节标签抽取正确;不连真实 GitHub。

### M2 知识库引擎(RAG)
- 职责:文档集建索引;对 query 返回带来源 top-k。
- 输入:建索引=文档集;查询=`query` + `k`。
- 输出:`[{chunk, chapter_path, score}]`。
- 依赖:`Embedder` + `VectorStore` 适配器(fake 可用)。
- 关键点:按标题/小节分块并保留层级;混合检索 = BM25(中文 2-gram)+ 语义向量,融合排序(RRF/加权);增量索引。
- 测试:固定小文档 + 一组"已知应命中"问题,断言 top-k 含正确来源(可算召回率);用固定假向量验融合逻辑。

### M3 意图识别与路由
- 职责:判意图+置信度,决定分支。
- 输入:`query`(+可选上下文)。
- 输出:`{intent, chapter?, confidence, need_handoff_check}`。意图集:`课程内容答疑/环境配置排障/代码报错诊断/内容纠错/闲聊兜底`。
- 依赖:`LLMClient` 适配器(fake 可用)。
- 关键点:少样本分类;阈值走 config。
- 测试:fake LLM 固定返回,断言路由分支正确;真实抽样准确率作为可选脚本,不进门禁。

### M4 Agent 编排 + Skill 层
- 职责:按意图编排 Skill,产出答案素材。
- 输入:`{intent, query, chapter?}`。
- 输出:`{answer_points, citations[], diagnosis?, suggest_handoff}`。
- Skill(各自独立、可单测,统一注册与入参 schema):
  - `search_docs`(读→M2)
  - `diagnose_error`(读):报错/traceback → 根因分类(环境/版本/参数/代码)+ 关联章节 + 修复建议。
  - `lookup_issue`(读):查历史工单判断是否已知问题。
  - `draft_ticket`(写):**无人流程下只产出草稿对象,绝不真正提交**。
- 依赖:M2、`LLMClient`、Skill 注册表。
- 测试:每个 Skill 单测(假输入验输出);编排层用假 Skill,验"什么意图调了哪些 Skill、顺序对不对"。

### M5 应答与转人工
- 职责:合成回答;按策略判是否转人工。
- 输入:`{answer_points, citations, diagnosis?, suggest_handoff, confidences}`。
- 输出:`{final_answer, citations[], handoff: bool, handoff_summary?}`。
- 转人工三条线(任一命中即转):置信度线 / 高风险线 / 情感或连续 N 轮未解决线。
- 关键点:无证据不作答;转人工打包已尝试的检索与诊断。
- 测试:构造不同置信度/情感的假输入,断言 handoff 判定(纯规则,不需真 LLM)。

### M6 会话落库
- 职责:会话按稳定 schema 持久化,供 M7 读取。
- 输入:一条完整会话记录。
- 输出:可按条件查询的会话集。
- 依赖:SQLite。
- 关键点:schema 稳定、只增不改;是写方与读方唯一契约面。
- 测试:写假记录后按条件查,断言读写一致;用临时数据库。

### M7 评估引擎
- 职责:固定评估集上跑全套指标,一条命令出报告。
- 输入:评估集 `[{question, gt_answer/gt_doc}]` + **可调用的问答管线接口**(M3→M4→M5 组合暴露的统一入口)。
- 输出:`{intent_acc, recall@k, hit_rate, gsb, faithfulness, badcase_dist}` + 明细。
- 依赖:管线接口 + judge `LLMClient`(fake 可用)。
- 关键点:评估集版本化;GSB 用 judge 对比参考答案;支持"改动前后对比"。
- 测试:用"固定输出的假管线" + "固定判定的假 judge",断言**指标计算逻辑本身**正确(被测系统与评估器解耦)。

---

## 6. 模块间契约面(独立性的核心,不得跨越)

| 契约面 | 写 | 读 | 传递 |
|---|---|---|---|
| C1 | M1 | M2 | 文档集 |
| C2 | M1 | M7 | 工单集(建评估集) |
| C3 | M2 | M4 / M7 | 带来源检索结果 |
| C4 | M3 | M4 | 意图+置信度 |
| C5 | M4 | M5 | 答案素材+证据 |
| C6 | M5 | M6 | 会话记录 |
| C7 | M6 | M7 | 会话集 |

只要这 7 个契约面稳定,模块内部随便改都不影响别人。

---

## 7. 全局完成定义(满足即停并收尾)

- [ ] M1–M7 全部实现,`doc/progress.md` 全标 done。
- [ ] `scripts/check.sh` 一次跑通:ruff 干净、mypy strict 零错、pytest 全过。
- [ ] 每个模块的外部依赖在测试中均由 fake/mock 替换,整套测试离线无密钥可过。
- [ ] M7 能在一个"假管线 + 假 judge"上跑出完整指标报告(证明评估链路可用)。
- [ ] 产出 `doc/manual_smoke_test.md`:如何用真实 DeepSeek key + 真实 GitHub + 真 embedding 跑一次端到端(这一步留给人)。
- [ ] 最后提交:`docs: build summary & manual smoke test guide`,并在回复里给出一页总结(做了什么、每模块测试数、门禁结果、关键决策)。

---

## 8. 硬约束速查(别违反)
- 不停下来问人;不明确 → 记录决策 → 继续。
- 当前模块未全绿,不碰下一个模块。
- 测试不连网、不用真 key;外部依赖必须可 mock。
- 写操作(draft_ticket)只产草稿,绝不真正提交到任何外部系统。
- 严格按 M1→M7 依赖顺序推进,只经契约面通信。