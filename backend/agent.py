from typing import TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph


class AgentState(TypedDict, total=False):
    question: str
    plan: list[str]
    evidence: dict


def gather(question, rows, all_rows, lookup):
    from app.engine import analytics, forecast, inventory

    @tool
    def sales() -> dict:
        """Return retail sales totals for the active dataset."""
        result = analytics(all_rows)
        return {
            key: result[key]
            for key in ("total_sales", "observations", "categories", "stores")
        }

    @tool
    def product() -> dict:
        """Return the selected product and store's latest observed record."""
        return rows[-1]

    @tool
    def demand() -> list:
        """Forecast demand for the selected series for the next seven days."""
        return forecast(rows, 7)["points"]

    @tool
    def stock() -> dict:
        """Calculate inventory risk, lead time, and simulated reorder quantity."""
        return inventory(rows)

    @tool
    def anomalies() -> list:
        """Return the most severe sales anomalies for the selected series."""
        return analytics(rows)["anomalies"][:5]

    @tool
    def policies() -> list:
        """Retrieve workspace knowledge excerpts for the user's question."""
        return lookup(question)

    tools = {
        item.name: item for item in (sales, product, demand, stock, anomalies, policies)
    }

    def plan(state):
        words = state["question"].lower()
        chosen = ["product", "demand", "stock", "policies"]
        if any(
            term in words for term in ("sales", "revenue", "category", "categories")
        ):
            chosen.insert(0, "sales")
        if any(term in words for term in ("anomal", "unusual", "spike", "outlier")):
            chosen.append("anomalies")
        return {"plan": chosen}

    def run(state):
        evidence = {}
        for name in state["plan"]:
            try:
                evidence[name] = tools[name].invoke({})
            except ValueError as error:
                evidence[name] = {"unavailable": str(error)}
        return {"evidence": evidence}

    graph = StateGraph(AgentState)
    graph.add_node("plan", plan)
    graph.add_node("collect_evidence", run)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "collect_evidence")
    graph.add_edge("collect_evidence", END)
    return graph.compile().invoke({"question": question}, config={"recursion_limit": 5})
