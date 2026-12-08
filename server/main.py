from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Literal, Optional
from datetime import date, datetime, timedelta
import uuid
from pydantic import BaseModel, Field
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
# Restricted to the local frontend. Wildcard origins combined with credentials let any
# web page read and write the API while it runs. No cookies are used, so credentials stay off.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    # Add has_purchase_order flag to each backlog item
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        # Check if this backlog item has a purchase order
        has_po = any(po["backlog_item_id"] == item["id"] for po in purchase_orders)
        item_dict["has_purchase_order"] = has_po
        result.append(item_dict)
    return result

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

@app.get("/api/reports/quarterly")
def get_quarterly_reports():
    """Get quarterly performance reports"""
    # Calculate quarterly statistics from orders
    quarters = {}

    for order in orders:
        order_date = order.get('order_date', '')
        # Determine quarter
        if '2025-01' in order_date or '2025-02' in order_date or '2025-03' in order_date:
            quarter = 'Q1-2025'
        elif '2025-04' in order_date or '2025-05' in order_date or '2025-06' in order_date:
            quarter = 'Q2-2025'
        elif '2025-07' in order_date or '2025-08' in order_date or '2025-09' in order_date:
            quarter = 'Q3-2025'
        elif '2025-10' in order_date or '2025-11' in order_date or '2025-12' in order_date:
            quarter = 'Q4-2025'
        else:
            continue

        if quarter not in quarters:
            quarters[quarter] = {
                'quarter': quarter,
                'total_orders': 0,
                'total_revenue': 0,
                'delivered_orders': 0,
                'avg_order_value': 0
            }

        quarters[quarter]['total_orders'] += 1
        quarters[quarter]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[quarter]['delivered_orders'] += 1

    # Calculate averages and fulfillment rate
    result = []
    for q, data in quarters.items():
        if data['total_orders'] > 0:
            data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
            data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)

    # Sort by quarter
    result.sort(key=lambda x: x['quarter'])
    return result

@app.get("/api/reports/monthly-trends")
def get_monthly_trends():
    """Get month-over-month trends"""
    months = {}

    for order in orders:
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        # Extract month (format: YYYY-MM-DD)
        month = order_date[:7]  # Gets YYYY-MM

        if month not in months:
            months[month] = {
                'month': month,
                'order_count': 0,
                'revenue': 0,
                'delivered_count': 0
            }

        months[month]['order_count'] += 1
        months[month]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[month]['delivered_count'] += 1

    # Convert to list and sort
    result = list(months.values())
    result.sort(key=lambda x: x['month'])
    return result

# Tasks (in-memory, reset at restart)
class Task(BaseModel):
    id: str
    title: str
    priority: Literal["low", "medium", "high"]
    dueDate: date
    status: Literal["pending", "completed"]

class CreateTaskRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    priority: Literal["low", "medium", "high"] = "medium"
    dueDate: date

tasks: List[dict] = []

@app.get("/api/tasks", response_model=List[Task])
def get_tasks():
    """Get all tasks created through the API"""
    return tasks

@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(request: CreateTaskRequest):
    """Create a task. New tasks start as pending."""
    task = {
        "id": str(uuid.uuid4()),
        "title": request.title.strip(),
        "priority": request.priority,
        "dueDate": request.dueDate.isoformat(),
        "status": "pending",
    }
    tasks.insert(0, task)
    return task

@app.patch("/api/tasks/{task_id}", response_model=Task)
def toggle_task(task_id: str):
    """Toggle a task between pending and completed"""
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    task["status"] = "completed" if task["status"] == "pending" else "pending"
    return task

@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: str):
    """Delete a task"""
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    tasks.remove(task)
    return {"message": "Task deleted", "id": task_id}

# Purchase orders (created in memory, appended to the purchase_orders list used by /api/backlog)
class CreatePurchaseOrderRequest(BaseModel):  # request body for POST /api/purchase-orders
    backlog_item_id: str
    supplier_name: str = Field(min_length=1)
    # Upper bounds and allow_inf_nan=False reject values such as inf or NaN, which would
    # otherwise produce infinite totals and crash the restock budget computation.
    quantity: int = Field(gt=0, le=1_000_000)
    unit_cost: float = Field(ge=0, le=1_000_000_000, allow_inf_nan=False)
    expected_delivery_date: date
    notes: Optional[str] = None

