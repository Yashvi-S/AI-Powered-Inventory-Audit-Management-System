"""Insights agents - summarization, alerts, corrective actions.
Multiple specialized agents run in parallel via asyncio.gather.
"""
import json
import asyncio
import logging
from typing import Dict, List, Any, Optional
from services.llm_client import call_llm, MODELS
from services.database import execute_query

logger = logging.getLogger(__name__)


async def summarizer_agent(question: str, data: List[Dict], sql: str) -> str:
    """Generate a clear natural-language summary of query results."""
    # Truncate data for context
    sample = data[:30] if len(data) > 30 else data
    truncated_note = f"\n(Showing first 30 of {len(data)} rows)" if len(data) > 30 else ""

    system_prompt = """You are an expert warehouse audit analyst.
Given a user's question, the SQL query used, and the result rows, write a clear and actionable summary.

Guidelines:
- Lead with the direct answer in 1-2 sentences.
- Include key numbers and patterns.
- Use bullet points only when listing multiple items (max 5 bullets).
- Highlight any anomalies or things that need attention.
- Keep it concise — under 200 words.
- Use Indian rupee symbol ₹ for monetary values.
- Don't repeat the SQL query.
"""

    user_prompt = f"""User question: {question}

Query results ({len(data)} rows):{truncated_note}
{json.dumps(sample, indent=2, default=str)}

Provide a clear, actionable summary."""

    try:
        response = await call_llm(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            model=MODELS["general"],
            fallback_model=MODELS["fast"],
            temperature=0.4,
            max_tokens=600,
        )
        return response.strip()
    except Exception as e:
        logger.error(f"Summarizer agent failed: {e}")
        return f"Found {len(data)} result(s). Unable to generate AI summary at this time."


async def action_recommender_agent(question: str, data: List[Dict]) -> List[str]:
    """Suggest 2-3 follow-up actions or queries."""
    if not data:
        return []

    sample = data[:10]
    system_prompt = """You are a warehouse audit assistant. Based on the user's recent query and results,
suggest 3 short, specific follow-up actions or questions the user might want next.

Output ONLY a JSON array of strings, max 3 items, each under 80 chars.
Example: ["Show critical discrepancies only", "Generate report for Mumbai_DC_01", "List unresolved items"]"""

    user_prompt = f"""Recent question: {question}
Result sample: {json.dumps(sample, default=str)[:1500]}

Suggest 3 follow-up actions."""

    try:
        response = await call_llm(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            model=MODELS["fast"],
            fallback_model=MODELS["general"],
            temperature=0.5,
            max_tokens=200,
        )
        # Parse JSON array
        import re
        m = re.search(r"\[.*\]", response, re.DOTALL)
        if m:
            arr = json.loads(m.group(0))
            return [s for s in arr if isinstance(s, str)][:3]
        return []
    except Exception as e:
        logger.error(f"Action recommender failed: {e}")
        return []


async def generate_daily_summary() -> Dict[str, Any]:
    """Generate AI-powered daily audit summary."""
    # Gather data
    today_audits = execute_query(
        "SELECT * FROM audits WHERE date(start_time) = date('now') OR status='in_progress' ORDER BY start_time DESC LIMIT 20"
    )
    today_discrepancies = execute_query(
        """SELECT d.*, p.product_name, w.warehouse_name 
           FROM discrepancy_logs d
           LEFT JOIN products p ON d.sku_id = p.sku_id
           LEFT JOIN warehouses w ON d.warehouse_id = w.warehouse_id
           WHERE date(d.created_at) >= date('now', '-1 day')
           ORDER BY d.severity DESC, d.created_at DESC LIMIT 30"""
    )
    high_value = execute_query(
        """SELECT d.*, p.product_name, p.unit_price, w.warehouse_name
           FROM discrepancy_logs d
           LEFT JOIN products p ON d.sku_id = p.sku_id
           LEFT JOIN warehouses w ON d.warehouse_id = w.warehouse_id
           WHERE d.resolved = 0
           ORDER BY d.value_impact DESC LIMIT 10"""
    )

    system_prompt = """You are a senior warehouse operations analyst writing a daily audit summary 
for the management dashboard. Be data-driven, concise, and actionable.

Format your response as JSON:
{
  "headline": "One-line headline of the day",
  "overview": "2-3 sentence overview",
  "key_metrics":[{"label":"Audits in Progress", "value":30},{"label":"New Discrepancies","value":10}],
  "alerts": ["alert 1", "alert 2"],
  "recommendations": ["action 1", "action 2", "action 3"]
}
"""

    user_prompt = f"""Today's audit activity:
- Active/Recent audits: {len(today_audits)}
- Recent discrepancies: {len(today_discrepancies)}

Sample audits: {json.dumps(today_audits[:5], default=str)[:1500]}
Sample discrepancies: {json.dumps(today_discrepancies[:8], default=str)[:1500]}
Top value-impact unresolved: {json.dumps(high_value[:5], default=str)[:1500]}

Generate a daily summary in the specified JSON format."""

    try:
        response = await call_llm(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            model=MODELS["primary"],
            fallback_model=MODELS["general"],
            temperature=0.3,
            max_tokens=1000,
        )
        import re
        m = re.search(r"\{.*\}", response, re.DOTALL)
        if m:
            return json.loads(m.group(0))
        return {"headline": "Summary unavailable", "overview": response, "key_metrics": [], "alerts": [], "recommendations": []}
    except Exception as e:
        logger.error(f"Daily summary failed: {e}")
        return {
            "headline": "Daily Audit Summary",
            "overview": f"System has {len(today_audits)} active audits and {len(today_discrepancies)} recent discrepancies.",
            "key_metrics":[{"label":"Audits in Progress", "value":{len(today_audits)}},{"label":"New Discrepancies","value":{len(today_discrepancies)}}],
            "alerts": [],
            "recommendations": ["Review high-value missing items", "Complete pending audits"],
        }


