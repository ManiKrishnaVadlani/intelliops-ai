from typing import Literal

from mcp.server.mcpserver import MCPServer

from app.engine import analytics, forecast, grouped, inventory, seed

server = MCPServer("IntelliOps retail demo")
DEMO = seed()
SERIES = grouped(DEMO)


@server.tool()
def demo_sales() -> dict:
    """Return sales totals from the public synthetic retail dataset."""
    result = analytics(DEMO)
    return {
        key: result[key]
        for key in ("total_sales", "observations", "products", "stores")
    }


@server.tool()
def demo_products() -> list[dict[str, str]]:
    """List available products and stores in the public demo."""
    return [{"product": product, "store": store} for product, store in SERIES]


@server.tool()
def demo_forecast(product: str, store: str, horizon: Literal[7, 14, 30] = 7) -> dict:
    """Return the baseline forecast from the public synthetic retail dataset."""
    rows = SERIES.get((product, store))
    if not rows:
        raise ValueError("Product and store combination is unavailable")
    return forecast(rows, horizon)


@server.tool()
def demo_inventory(product: str, store: str) -> dict:
    """Return inventory risk and a simulated reorder estimate for the public demo."""
    rows = SERIES.get((product, store))
    if not rows:
        raise ValueError("Product and store combination is unavailable")
    return inventory(rows)


if __name__ == "__main__":
    server.run(transport="stdio")
