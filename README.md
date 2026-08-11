# 🧠 SQL Agent with Tool Use (ReAct)

A ReAct-based agent that answers natural-language questions about a SQLite
database using **Python**, **Flask**, **HTML/CSS/JS**, and a local model
served by **Ollama** (e.g., Llama 3, Llama 3.2, Mistral).

---

## 📌 Concept & Workflow

**ReAct** (Reason + Act) interleaves reasoning with tool calls: the agent
thinks about what it needs, calls a tool, observes the result, and repeats
until it can give a final answer — instead of guessing SQL blind.

```
Question
   │
   ▼
Thought: what do I need to know?
   │
   ▼
Action: list_tables / get_schema / execute_sql
   │
   ▼
Observation: tool result fed back to the model
   │
   ▼
   (repeat Thought → Action → Observation as needed)
   │
   ▼
Thought: I now know the final answer
   │
   ▼
Final Answer
```

## 🛠️ Tools Exposed to the Agent

| Tool | Purpose |
| --- | --- |
| `list_tables` | Lists all table names in the database |
| `get_schema(table_name)` | Returns the `CREATE TABLE` statement for a table |
| `execute_sql(query)` | Runs a **read-only SELECT** query and returns rows (writes/DDL are rejected) |

The agent is instructed to always confirm schema with `list_tables` /
`get_schema` before writing a query, rather than guessing column names.

---

## 📁 Repository Structure

```
sql_agent/
│
├── app.py                  # Flask backend: ReAct loop, tools, Ollama caller
├── init_db.py               # Creates the sample SQLite database (company.db)
├── requirements.txt        # Flask, requests
├── .gitignore
│
├── templates/
│   └── index.html          # Web UI: question box, schema panel, ReAct trace
│
└── static/
    └── style.css            # Dark theme styling
```

## 🗄️ Sample Database (`company.db`)

Four tables, pre-populated with sample rows:

- `customers (customer_id, name, city, signup_date)`
- `products (product_id, name, category, price)`
- `orders (order_id, customer_id, order_date)`
- `order_items (order_item_id, order_id, product_id, quantity)`

---

## 🚀 Quick Start Guide

### 1. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 2. Create the Sample Database
```bash
python init_db.py
```

### 3. Setup Local LLM with Ollama
```bash
ollama pull llama3
ollama serve
```

### 4. Run the Application
```bash
python app.py
```

Open your browser at:
👉 **`http://127.0.0.1:5000`**

---

## 🧪 Sample Questions to Try

- "Which customer has placed the most orders?"
- "What is the total revenue from the Electronics category?"
- "List all products that have never been ordered."
- "Which city do most customers come from?"

---

## 📋 Features

- 🔁 **ReAct Loop**: Thought → Action → Observation, repeated until a Final Answer, capped at 6 steps for safety.
- 🧰 **Real Tool Use**: The agent must call `list_tables` / `get_schema` before it's allowed to reason about column names, and `execute_sql` to get real data.
- 🛡️ **Read-only Guardrail**: `execute_sql` rejects anything that isn't a `SELECT` statement.
- ⚡ **Local LLM via Ollama**: Runs 100% locally, no paid API keys required.
- 🎨 **Live ReAct Trace UI**: Each step (tool + reasoning) is rendered in the browser as the agent works.
- 🔄 **Model Agnostic**: Compatible with `llama3`, `llama3.2`, `mistral`, `phi3`, `gemma2`, etc.
