"""Pydantic models for request/response validation."""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


# Auth models
class LoginRequest(BaseModel):
    username: str  # accepts email or username
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    full_name: Optional[str] = None
    role: Optional[str] = "auditor"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


# Inventory models
class InventoryItem(BaseModel):
    id: Optional[int] = None
    sku_id: str
    product_name: Optional[str] = None
    category: Optional[str] = None
    warehouse_id: str
    warehouse_name: Optional[str] = None
    rack_location: Optional[str] = None
    system_quantity: int = 0
    physical_quantity: int = 0
    discrepancy: int = 0
    last_updated: Optional[str] = None
    unit_price: Optional[float] = None


class InventoryUpdateRequest(BaseModel):
    physical_quantity: int
    notes: Optional[str] = None


# Audit models
class AuditCreate(BaseModel):
    warehouse_id: str
    auditor_name: Optional[str] = None
    notes: Optional[str] = None

class AuditRecordCreate(BaseModel):
    sku_id: str
    rack_location: Optional[str] = None
    system_qty: int
    physical_qty: int
    notes: Optional[str] = None

class AuditUpdate(BaseModel):
    status: Optional[str] = None
    progress_pct: Optional[float] = None
    items_audited: Optional[int] = None
    notes: Optional[str] = None


class AuditResponse(BaseModel):
    audit_id: int
    warehouse_id: str
    warehouse_name: Optional[str] = None
    auditor_name: Optional[str] = None
    status: str
    progress_pct: float
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    total_items: int
    items_audited: int
    discrepancies_found: int
    notes: Optional[str] = None


# Discrepancy models
class DiscrepancyCreate(BaseModel):
    audit_id: Optional[int] = None
    sku_id: str
    warehouse_id: str
    discrepancy_type: str
    severity: str = "medium"
    system_qty: int
    physical_qty: int
    notes: Optional[str] = None
    evidence_url: Optional[str] = None


class DiscrepancyResponse(BaseModel):
    id: int
    audit_id: Optional[int] = None
    sku_id: str
    product_name: Optional[str] = None
    warehouse_id: str
    warehouse_name: Optional[str] = None
    discrepancy_type: str
    severity: str
    system_qty: int
    physical_qty: int
    variance: int
    value_impact: Optional[float] = None
    notes: Optional[str] = None
    resolved: bool = False
    created_at: str


# Chat models
class ChatRequest(BaseModel):
    message: str
    session_id: str
    history: Optional[List[Dict[str, str]]] = None


class ChatResponse(BaseModel):
    response: str
    sql_used: Optional[str] = None
    data: Optional[List[Dict[str, Any]]] = None
    suggestions: Optional[List[str]] = None
    in_context: bool = True


class FeedbackRequest(BaseModel):
    message_id: str
    rating: str  # "up" or "down"
    comment: Optional[str] = None


# Dashboard models
class DashboardMetrics(BaseModel):
    total_skus: int
    total_warehouses: int
    active_audits: int
    discrepancy_count: int
    audit_completion_pct: float
    high_risk_alerts: int
    total_inventory_value: float
    critical_discrepancies: int
