# 工程常驻约定

本工程实现「智能客服 Agent + 评估闭环」MVP 核心链路 M1-M7。

## 工程规格

- 语言/版本：Python 3.11。
- 包管理：`uv`。
- 布局：`src/` 布局。
- 外部依赖一律走适配器接口：LLM、Embedding、向量库、GitHub。
- 真实实现与 fake 实现分离。
- 测试不依赖网络、不依赖真实 API key。
- 真实联调不在本轮范围，只产出手动联调指南。
- 代码风格：英文标识符 + 简洁中文 docstring/注释。
- 目标数据源：`datawhalechina/hello-agents`。

## 质量门禁

每个模块完成后必须通过：

1. `pytest`：全部通过，核心逻辑分支覆盖到位。
2. `mypy --strict`：零错误。
3. `ruff check .` 与 `ruff format --check .`：零问题。

统一入口为：

```bash
scripts/check.sh
```
