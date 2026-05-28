"""Dashboard metrics and analytics API."""
import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from utils.auth import get_current_user
from services.database import execute_query

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/metrics")
async def dashboard_metrics(user=Depends(get_current_user)):
    """Top-level KPI metrics for the dashboard."""
    total_skus = execute_query("SELECT COUNT(DISTINCT sku_id) as cnt FROM products")[0]["cnt"]
    total_warehouses = execute_query("SELECT COUNT(*) as cnt FROM warehouses")[0]["cnt"]
    active_audits = execute_query("SELECT COUNT(*) as cnt FROM audits WHERE status IN ('in_progress', 'paused')")[0]["cnt"]
    discrepancy_count = execute_query("SELECT COUNT(*) as cnt FROM discrepancy_logs WHERE resolved = 0")[0]["cnt"]
    critical = execute_query("SELECT COUNT(*) as cnt FROM discrepancy_logs WHERE severity = 'critical' AND resolved = 0")[0]["cnt"]

    # Audit completion %
    audit_stats = execute_query("""
        SELECT AVG(progress_pct) as avg_pct, COUNT(*) as total
        FROM audits WHERE status IN ('in_progress', 'paused', 'completed')
    """)[0]
    audit_completion_pct = round(audit_stats["avg_pct"] or 0, 1)

    # High-risk alerts: critical + unresolved + high value
    high_risk = execute_query(
        "SELECT COUNT(*) as cnt FROM discrepancy_logs WHERE resolved = 0 AND (severity = 'critical' OR value_impact > 10000)"
    )[0]["cnt"]

    # Total inventory value
    value_row = execute_query("""
        SELECT SUM(i.system_quantity * p.unit_price) as total_value
        FROM inventory i LEFT JOIN products p ON i.sku_id = p.sku_id
    """)[0]
    total_value = round(value_row["total_value"] or 0, 2)

    return {
        "total_skus": total_skus,
        "total_warehouses": total_warehouses,
        "active_audits": active_audits,
        "discrepancy_count": discrepancy_count,
        "audit_completion_pct": audit_completion_pct,
        "high_risk_alerts": high_risk,
        "total_inventory_value": total_value,
        "critical_discrepancies": critical,
    }


@router.get("/charts/discrepancy-trend")
async def discrepancy_trend(user=Depends(get_current_user)):
    """Discrepancy trend over last 30 days."""
    rows = execute_query("""
        SELECT date(created_at) as day,
               COUNT(*) as total,
               SUM(CASE WHEN severity = 'critical' THEN 1 ELSE 0 END) as critical,
               SUM(CASE WHEN severity = 'medium' THEN 1 ELSE 0 END) as medium,
               SUM(CASE WHEN severity = 'low' THEN 1 ELSE 0 END) as low
        FROM discrepancy_logs
        WHERE date(created_at) >= date('now', '-30 days')
        GROUP BY date(created_at)
        ORDER BY day
    """)
    return {"trend": rows}


@router.get("/charts/warehouse-variance")
async def warehouse_variance(user=Depends(get_current_user)):
    """Variance by warehouse."""
    rows = execute_query("""
        SELECT w.warehouse_id, w.warehouse_name, w.city,
               COALESCE(SUM(ABS(i.discrepancy)), 0) as total_variance,
               COUNT(CASE WHEN i.discrepancy != 0 THEN 1 END) as items_with_variance,
               COUNT(DISTINCT i.sku_id) as total_skus
        FROM warehouses w
        LEFT JOIN inventory i ON w.warehouse_id = i.warehouse_id
        GROUP BY w.warehouse_id
        ORDER BY total_variance DESC
    """)
    return {"warehouses": rows}


@router.get("/charts/audit-progress")
async def audit_progress_chart(user=Depends(get_current_user)):
    """Audit status breakdown."""
    rows = execute_query("""
        SELECT status, COUNT(*) as count, AVG(progress_pct) as avg_progress
        FROM audits GROUP BY status
    """)
    return {"audit_status": rows}


@router.get("/charts/problematic-skus")
async def problematic_skus(user=Depends(get_current_user)):
    """Top SKUs by repeated discrepancies."""
    rows = execute_query("""
        SELECT d.sku_id, p.product_name, p.category,
               COUNT(*) as occurrence_count,
               SUM(ABS(d.variance)) as total_variance,
               ROUND(SUM(d.value_impact), 2) as total_value_impact
        FROM discrepancy_logs d
        LEFT JOIN products p ON d.sku_id = p.sku_id
        GROUP BY d.sku_id
        ORDER BY occurrence_count DESC, total_value_impact DESC
        LIMIT 10
    """)
    return {"problematic_skus": rows}


@router.get("/charts/category-distribution")
async def category_distribution(user=Depends(get_current_user)):
    """Inventory distribution by category."""
    rows = execute_query("""
        SELECT p.category, COUNT(DISTINCT p.sku_id) as sku_count,
               COALESCE(SUM(i.system_quantity), 0) as total_units,
               COUNT(CASE WHEN i.discrepancy != 0 THEN 1 END) as discrepancy_count
        FROM products p
        LEFT JOIN inventory i ON p.sku_id = i.sku_id
        GROUP BY p.category
        ORDER BY total_units DESC
    """)
    return {"categories": rows}


@router.get("/activity-feed")
async def activity_feed(limit: int = 30, user=Depends(get_current_user)):
    """Recent activity feed."""
    rows = execute_query(
        """SELECT a.*, w.warehouse_name FROM activity_feed a
           LEFT JOIN warehouses w ON a.warehouse_id = w.warehouse_id
           ORDER BY a.timestamp DESC LIMIT ?""",
        (limit,),
    )
    return {"activity": rows}