@app.get("/api/purchase-orders/{backlog_item_id}", response_model=PurchaseOrder)
def get_purchase_order_by_backlog_item(backlog_item_id: str):
    """Get the purchase order attached to a backlog item"""
    po = next((po for po in purchase_orders if po["backlog_item_id"] == backlog_item_id), None)
    if not po:
        raise HTTPException(status_code=404, detail="No purchase order for this backlog item")
    return po

@app.post("/api/purchase-orders", response_model=PurchaseOrder, status_code=201)
def create_purchase_order(request: CreatePurchaseOrderRequest):
    """Create a purchase order for a backlog item"""
    if not any(item["id"] == request.backlog_item_id for item in backlog_items):
        raise HTTPException(status_code=404, detail="Backlog item not found")
    po = {
        "id": f"PO-{len(purchase_orders) + 1:04d}",
        "backlog_item_id": request.backlog_item_id,
        "supplier_name": request.supplier_name.strip(),
        "quantity": request.quantity,
        "unit_cost": request.unit_cost,
        "expected_delivery_date": request.expected_delivery_date.isoformat(),
        "status": "pending",
        "created_date": date.today().isoformat(),
        "notes": request.notes,
    }
    purchase_orders.append(po)
    return po

# Restocking: budget-based recommendations and submitted restock orders (in memory)
def compute_lead_times(source_orders: list) -> tuple:
    """Average days between order_date and actual_delivery, per category, plus a global fallback."""
    from datetime import datetime
    per_category = {}
    all_days = []
    for order in source_orders:
        if not order.get("actual_delivery") or not order.get("order_date"):
            continue
        try:
            start = datetime.fromisoformat(order["order_date"])
            end = datetime.fromisoformat(order["actual_delivery"])
        except ValueError:
            continue
        days = max(0, (end - start).days)
        all_days.append(days)
        per_category.setdefault(order.get("category", ""), []).append(days)
    global_avg = round(sum(all_days) / len(all_days)) if all_days else 14
    by_category = {
        cat: round(sum(days) / len(days))
        for cat, days in per_category.items() if days
    }
    return by_category, global_avg

lead_time_by_category, lead_time_fallback_days = compute_lead_times(orders)

def lead_time_for(category: str) -> int:
    return lead_time_by_category.get(category, lead_time_fallback_days)

def build_sku_index() -> dict:
    """Per SKU: name, category, unit_cost and stock.

    Only about one forecast SKU out of nine exists in inventory.json, so the index also covers
    forecast SKUs (stock 0) and takes unit costs from the latest-listed order price when the SKU
    has no inventory record. Inventory data wins when both exist.
    """
    index = {}
    for order in orders:
        for line in order.get("items", []):
            entry = index.setdefault(line["sku"], {"name": line.get("name", line["sku"]),
                                                   "category": order.get("category", ""),
                                                   "unit_cost": None, "stock": 0})
            if entry["unit_cost"] is None:
                entry["unit_cost"] = line.get("unit_price")
    for forecast in demand_forecasts:
        index.setdefault(forecast["item_sku"], {"name": forecast["item_name"], "category": "",
                                                "unit_cost": None, "stock": 0})
    for item in inventory_items:
        entry = index.setdefault(item["sku"], {"name": item["name"], "category": item["category"],
                                               "unit_cost": None, "stock": 0})
        entry["name"] = item["name"]
        entry["category"] = item["category"]
        entry["unit_cost"] = item["unit_cost"]
        entry["stock"] += item["quantity_on_hand"]
    return index

class RestockRecommendation(BaseModel):
    sku: str
    name: str
    category: str
    quantity: int
    unit_cost: float
    line_total: float
    trend: str
    forecasted_demand: int
    current_stock: int
    incoming_quantity: int

class RestockRecommendations(BaseModel):
    budget: float
    total_cost: float
    remaining_budget: float
    items: List[RestockRecommendation]