async def analyze_problematic_skus() -> List[Dict]:
    """Identify SKUs with recurring discrepancies."""
    rows = execute_query("""
        SELECT d.sku_id, p.product_name, p.category, p.unit_price,
               COUNT(*) as total_discrepancies,
               SUM(ABS(d.variance)) as total_variance,
               SUM(d.value_impact) as total_value_impact,
               MAX(d.severity) as max_severity,
               (SELECT COUNT(*) FROM discrepancy_logs d2 WHERE d2.sku_id=d.sku_id and d2.severity='critical') as critical_count
        FROM discrepancy_logs d
        LEFT JOIN products p ON d.sku_id = p.sku_id
        GROUP BY d.sku_id
        HAVING total_discrepancies >= 2
        ORDER BY total_discrepancies DESC, total_value_impact DESC
        LIMIT 15
    """)
    return rows


async def predict_shrinkage_risk() -> Dict[str, Any]:
    """Use LLM reasoning to predict shrinkage risk per warehouse."""
    warehouse_stats = execute_query("""
        SELECT w.warehouse_id, w.warehouse_name, w.city,
               COUNT(DISTINCT i.sku_id) as sku_count,
               SUM(CASE WHEN i.discrepancy < 0 THEN ABS(i.discrepancy) ELSE 0 END) as units_missing,
               SUM(CASE WHEN i.discrepancy > 0 THEN i.discrepancy ELSE 0 END) as units_excess,
               COUNT(DISTINCT CASE WHEN i.discrepancy != 0 THEN i.sku_id END) as skus_with_variance,
               SUM(i.system_quantity * p.unit_price) as total_value
        FROM warehouses w
        LEFT JOIN inventory i ON w.warehouse_id = i.warehouse_id
        LEFT JOIN products p ON i.sku_id = p.sku_id
        GROUP BY w.warehouse_id
    """)

    system_prompt = """You are a risk analyst for warehouse operations. Analyze warehouse statistics 
and produce a JSON risk assessment.

Output format:
{
  "overall_risk": "low|medium|high",
  "warehouses": [
    {"warehouse_id": "...", "warehouse_name": "...", "risk_level": "low|medium|high", "risk_score": 0-100, "reason": "..."}
  ],
  "summary": "Overall analysis in 2-3 sentences"
}"""

    user_prompt = f"Warehouse statistics:\n{json.dumps(warehouse_stats, default=str)}\n\nAnalyze shrinkage risk."

    try:
        response = await call_llm(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            model=MODELS["reasoning"],
            fallback_model=MODELS["primary"],
            temperature=0.2,
            max_tokens=1000,
        )
        import re
        m = re.search(r"\{.*\}", response, re.DOTALL)
        if m:
            return json.loads(m.group(0))
        return {"overall_risk": "medium", "warehouses": [], "summary": response[:300]}
    except Exception as e:
        logger.error(f"Shrinkage prediction failed: {e}")
        # Heuristic fallback
        warehouses_out = []
        for w in warehouse_stats:
            missing = w.get("units_missing", 0) or 0
            sku_var = w.get("skus_with_variance", 0) or 0
            score = min(100, int(missing / 10 + sku_var * 2))
            level = "high" if score > 60 else "medium" if score > 30 else "low"
            warehouses_out.append({
                "warehouse_id": w["warehouse_id"],
                "warehouse_name": w["warehouse_name"],
                "risk_level": level,
                "risk_score": score,
                "reason": f"{missing} units missing across {sku_var} SKUs",
            })
        return {"overall_risk": "medium", "warehouses": warehouses_out, "summary": "Heuristic risk assessment."}


async def run_chat_pipeline(
    question: str,
    sql_result: Dict,
    data: List[Dict],
) -> Dict[str, Any]:
    """Run summarizer and action recommender in parallel."""
    summary_task = summarizer_agent(question, data, sql_result.get("sql", ""))
    actions_task = action_recommender_agent(question, data)

    summary, suggestions = await asyncio.gather(summary_task, actions_task)

    return {
        "summary": summary,
        "suggestions": suggestions,
    }
