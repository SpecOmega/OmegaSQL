# OmegaSQL
# ΩmegaSQL — 面向 AI Agent 的终极自然语言数据库引擎

<p align="center">
  <img src="https://img.shields.io/badge/status-alpha-orange" alt="Status Alpha">
  <img src="https://img.shields.io/badge/license-Apache%202.0-blue" alt="License">
  <img src="https://img.shields.io/badge/python-3.10%2B-green" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/LLM-Agnostic-purple" alt="LLM Agnostic">
</p>

<p align="center">
  <b>连接大语言模型与关系型数据库的最后一块拼图。</b><br>
  让每一个 AI Agent 都能像一个资深 DBA 一样，安全、精准、对话式地查询和分析数据。
</p>

---

## 🔥 为什么需要 OmegaSQL？

今天的 AI Agent 可以写诗、编程，但面对你的数据库时，却经常犯这些**致命错误**：

- 🚫 **幻觉 SQL**：生成的查询语法正确，但表名、字段名凭空捏造。
- 🚫 **上下文盲区**：不理解你的数据库 Schema 背后的业务含义。
- 🚫 **一次性回答**：多轮对话中丢失上下文，无法就同一个分析任务深入追问。
- 🚫 **安全失控**：直接执行未经验证的“危险 SQL”，没有沙箱和权限控制。
- 🚫 **无法协同**：缺乏和现有工具（代码执行、图表生成、数据导出）的原生对接能力。

**OmegaSQL 不是又一个简单的 Text-to-SQL 库。**  
它是一个专为 **AI Agent 时代** 设计的完整自然语言数据库引擎，将 AI 的推理能力、数据库的严谨性和 Agent 的自主决策完美融合。

> 这也是我们未来商业化 **NLPDB（自然语言数据库）** 产品的开源核心。你正在看到的，是一个终将改变人类与数据交互方式的基座。

---

## 💡 核心特性

| 特性 | 描述 |
|------|------|
| 🧠 **Agent-Native 架构** | 专为 AI Agent 设计的多步推理流水线：理解意图 → 检索 Schema → 生成 SQL → 沙箱验证 → 自我纠错 → 执行并解释 |
| 🌐 **多模型多方言** | 支持 OpenAI、Claude、DeepSeek、Llama 等主流 LLM，兼容 MySQL、PostgreSQL、DuckDB、SQLite 等多种数据库 |
| 🔍 **业务语义感知** | 通过语义索引将“客户名称”自动映射到 `customers.name`，告别因表名歧义导致的幻觉 |
| 💬 **对话式分析** | 原生支持多轮上下文记忆，你可以追问：“那上个月呢？”“按地区拆开看看”“剔除掉退款订单” |
| 🛡️ **安全沙箱与审计** | 所有生成 SQL 先在隔离环境中执行并校验，高危操作（DROP/ALTER）需显式授权，全程可审计 |
| 🔗 **工具增强生态** | 内置图表生成、数据导出、Python 代码执行等 Agent 工具，分析结果可直接输出为可视化或报表 |
| ⚡ **渐进式复杂度** | 一个命令同时支持“查一下昨天的订单总数”和“找出复购率最高的前10%客户并解释增长原因” |

---

## 📸 30 秒快速感受

```python
from omegasql import OmegaAgent

# 1. 连接数据库，注入业务语义
agent = OmegaAgent(
    db_url="postgresql://user:pass@localhost:5432/sales",
    semantic_layer="path/to/sales_semantic.yaml"   # 业务语义定义
)

# 2. 像和同事说话一样提问
answer = agent.chat("谁是我们上个季度消费最高的三位客户？他们分别买了什么？")

# 3. 得到的不只是 SQL，还有可解释的结果与后续建议
print(answer.result)       # DataFrame
print(answer.sql)          # 已校对的 SQL
print(answer.explanation)  # 为何这样查，如何确保准确