class RestockOrderItem(BaseModel):
    sku: str
    # Same bounds as purchase orders: no inf/NaN, no unbounded values.
    quantity: int = Field(gt=0, le=1_000_000)
    unit_cost: float = Field(ge=0, le=1_000_000_000, allow_inf_nan=False)

class CreateRestockOrderRequest(BaseModel):
    items: List[RestockOrderItem] = Field(min_length=1, max_length=200)

class RestockOrder(BaseModel):
    id: str
    order_date: str
    expected_delivery: str
    lead_time_days: int
    items: List[RestockOrderItem]
    total_value: float
    status: str

restock_orders: List[dict] = []

@app.get("/api/restock/recommendations", response_model=RestockRecommendations)
def get_restock_recommendations(budget: float = Query(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)):
    """Recommend items to restock within a budget, prioritising the largest shortfall vs forecast"""
    index = build_sku_index()
    # Quantities already ordered (submitted restock orders) count as incoming stock
    incoming_by_sku = {}
    for order in restock_orders:
        for line in order["items"]:
            incoming_by_sku[line["sku"]] = incoming_by_sku.get(line["sku"], 0) + line["quantity"]

    candidates = []
    for forecast in demand_forecasts:
        inv = index.get(forecast["item_sku"])
        if not inv or inv["unit_cost"] is None:
            continue
        stock = inv["stock"]
        incoming = incoming_by_sku.get(forecast["item_sku"], 0)
        shortfall = max(0, forecast["forecasted_demand"] - stock - incoming)
        if shortfall == 0:
            continue
        candidates.append((forecast, inv, stock, incoming, shortfall))

    # Increasing trend first, then largest shortfall
    candidates.sort(key=lambda c: (c[0]["trend"] != "increasing", -c[4]))

    remaining = budget
    items = []
    for forecast, inv, stock, incoming, shortfall in candidates:
        unit_cost = inv["unit_cost"]
        if unit_cost <= 0 or remaining < unit_cost:
            continue
        quantity = min(shortfall, int(remaining // unit_cost))
        if quantity <= 0:
            continue
        line_total = round(quantity * unit_cost, 2)
        remaining = round(remaining - line_total, 2)
        items.append({
            "sku": forecast["item_sku"],
            "name": inv["name"],
            "category": inv["category"],
            "quantity": quantity,
            "unit_cost": unit_cost,
            "line_total": line_total,
            "trend": forecast["trend"],
            "forecasted_demand": forecast["forecasted_demand"],
            "current_stock": stock,
            "incoming_quantity": incoming,
        })

    total_cost = round(budget - remaining, 2)
    return {"budget": budget, "total_cost": total_cost, "remaining_budget": remaining, "items": items}

@app.get("/api/restock-orders", response_model=List[RestockOrder])
def get_restock_orders():
    """Get restock orders submitted during this server run"""
    return restock_orders

@app.post("/api/restock-orders", response_model=RestockOrder, status_code=201)
def create_restock_order(request: CreateRestockOrderRequest):
    """Submit a restock order. Each SKU must exist in the inventory."""
    index = build_sku_index()
    unknown = [item.sku for item in request.items if index.get(item.sku, {}).get("unit_cost") is None]
    if unknown:
        raise HTTPException(status_code=422, detail=f"Unknown SKU(s): {', '.join(unknown)}")

    category = index[request.items[0].sku]["category"]
    lead_days = lead_time_for(category)
    now = datetime.now().replace(microsecond=0)
    order = {
        "id": f"RO-{len(restock_orders) + 1:04d}",
        "order_date": now.isoformat(),
        "expected_delivery": (now + timedelta(days=lead_days)).isoformat(),
        "lead_time_days": lead_days,
        "items": [item.model_dump() for item in request.items],
        "total_value": round(sum(item.quantity * item.unit_cost for item in request.items), 2),
        "status": "submitted",
    }
    restock_orders.append(order)
    return order

if __name__ == "__main__":
    import uvicorn
    # Bound to localhost only: the API has no authentication, so it must not be reachable from the LAN.
    uvicorn.run(app, host="127.0.0.1", port=8001)
