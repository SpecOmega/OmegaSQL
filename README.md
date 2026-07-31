# OmegaSQL — ΩSQL

> 连接大语言模型与关系型数据库的最后一块拼图。  
> 让每一个 AI Agent 都能像一个资深 DBA 一样，安全、精准、对话式地查询和分析数据。

**OmegaSQL** is the missing bridge between Large Language Models and relational databases.  
It lets every AI Agent query and analyse data safely, accurately and conversationally — like a senior DBA.

---

## Features

| Feature | Description |
|---------|-------------|
| 🗣️ **Conversational** | Full multi-turn chat history with configurable window size |
| 🔒 **Three safety modes** | `READ_ONLY`, `SAFE` (default), `UNRESTRICTED` |
| 🗄️ **Any SQL database** | SQLite, PostgreSQL, MySQL — anything SQLAlchemy supports |
| 🤖 **Any LLM** | OpenAI-compatible API; BYO client via `BaseLLMClient` |
| 🔍 **Auto schema context** | Live schema reflection fed into the LLM system prompt |
| 📊 **Formatted output** | Results rendered as Markdown tables with plain-English explanation |

---

## Quick start

### Install

```bash
pip install omegasql
# With PostgreSQL support:
pip install "omegasql[postgres]"
```

### Use

```python
from omegasql import OmegaAgent, OpenAIClient, SafetyMode

llm = OpenAIClient(api_key="sk-...", model="gpt-4o")

with OmegaAgent(
    db_url="sqlite:///northwind.db",
    llm_client=llm,
    safety_mode=SafetyMode.READ_ONLY,   # only SELECTs allowed
) as agent:

    result = agent.chat("Which customers placed more than 5 orders last month?")
    print(agent.display(result))

    result = agent.chat("Break that down by country.")
    print(agent.display(result))
```

Output:

```
SQL:
SELECT c.country, COUNT(*) AS orders
FROM customers c
JOIN orders o ON c.id = o.customer_id
WHERE o.order_date >= date('now', '-1 month')
GROUP BY c.country
HAVING COUNT(*) > 5
ORDER BY orders DESC

| country   |   orders |
|-----------|----------|
| USA       |       12 |
| Germany   |        7 |

2 row(s) returned.

This breaks down the previous result by the customer's country, ...
```

---

## Safety modes

| Mode | Allowed statements |
|------|--------------------|
| `READ_ONLY` | `SELECT` only |
| `SAFE` *(default)* | `SELECT`, `INSERT`, `UPDATE` / `DELETE` **with** a `WHERE` clause. DDL (`DROP`, `TRUNCATE`, `CREATE`, `ALTER`) is blocked. |
| `UNRESTRICTED` | Everything — use only in sandboxed / trusted environments |

```python
from omegasql import SafetyMode

agent = OmegaAgent(db_url=..., llm_client=..., safety_mode=SafetyMode.SAFE)
```

---

## Bring your own LLM

Implement `BaseLLMClient` to plug in any LLM:

```python
from omegasql.llm.client import BaseLLMClient
from omegasql.models import Message

class MyLocalLLM(BaseLLMClient):
    def chat(self, messages: list[Message], **kwargs) -> str:
        # call your local model / API
        return my_model.generate([m.to_dict() for m in messages])

agent = OmegaAgent(db_url=..., llm_client=MyLocalLLM())
```

---

## Schema filtering

Expose only a subset of tables to the LLM:

```python
agent = OmegaAgent(
    db_url=...,
    llm_client=llm,
    include_tables=["orders", "customers", "products"],
    exclude_tables=["audit_log"],
)
```

---

## API reference

### `OmegaAgent`

| Method / Property | Description |
|-------------------|-------------|
| `chat(message)` | Process a natural-language query; returns `QueryResult` |
| `display(result)` | Format a `QueryResult` as a human-readable string |
| `reset()` | Clear the conversation history |
| `refresh_schema()` | Re-reflect the database schema (useful after DDL changes) |
| `schema` | The reflected `SchemaInfo` object |

### `QueryResult`

| Field | Type | Description |
|-------|------|-------------|
| `sql` | `str \| None` | The generated SQL statement |
| `rows` | `list[dict]` | Result rows |
| `columns` | `list[str]` | Column names |
| `row_count` | `int` | Number of rows returned |
| `explanation` | `str` | Plain-English explanation from the LLM |
| `error` | `str \| None` | Error message if the query failed |
| `success` | `bool` | `True` when `error is None` |

---

## Development

```bash
# Clone and install in editable mode with dev dependencies
git clone https://github.com/SpecOmega/OmegaSQL.git
cd OmegaSQL
pip install -e ".[dev]"

# Run tests
pytest

# Lint
ruff check src tests
```

---

## License

MIT © SpecOmega
