"""
SQL Agent with Tool Use (ReAct pattern)
========================================
A ReAct-based agent that answers natural-language questions about a
SQLite database. The LLM reasons in a Thought -> Action -> Observation
loop, choosing from a fixed set of database tools until it can produce
a Final Answer.

Tools exposed to the agent:
  1. list_tables         -> names of all tables in the database
  2. get_schema(table)   -> CREATE TABLE statement for one table
  3. execute_sql(query)  -> runs a read-only SELECT query, returns rows

Backend: Flask
LLM:     Local Ollama model (llama3 by default)
DB:      SQLite (company.db, created by init_db.py)
"""

import json
import re
import sqlite3

import requests
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

OLLAMA_API_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"
DB_PATH = "company.db"
MAX_STEPS = 6  # safety cap on ReAct loop iterations


# ---------------------------------------------------------------------------
# Ollama caller
# ---------------------------------------------------------------------------
def call_ollama(prompt: str, model: str = "llama3") -> str:
    """Sends a prompt to the local Ollama LLM and returns the raw text response."""
    payload = {"model": model, "prompt": prompt, "stream": False}

    try:
        response = requests.post(OLLAMA_API_URL, json=payload, timeout=120)

        if response.status_code == 404:
            raise RuntimeError(
                f"Model '{model}' not found in Ollama. Run `ollama pull {model}`."
            )
        if response.status_code != 200:
            raise RuntimeError(f"Ollama error {response.status_code}: {response.text}")

        return response.json().get("response", "").strip()

    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "Could not connect to Ollama. Make sure it's running "
            "(`ollama serve`) at http://127.0.0.1:11434."
        )
    except requests.exceptions.Timeout:
        raise RuntimeError("Ollama request timed out. Try a smaller/faster model.")


# ---------------------------------------------------------------------------
# Database tools available to the agent
# ---------------------------------------------------------------------------
def tool_list_tables(_arg: str = "") -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cur.fetchall()]
    conn.close()
    return ", ".join(tables) if tables else "No tables found."


def tool_get_schema(table_name: str) -> str:
    table_name = table_name.strip().strip('"').strip("'")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name = ?",
        (table_name,),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        return f"Table '{table_name}' not found."
    return row[0]


def tool_execute_sql(query: str) -> str:
    """Executes a read-only SELECT query. Any write/DDL statement is rejected."""
    cleaned = query.strip().strip("`").strip()
    if not re.match(r"(?is)^\s*select\b", cleaned):
        return "Rejected: only SELECT queries are allowed for this tool."

    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(cleaned)
        columns = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(25)  # cap rows returned to the agent
        conn.close()

        if not rows:
            return "Query returned no rows."

        result_lines = [" | ".join(columns)]
        for r in rows:
            result_lines.append(" | ".join(str(v) for v in r))
        return "\n".join(result_lines)

    except sqlite3.Error as e:
        return f"SQL error: {e}"


TOOLS = {
    "list_tables": tool_list_tables,
    "get_schema": tool_get_schema,
    "execute_sql": tool_execute_sql,
}


# ---------------------------------------------------------------------------
# ReAct prompt
# ---------------------------------------------------------------------------
SYSTEM_INSTRUCTIONS = """You are a ReAct agent that answers questions about a SQLite database by using tools. Reason step by step and only use the tools listed below.

Available tools:
- list_tables[] : returns the names of all tables in the database
- get_schema[table_name] : returns the CREATE TABLE statement for a table
- execute_sql[SELECT ...] : runs a read-only SELECT query and returns the rows

Strictly follow this format, one step at a time:

Thought: <reasoning about what to do next>
Action: <one of: list_tables, get_schema, execute_sql>
Action Input: <the input for that tool>

Stop right after "Action Input" and wait — the system will run the tool and give you an "Observation". Then continue with the next Thought.

When you have enough information, respond with:

Thought: I now know the final answer
Final Answer: <a clear, direct answer to the user's question>

Never invent table or column names — always confirm with list_tables and get_schema before writing a query. Never skip straight to Final Answer without at least one execute_sql call unless the question doesn't require data.
"""


