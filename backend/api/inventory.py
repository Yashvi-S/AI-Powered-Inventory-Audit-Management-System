"""Inventory management API routes."""
import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from models.schemas import InventoryItem, InventoryUpdateRequest
from utils.auth import get_current_user
from services.database import execute_query, execute_write, log_activity
from services.websocket_manager import ws_manager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/inventory", tags=["inventory"])


@router.get("/")
async def list_inventory(
    warehouse_id: Optional[str] = None,
    category: Optional[str] = None,
    has_discrepancy: Optional[bool] = None,
    search: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user=Depends(get_current_user),
):
    """List inventory items with filters."""
    sql = """
    SELECT i.id, i.sku_id, p.product_name, p.category, p.unit_price,
           i.warehouse_id, w.warehouse_name, i.rack_location,
           i.system_quantity, i.physical_quantity, i.discrepancy, i.last_updated
    FROM inventory i
    LEFT JOIN products p ON i.sku_id = p.sku_id
    LEFT JOIN warehouses w ON i.warehouse_id = w.warehouse_id
    WHERE 1=1
    """
    params = []
    if warehouse_id:
        sql += " AND i.warehouse_id = ?"
        params.append(warehouse_id)
    if category:
        sql += " AND p.category = ?"
        params.append(category)
    if has_discrepancy is not None:
        if has_discrepancy:
            sql += " AND i.discrepancy != 0"
        else:
            sql += " AND i.discrepancy = 0"
    if search:
        sql += " AND (i.sku_id LIKE ? OR p.product_name LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])

    sql += " ORDER BY ABS(i.discrepancy) DESC, i.last_updated DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    rows = execute_query(sql, tuple(params))

    # Get total count
    count_sql = """SELECT COUNT(*) as total FROM inventory i 
                   LEFT JOIN products p ON i.sku_id = p.sku_id WHERE 1=1"""
    count_params = []
    if warehouse_id:
        count_sql += " AND i.warehouse_id = ?"
        count_params.append(warehouse_id)
    if category:
        count_sql += " AND p.category = ?"
        count_params.append(category)
    if has_discrepancy is not None:
        count_sql += " AND i.discrepancy != 0" if has_discrepancy else " AND i.discrepancy = 0"
    if search:
        count_sql += " AND (i.sku_id LIKE ? OR p.product_name LIKE ?)"
        count_params.extend([f"%{search}%", f"%{search}%"])
    total = execute_query(count_sql, tuple(count_params))[0]["total"]

    return {"items": rows, "total": total, "limit": limit, "offset": offset}


@router.get("/warehouses")
async def list_warehouses(user=Depends(get_current_user)):
    """Get all warehouses with stats."""
    rows = execute_query("""
        SELECT w.*, 
               COUNT(DISTINCT i.sku_id) as sku_count,
               SUM(i.system_quantity) as total_units,
               COUNT(CASE WHEN i.discrepancy != 0 THEN 1 END) as discrepancy_count
        FROM warehouses w
        LEFT JOIN inventory i ON w.warehouse_id = i.warehouse_id
        GROUP BY w.warehouse_id
        ORDER BY w.warehouse_name
    """)
    return {"warehouses": rows}


@router.get("/categories")
async def list_categories(user=Depends(get_current_user)):
    rows = execute_query("SELECT DISTINCT category FROM products WHERE category IS NOT NULL ORDER BY category")
    return {"categories": [r["category"] for r in rows]}


@router.put("/{item_id}")
async def update_inventory(
    item_id: int,
    req: InventoryUpdateRequest,
    user=Depends(get_current_user),
):
    """Update physical quantity from audit. Auto-creates discrepancy log if needed."""
    rows = execute_query(
        """SELECT i.*, p.product_name, p.unit_price FROM inventory i 
           LEFT JOIN products p ON i.sku_id = p.sku_id WHERE i.id = ?""",
        (item_id,),
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Inventory item not found")
    item = rows[0]

    new_phys = req.physical_quantity
    new_disc = new_phys - item["system_quantity"]

    execute_write(
        "UPDATE inventory SET physical_quantity = ?, discrepancy = ?, last_updated = ? WHERE id = ?",
        (new_phys, new_disc, datetime.now().isoformat(), item_id),
    )

    # If discrepancy, log it
    if new_disc != 0:
        severity = "critical" if abs(new_disc) > 20 else ("medium" if abs(new_disc) > 5 else "low")
        disc_type = "missing_inventory" if new_disc < 0 else "unrecorded_movement"
        unit_price = item.get("unit_price") or 0
        execute_write(
            """INSERT INTO discrepancy_logs 
               (sku_id, warehouse_id, discrepancy_type, severity, system_qty, physical_qty, 
                variance, value_impact, notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (item["sku_id"], item["warehouse_id"], disc_type, severity,
             item["system_quantity"], new_phys, new_disc,
             abs(new_disc) * unit_price, req.notes or "Recorded via inventory update",
             datetime.now().isoformat()),
        )

    log_activity("inventory_update", item["warehouse_id"],
                 f"SKU {item['sku_id']} updated: {item['system_quantity']} → {new_phys}",
                 "warning" if new_disc != 0 else "info")

    # Broadcast WS update
    await ws_manager.broadcast({
        "type": "inventory_update",
        "data": {
            "sku_id": item["sku_id"],
            "warehouse_id": item["warehouse_id"],
            "new_quantity": new_phys,
            "discrepancy": new_disc,
            "timestamp": datetime.now().isoformat(),
        }
    })

    return {"success": True, "discrepancy": new_disc}


@router.get("/movements")
async def list_movements(
    sku_id: Optional[str] = None,
    warehouse_id: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    user=Depends(get_current_user),
):
    """List inventory movements."""
    sql = """SELECT m.*, p.product_name, w.warehouse_name
             FROM inventory_movements m
             LEFT JOIN products p ON m.sku_id = p.sku_id
             LEFT JOIN warehouses w ON m.warehouse_id = w.warehouse_id
             WHERE 1=1"""
    params = []
    if sku_id:
        sql += " AND m.sku_id = ?"
        params.append(sku_id)
    if warehouse_id:
        sql += " AND m.warehouse_id = ?"
        params.append(warehouse_id)
    sql += " ORDER BY m.timestamp DESC LIMIT ?"
    params.append(limit)
    rows = execute_query(sql, tuple(params))
    return {"movements": rows}
