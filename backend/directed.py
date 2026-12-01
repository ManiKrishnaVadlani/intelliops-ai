import json
import time
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.engine import analytics, forecast, inventory
from backend.gateway import GatewayUnavailable, complete


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Forecast(Empty):
    horizon: Literal[7, 14, 30] = 7


class Scenario(Empty):
    change: float = Field(default=0, ge=-100, le=300)
    delay: int = Field(default=0, ge=0, le=90)
    stock: int = Field(default=0, ge=-100000, le=100000)


class Retrieval(Empty):
    query: str = Field(min_length=2, max_length=400)


class State(TypedDict):
    messages: list[dict]
    reply: dict
    traces: list[dict]
    citations: list[dict]
    calls: int


def run(messages, policy, question, workspace, rows, all_rows, lookup):
    definitions = {
        "sales": (
            "Return dataset sales totals",
            Empty,
            lambda _: {
                key: value
                for key, value in analytics(all_rows).items()
                if key in ("total_sales", "observations", "stores", "categories")
            },
        ),
        "forecast": (
            "Forecast the selected series",
            Forecast,
            lambda args: forecast(rows, args.horizon)["points"],
        ),
        "inventory": (
            "Calculate stock risk and simulated reorder quantities",
            Empty,
            lambda _: inventory(rows),
        ),
        "anomalies": (
            "Find unusual sales in the selected series",
            Empty,
            lambda _: analytics(rows)["anomalies"][:5],
        ),
        "scenario": (
            "Simulate demand, lead time and stock adjustments",
            Scenario,
            lambda args: inventory(rows, args.change, args.delay, args.stock),
        ),
        "retrieve": (
            "Retrieve relevant private workspace document excerpts",
            Retrieval,
            lambda args: lookup(args.query),
        ),
    }
    if lookup is None:
        del definitions["retrieve"]
    schema = [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": model.model_json_schema(),
            },
        }
        for name, (description, model, _) in definitions.items()
    ]
    started = time.monotonic()
    time_budget, tool_rounds = (20, 2) if lookup is None else (30, 3)

    def ask(state):
        if time.monotonic() - started > time_budget:
            raise GatewayUnavailable("Agent time budget exceeded")
        reply = complete(
            state["messages"],
            policy,
            question,
            len(state["citations"]),
            workspace,
            tools=schema if state["calls"] < tool_rounds else None,
            cache=False,
            deadline=started + time_budget,
        )
        return {"reply": reply}

    def execute(state):
        traces = list(state["traces"])
        citations = list(state["citations"])
        new_messages = list(state["messages"])
        calls = state["reply"]["tool_calls"]
        new_messages.append({"role": "assistant", "content": None, "tool_calls": calls})
        for call in calls:
            name = call["function"]["name"]
            status = "ok"
            try:
                if time.monotonic() - started > time_budget:
                    raise GatewayUnavailable("Agent time budget exceeded")
                if name not in definitions:
                    raise ValueError("Unknown tool")
                _, model, fn = definitions[name]
                args = model.model_validate_json(call["function"]["arguments"])
                result = fn(args)
                if name == "retrieve":
                    by_id = {str(item["id"]): item for item in citations}
                    for hit in result:
                        key = str(hit["id"])
                        if key not in by_id:
                            item = {"source": len(citations) + 1, **hit}
                            citations.append(item)
                            by_id[key] = item
                    result = [by_id[str(hit["id"])] for hit in result]
            except (ValidationError, ValueError):
                result = {"error": "Invalid tool arguments or unavailable data"}
                status = "error"
            traces.append({"tool": name, "status": status})
            new_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(result, default=str),
                }
            )
        return {
            "messages": new_messages,
            "traces": traces,
            "citations": citations,
            "calls": state["calls"] + 1,
        }

    graph = StateGraph(State)
    graph.add_node("ask", ask)
    graph.add_node("execute", execute)
    graph.add_edge(START, "ask")
    graph.add_conditional_edges(
        "ask",
        lambda state: "execute" if state["reply"].get("tool_calls") else END,
        {"execute": "execute", END: END},
    )
    graph.add_edge("execute", "ask")
    return graph.compile().invoke(
        {"messages": messages, "calls": 0, "traces": [], "citations": []},
        config={"recursion_limit": 10},
    )