def build_prompt(question: str, history: list) -> str:
    transcript = f"Question: {question}\n"
    for step in history:
        transcript += f"Thought: {step['thought']}\n"
        transcript += f"Action: {step['action']}\n"
        transcript += f"Action Input: {step['action_input']}\n"
        transcript += f"Observation: {step['observation']}\n"
    return SYSTEM_INSTRUCTIONS + "\n" + transcript + "Thought:"


def parse_step(raw_text: str):
    """
    Parses the model's output for one ReAct step.
    Returns either a dict with thought/action/action_input,
    or a dict with thought/final_answer.
    """
    text = "Thought:" + raw_text if not raw_text.strip().startswith("Thought:") else raw_text

    final_match = re.search(
        r"Thought:\s*(.*?)\s*Final Answer:\s*(.*)", text, re.DOTALL
    )
    if final_match:
        return {
            "thought": final_match.group(1).strip(),
            "final_answer": final_match.group(2).strip(),
        }

    step_match = re.search(
        r"Thought:\s*(.*?)\s*Action:\s*(.*?)\s*Action Input:\s*(.*?)(?:\n|$)",
        text,
        re.DOTALL,
    )
    if step_match:
        return {
            "thought": step_match.group(1).strip(),
            "action": step_match.group(2).strip(),
            "action_input": step_match.group(3).strip(),
        }

    # Model didn't follow the format — surface raw output as the thought
    return {"thought": text.strip(), "action": None, "action_input": None}


def run_agent(question: str, model: str):
    history = []
    for _ in range(MAX_STEPS):
        prompt = build_prompt(question, history)
        raw = call_ollama(prompt, model=model)
        parsed = parse_step(raw)

        if "final_answer" in parsed:
            return history, parsed["thought"], parsed["final_answer"]

        action = parsed.get("action")
        action_input = parsed.get("action_input") or ""

        if action not in TOOLS:
            observation = (
                f"Unknown tool '{action}'. Valid tools: "
                f"{', '.join(TOOLS.keys())}."
            )
        else:
            observation = TOOLS[action](action_input)

        history.append(
            {
                "thought": parsed["thought"],
                "action": action or "none",
                "action_input": action_input,
                "observation": observation,
            }
        )

    return history, "Reached step limit.", "I couldn't find a confident answer within the allowed steps. Try rephrasing the question."


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/models", methods=["GET"])
def get_installed_models():
    try:
        res = requests.get(OLLAMA_TAGS_URL, timeout=3)
        if res.status_code == 200:
            data = res.json()
            models = [m.get("name") for m in data.get("models", [])]
            return jsonify({"running": True, "models": models})
    except Exception:
        pass
    return jsonify({"running": False, "models": []})


@app.route("/api/schema", methods=["GET"])
def get_full_schema():
    """Convenience endpoint so the UI can show the DB structure up front."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT name, sql FROM sqlite_master WHERE type='table'")
    tables = [{"name": name, "sql": sql} for name, sql in cur.fetchall()]
    conn.close()
    return jsonify({"tables": tables})


@app.route("/api/ask", methods=["POST"])
def ask():
    data = request.get_json() or {}
    question = data.get("question", "").strip()
    model = data.get("model", "llama3").strip() or "llama3"

    if not question:
        return jsonify({"success": False, "error": "Please enter a question."}), 400

    try:
        history, final_thought, final_answer = run_agent(question, model)
        return jsonify(
            {
                "success": True,
                "model_used": model,
                "question": question,
                "steps": history,
                "final_thought": final_thought,
                "final_answer": final_answer,
            }
        )
    except RuntimeError as e:
        return jsonify({"success": False, "error": str(e)}), 500
    except Exception as e:
        return jsonify(
            {"success": False, "error": f"An unexpected error occurred: {str(e)}"}
        ), 500


if __name__ == "__main__":
    print("=======================================================")
    print(" SQL Agent (ReAct) - Web App Running")
    print(" Open your browser at: http://127.0.0.1:5000")
    print(" Make sure Ollama is running (`ollama serve`)")
    print(" Make sure company.db exists (`python init_db.py`)")
    print("=======================================================")
    app.run(host="127.0.0.1", port=5000, debug=True)
