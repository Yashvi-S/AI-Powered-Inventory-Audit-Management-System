"""Audit workflow API routes."""
import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from models.schemas import AuditCreate, AuditUpdate, AuditRecordCreate, DiscrepancyCreate
from utils.auth import get_current_user
from services.database import execute_query, execute_write, log_activity
from services.websocket_manager import ws_manager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/audits", tags=["audits"])


@router.get("/")
async def list_audits(
    warehouse_id: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    user=Depends(get_current_user),
):
    sql = """SELECT a.*, w.warehouse_name, w.city
             FROM audits a
             LEFT JOIN warehouses w ON a.warehouse_id = w.warehouse_id
             WHERE 1=1"""
    params = []
    if warehouse_id:
        sql += " AND a.warehouse_id = ?"
        params.append(warehouse_id)
    if status_filter:
        sql += " AND a.status = ?"
        params.append(status_filter)
    sql += " ORDER BY a.start_time DESC, a.created_at DESC LIMIT ?"
    params.append(limit)
    rows = execute_query(sql, tuple(params))
    return {"audits": rows, "total": len(rows)}


@router.get("/{audit_id}")
async def get_audit(audit_id: int, user=Depends(get_current_user)):
    rows = execute_query(
        """SELECT a.*, w.warehouse_name, w.city, w.manager 
           FROM audits a LEFT JOIN warehouses w ON a.warehouse_id = w.warehouse_id 
           WHERE a.audit_id = ?""",
        (audit_id,),
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Audit not found")

    discrepancies = execute_query(
        """SELECT d.*, p.product_name
           FROM discrepancy_logs d
           LEFT JOIN products p ON d.sku_id = p.sku_id
           WHERE d.audit_id = ?
           ORDER BY d.severity DESC, d.created_at DESC""",
        (audit_id,),
    )
    audit = rows[0]
    audit["discrepancies"] = discrepancies
    return audit


@router.post("/")
async def create_audit(req: AuditCreate, user=Depends(get_current_user)):
    """Start a new audit."""
    # Get warehouse info
    wh_rows = execute_query("SELECT * FROM warehouses WHERE warehouse_id = ?", (req.warehouse_id,))
    if not wh_rows:
        raise HTTPException(status_code=404, detail="Warehouse not found")

    # Count inventory items
    item_count = execute_query(
        "SELECT COUNT(*) as cnt FROM inventory WHERE warehouse_id = ?", (req.warehouse_id,)
    )[0]["cnt"]

    auditor_name = req.auditor_name or user.get("full_name") or user.get("sub", "Unknown")
    now = datetime.now().isoformat()

    audit_id = execute_write(
        """INSERT INTO audits (warehouse_id, auditor_id, auditor_name, status, progress_pct, 
           start_time, total_items, items_audited, discrepancies_found, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (req.warehouse_id, user.get("user_id"), auditor_name, "in_progress", 0.0,
         now, item_count, 0, 0, req.notes or ""),
    )

    log_activity("audit_started", req.warehouse_id,
                 f"Audit #{audit_id} started by {auditor_name}", "info")

    await ws_manager.broadcast({
        "type": "audit_started",
        "data": {"audit_id": audit_id, "warehouse_id": req.warehouse_id, "auditor": auditor_name}
    })

    return {"audit_id": audit_id, "status": "in_progress"}


@router.patch("/{audit_id}")
async def update_audit(audit_id: int, req: AuditUpdate, user=Depends(get_current_user)):
    """Update audit status / progress."""
    rows = execute_query("SELECT * FROM audits WHERE audit_id = ?", (audit_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="Audit not found")
    audit = rows[0]

    updates = []
    params = []
    if req.status:
        updates.append("status = ?")
        params.append(req.status)
        if req.status == "completed":
            updates.append("end_time = ?")
            params.append(datetime.now().isoformat())
            updates.append("progress_pct = ?")
            params.append(100.0)
        elif req.status == "paused":
            updates.append("pause_time = ?")
            params.append(datetime.now().isoformat())
    if req.progress_pct is not None:
        updates.append("progress_pct = ?")
        params.append(req.progress_pct)
    if req.items_audited is not None:
        updates.append("items_audited = ?")
        params.append(req.items_audited)
    if req.notes is not None:
        updates.append("notes = ?")
        params.append(req.notes)

    if not updates:
        return {"audit_id": audit_id, "updated": False}

    params.append(audit_id)
    execute_write(f"UPDATE audits SET {', '.join(updates)} WHERE audit_id = ?", tuple(params))

    log_activity("audit_update", audit["warehouse_id"],
                 f"Audit #{audit_id} {req.status or 'updated'}", "info")

    await ws_manager.broadcast({
        "type": "audit_update",
        "data": {"audit_id": audit_id, "status": req.status, "progress": req.progress_pct}
    })

    return {"audit_id": audit_id, "updated": True}


@router.post("/{audit_id}/discrepancy")
async def add_discrepancy(audit_id: int, req: DiscrepancyCreate, user=Depends(get_current_user)):
    """Log a discrepancy under this audit."""
    audit_rows = execute_query("SELECT * FROM audits WHERE audit_id = ?", (audit_id,))
    if not audit_rows:
        raise HTTPException(status_code=404, detail="Audit not found")

    variance = req.physical_qty - req.system_qty
    prod_rows = execute_query("SELECT unit_price FROM products WHERE sku_id = ?", (req.sku_id,))
    unit_price = prod_rows[0]["unit_price"] if prod_rows else 0
    value_impact = abs(variance) * (unit_price or 0)

    disc_id = execute_write(
        """INSERT INTO discrepancy_logs 
           (audit_id, sku_id, warehouse_id, discrepancy_type, severity, 
            system_qty, physical_qty, variance, value_impact, notes, evidence_url, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (audit_id, req.sku_id, req.warehouse_id, req.discrepancy_type, req.severity,
         req.system_qty, req.physical_qty, variance, value_impact,
         req.notes, req.evidence_url, datetime.now().isoformat()),
    )

    # Update audit discrepancy count
    execute_write(
        "UPDATE audits SET discrepancies_found = discrepancies_found + 1 WHERE audit_id = ?",
        (audit_id,),
    )

    log_activity("discrepancy_found", req.warehouse_id,
                 f"{req.severity.title()} discrepancy logged for SKU {req.sku_id}",
                 "critical" if req.severity == "critical" else "warning")

    await ws_manager.broadcast({
        "type": "discrepancy_logged",
        "data": {
            "id": disc_id,
            "audit_id": audit_id,
            "sku_id": req.sku_id,
            "severity": req.severity,
            "variance": variance,
            "value_impact": value_impact,
        }
    })

    return {"id": disc_id, "variance": variance, "value_impact": value_impact}


@router.get("/discrepancies/list")
async def list_discrepancies(
    severity: Optional[str] = None,
    warehouse_id: Optional[str] = None,
    resolved: Optional[bool] = None,
    limit: int = Query(100, ge=1, le=300),
    user=Depends(get_current_user),
):
    """List discrepancies with filters."""
    sql = """SELECT d.*, p.product_name, p.category, p.unit_price, w.warehouse_name
             FROM discrepancy_logs d
             LEFT JOIN products p ON d.sku_id = p.sku_id
             LEFT JOIN warehouses w ON d.warehouse_id = w.warehouse_id
             WHERE 1=1"""
    params = []
    if severity:
        sql += " AND d.severity = ?"
        params.append(severity)
    if warehouse_id:
        sql += " AND d.warehouse_id = ?"
        params.append(warehouse_id)
    if resolved is not None:
        sql += " AND d.resolved = ?"
        params.append(1 if resolved else 0)
    sql += " ORDER BY d.created_at DESC LIMIT ?"
    params.append(limit)
    rows = execute_query(sql, tuple(params))
    return {"discrepancies": rows, "total": len(rows)}


@router.patch("/discrepancies/{disc_id}/resolve")
async def resolve_discrepancy(disc_id: int, user=Depends(get_current_user)):
    rows = execute_query("SELECT * FROM discrepancy_logs WHERE id = ?", (disc_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="Discrepancy not found")
    execute_write("UPDATE discrepancy_logs SET resolved = 1 WHERE id = ?", (disc_id,))
    log_activity("discrepancy_resolved", rows[0]["warehouse_id"],
                 f"Discrepancy #{disc_id} marked resolved", "info")
    return {"resolved": True}


@router.post("/{audit_id}/record")
async def add_audit_record(audit_id: int, req: AuditRecordCreate, user=Depends(get_current_user)):
    """Add an individual item audit record and update audit progress."""
    audit_rows = execute_query("SELECT * FROM audits WHERE audit_id = ?", (audit_id,))
    if not audit_rows:
        raise HTTPException(status_code=404, detail="Audit not found")
    audit = audit_rows[0]

    if audit["status"] == "completed":
        raise HTTPException(status_code=400, detail="Cannot add records to a completed audit")

    variance = req.physical_qty - req.system_qty
    status = "ok" if variance == 0 else ("over" if variance > 0 else "short")

    # Insert audit record
    record_id = execute_write(
        """INSERT INTO audit_records
           (audit_id, sku_id, warehouse_id, rack_location, system_qty, physical_qty, variance, status, notes, scanned_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (audit_id, req.sku_id, audit["warehouse_id"],
         req.rack_location or "", req.system_qty, req.physical_qty,
         variance, status, req.notes or "", datetime.now().isoformat()),
    )

    # Recompute progress: items_audited = distinct SKUs scanned in this audit
    items_audited = execute_query(
        "SELECT COUNT(DISTINCT sku_id) as cnt FROM audit_records WHERE audit_id = ?", (audit_id,)
    )[0]["cnt"]
    total_items = audit["total_items"] or 1
    progress_pct = min(100.0, round((items_audited / total_items) * 100, 1))

    execute_write(
        "UPDATE audits SET items_audited = ?, progress_pct = ? WHERE audit_id = ?",
        (items_audited, progress_pct, audit_id),
    )

    # If there is a variance, auto-create a discrepancy log
    disc_id = None
    if variance != 0:
        severity = "critical" if abs(variance) > 20 else ("medium" if abs(variance) > 5 else "low")
        disc_type = "missing" if variance < 0 else "excess"
        prod_rows = execute_query("SELECT unit_price FROM products WHERE sku_id = ?", (req.sku_id,))
        unit_price = prod_rows[0]["unit_price"] if prod_rows else 0
        value_impact = abs(variance) * (unit_price or 0)

        disc_id = execute_write(
            """INSERT INTO discrepancy_logs
               (audit_id, sku_id, warehouse_id, discrepancy_type, severity,
                system_qty, physical_qty, variance, value_impact, notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (audit_id, req.sku_id, audit["warehouse_id"], disc_type, severity,
             req.system_qty, req.physical_qty, variance, value_impact,
             req.notes or "", datetime.now().isoformat()),
        )
        execute_write(
            "UPDATE audits SET discrepancies_found = discrepancies_found + 1 WHERE audit_id = ?",
            (audit_id,),
        )
        log_activity("discrepancy_found", audit["warehouse_id"],
                     f"{severity.title()} discrepancy recorded for SKU {req.sku_id} in audit #{audit_id}",
                     "critical" if severity == "critical" else "warning")

    log_activity("audit_record_added", audit["warehouse_id"],
                 f"SKU {req.sku_id} scanned in audit #{audit_id} — {status}", "info")

    await ws_manager.broadcast({
        "type": "audit_record_added",
        "data": {
            "audit_id": audit_id,
            "sku_id": req.sku_id,
            "variance": variance,
            "progress_pct": progress_pct,
            "items_audited": items_audited,
            "discrepancy_id": disc_id,
        }
    })

    return {
        "record_id": record_id,
        "variance": variance,
        "status": status,
        "progress_pct": progress_pct,
        "items_audited": items_audited,
        "discrepancy_created": disc_id is not None,
        "discrepancy_id": disc_id,
    }


@router.get("/{audit_id}/records")
async def list_audit_records(audit_id: int, user=Depends(get_current_user)):
    """List all item records for a given audit."""
    audit_rows = execute_query("SELECT audit_id FROM audits WHERE audit_id = ?", (audit_id,))
    if not audit_rows:
        raise HTTPException(status_code=404, detail="Audit not found")
    rows = execute_query(
        """SELECT r.*, p.product_name, p.category
           FROM audit_records r
           LEFT JOIN products p ON r.sku_id = p.sku_id
           WHERE r.audit_id = ?
           ORDER BY r.scanned_at DESC""",
        (audit_id,),
    )
    return {"records": rows, "total": len(rows)}


@router.get("/{audit_id}/records")
async def update_audit(audit_id: int, req: AuditUpdate, user=Depends(get_current_user)):
    """Update audit status / progress."""
    rows = execute_query("SELECT * FROM audits WHERE audit_id = ?", (audit_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="Audit not found")
    audit = rows[0]

    updates = []
    params = []
    if req.status:
        updates.append("status = ?")
        params.append(req.status)
        if req.status == "completed":
            updates.append("end_time = ?")
            params.append(datetime.now().isoformat())
            updates.append("progress_pct = ?")
            params.append(100.0)
        elif req.status == "paused":
            updates.append("pause_time = ?")
            params.append(datetime.now().isoformat())
    if req.progress_pct is not None:
        updates.append("progress_pct = ?")
        params.append(req.progress_pct)
    if req.items_audited is not None:
        updates.append("items_audited = ?")
        params.append(req.items_audited)
    if req.notes is not None:
        updates.append("notes = ?")
        params.append(req.notes)

    if not updates:
        return {"audit_id": audit_id, "updated": False}

    params.append(audit_id)
    execute_write(f"UPDATE audits SET {', '.join(updates)} WHERE audit_id = ?", tuple(params))

    log_activity("audit_update", audit["warehouse_id"],
                 f"Audit #{audit_id} {req.status or 'updated'}", "info")

    await ws_manager.broadcast({
        "type": "audit_update",
        "data": {"audit_id": audit_id, "status": req.status, "progress": req.progress_pct}
    })

    return {"audit_id": audit_id, "updated": True}


@router.post("/{audit_id}/discrepancy")
async def add_discrepancy(audit_id: int, req: DiscrepancyCreate, user=Depends(get_current_user)):
    """Log a discrepancy under this audit."""
    audit_rows = execute_query("SELECT * FROM audits WHERE audit_id = ?", (audit_id,))
    if not audit_rows:
        raise HTTPException(status_code=404, detail="Audit not found")

    variance = req.physical_qty - req.system_qty
    prod_rows = execute_query("SELECT unit_price FROM products WHERE sku_id = ?", (req.sku_id,))
    unit_price = prod_rows[0]["unit_price"] if prod_rows else 0
    value_impact = abs(variance) * (unit_price or 0)

    disc_id = execute_write(
        """INSERT INTO discrepancy_logs 
           (audit_id, sku_id, warehouse_id, discrepancy_type, severity, 
            system_qty, physical_qty, variance, value_impact, notes, evidence_url, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (audit_id, req.sku_id, req.warehouse_id, req.discrepancy_type, req.severity,
         req.system_qty, req.physical_qty, variance, value_impact,
         req.notes, req.evidence_url, datetime.now().isoformat()),
    )

    # Update audit discrepancy count
    execute_write(
        "UPDATE audits SET discrepancies_found = discrepancies_found + 1 WHERE audit_id = ?",
        (audit_id,),
    )

    log_activity("discrepancy_found", req.warehouse_id,
                 f"{req.severity.title()} discrepancy logged for SKU {req.sku_id}",
                 "critical" if req.severity == "critical" else "warning")

    await ws_manager.broadcast({
        "type": "discrepancy_logged",
        "data": {
            "id": disc_id,
            "audit_id": audit_id,
            "sku_id": req.sku_id,
            "severity": req.severity,
            "variance": variance,
            "value_impact": value_impact,
        }
    })

    return {"id": disc_id, "variance": variance, "value_impact": value_impact}


@router.get("/discrepancies/list")
async def list_discrepancies(
    severity: Optional[str] = None,
    warehouse_id: Optional[str] = None,
    resolved: Optional[bool] = None,
    limit: int = Query(100, ge=1, le=300),
    user=Depends(get_current_user),
):
    """List discrepancies with filters."""
    sql = """SELECT d.*, p.product_name, p.category, p.unit_price, w.warehouse_name
             FROM discrepancy_logs d
             LEFT JOIN products p ON d.sku_id = p.sku_id
             LEFT JOIN warehouses w ON d.warehouse_id = w.warehouse_id
             WHERE 1=1"""
    params = []
    if severity:
        sql += " AND d.severity = ?"
        params.append(severity)
    if warehouse_id:
        sql += " AND d.warehouse_id = ?"
        params.append(warehouse_id)
    if resolved is not None:
        sql += " AND d.resolved = ?"
        params.append(1 if resolved else 0)
    sql += " ORDER BY d.created_at DESC LIMIT ?"
    params.append(limit)
    rows = execute_query(sql, tuple(params))
    return {"discrepancies": rows, "total": len(rows)}


@router.patch("/discrepancies/{disc_id}/resolve")
async def resolve_discrepancy(disc_id: int, user=Depends(get_current_user)):
    rows = execute_query("SELECT * FROM discrepancy_logs WHERE id = ?", (disc_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="Discrepancy not found")
    execute_write("UPDATE discrepancy_logs SET resolved = 1 WHERE id = ?", (disc_id,))
    log_activity("discrepancy_resolved", rows[0]["warehouse_id"],
                 f"Discrepancy #{disc_id} marked resolved", "info")
    return {"resolved": True}
