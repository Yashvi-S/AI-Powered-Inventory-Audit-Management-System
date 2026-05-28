"""Chat & Insights API - the conversational AI core."""
import logging
import json
import asyncio
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from models.schemas import ChatRequest, ChatResponse, FeedbackRequest
from utils.auth import get_current_user
from services.database import execute_query, execute_write
from services.websocket_manager import ws_manager
from agents.sql_agent import generate_sql, execute_safe_sql, is_in_context
from agents.insights_agent import (
    run_chat_pipeline, generate_daily_summary, 
    analyze_problematic_skus, predict_shrinkage_risk
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, user=Depends(get_current_user)):
    """Main chat endpoint - NL → SQL → results → AI summary."""
    user_id = user.get("user_id")
    session_id = req.session_id
    question = req.message.strip()

    if not question:
        raise HTTPException(status_code=400, detail="Empty message")

    # Store user message
    execute_write(
        "INSERT INTO chat_history (user_id, session_id, role, content) VALUES (?, ?, ?, ?)",
        (user_id, session_id, "user", question),
    )

    # Guardrail: is this in-context?
    if not is_in_context(question):
        out_of_scope_msg = (
            "I'm specialized in warehouse inventory audit operations. "
            "I can answer questions about: inventory levels across warehouses, audit progress, "
            "discrepancies, SKU and category analytics, warehouse performance, and shrinkage trends. "
            "Try asking something like 'Show all critical discrepancies' or 'What is current audit completion?'"
        )
        execute_write(
            "INSERT INTO chat_history (user_id, session_id, role, content) VALUES (?, ?, ?, ?)",
            (user_id, session_id, "assistant", out_of_scope_msg),
        )
        return ChatResponse(response=out_of_scope_msg, in_context=False, suggestions=[
            "Show all discrepancies in Mumbai warehouse",
            "What is the current audit completion percentage?",
            "Generate today's audit summary",
        ])

    # Notify WS: thinking
    await ws_manager.send_personal(
        {"type": "chat_progress", "data": {"stage": "understanding_query", "session_id": session_id}},
        session_id,
    )

    # Load history for context
    history_rows = execute_query(
        "SELECT role, content FROM chat_history WHERE session_id = ? ORDER BY id DESC LIMIT 10",
        (session_id,),
    )
    history = list(reversed([{"role": r["role"], "content": r["content"]} for r in history_rows]))

    # Step 1: Generate SQL
    sql_result = await generate_sql(question, history)
    sql = sql_result.get("sql")

    await ws_manager.send_personal(
        {"type": "chat_progress", "data": {"stage": "querying_database", "session_id": session_id}},
        session_id,
    )

    # Step 2: Execute SQL
    data = []
    error = None
    if sql:
        data, error = execute_safe_sql(sql)

    if error:
        logger.warning(f"SQL error: {error}")

    await ws_manager.send_personal(
        {"type": "chat_progress", "data": {"stage": "generating_insights", "session_id": session_id}},
        session_id,
    )

    # Step 3: Run summarizer + action recommender in parallel
    if sql and not error:
        pipeline_out = await run_chat_pipeline(question, sql_result, data)
        summary = pipeline_out["summary"]
        suggestions = pipeline_out["suggestions"]
    elif error:
        summary = (
            f"I couldn't run that query safely. {error}\n"
            f"Try rephrasing — for example: 'show discrepancies in Mumbai warehouse' "
            f"or 'list audits completed this week'."
        )
        suggestions = ["Show critical discrepancies", "List active audits", "Show inventory by warehouse"]
    else:
        summary = sql_result.get("explanation", "I couldn't translate that into a database query. Could you rephrase?")
        suggestions = ["What is current audit completion?", "Show high-value missing inventory", "List recent discrepancies"]

    # Store assistant message
    execute_write(
        "INSERT INTO chat_history (user_id, session_id, role, content) VALUES (?, ?, ?, ?)",
        (user_id, session_id, "assistant", summary),
    )

    await ws_manager.send_personal(
        {"type": "chat_progress", "data": {"stage": "complete", "session_id": session_id}},
        session_id,
    )

    return ChatResponse(
        response=summary,
        sql_used=sql,
        data=data[:50] if data else None,
        suggestions=suggestions,
        in_context=True,
    )


@router.get("/chat/history")
async def chat_history(session_id: str, user=Depends(get_current_user)):
    """Get chat history for a session."""
    rows = execute_query(
        "SELECT id, role, content, timestamp FROM chat_history WHERE session_id = ? AND user_id = ? ORDER BY id",
        (session_id, user.get("user_id")),
    )
    return {"history": rows}


@router.post("/chat/feedback")
async def submit_feedback(req: FeedbackRequest, user=Depends(get_current_user)):
    execute_write(
        "INSERT INTO feedback (user_id, message_id, rating, comment) VALUES (?, ?, ?, ?)",
        (user.get("user_id"), req.message_id, req.rating, req.comment),
    )
    return {"recorded": True}


@router.get("/insights/daily-summary")
async def daily_summary(user=Depends(get_current_user)):
    """Get AI-generated daily audit summary."""
    summary = await generate_daily_summary()
    return summary


@router.get("/insights/problematic-skus")
async def problematic_skus_insight(user=Depends(get_current_user)):
    """Get SKUs with recurring discrepancies."""
    skus = await analyze_problematic_skus()
    return {"skus": skus}


@router.get("/insights/shrinkage-risk")
async def shrinkage_risk(user=Depends(get_current_user)):
    """Get AI-driven shrinkage risk prediction per warehouse."""
    risk = await predict_shrinkage_risk()
    return risk


@router.get("/insights/alerts")
async def get_alerts(user=Depends(get_current_user)):
    """Get current alerts - high severity unresolved discrepancies."""
    alerts = execute_query("""
        SELECT d.id, d.sku_id, p.product_name, d.warehouse_id, w.warehouse_name,
               d.severity, d.variance, d.value_impact, d.notes, d.created_at,
               d.discrepancy_type
        FROM discrepancy_logs d
        LEFT JOIN products p ON d.sku_id = p.sku_id
        LEFT JOIN warehouses w ON d.warehouse_id = w.warehouse_id
        WHERE d.resolved = 0 AND (d.severity IN ('critical', 'medium') OR d.value_impact > 5000)
        ORDER BY 
          CASE d.severity WHEN 'critical' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
          d.value_impact DESC
        LIMIT 20
    """)
    return {"alerts": alerts}
