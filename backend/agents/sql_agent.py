"""Natural Language to SQL Agent - converts user questions into safe SQL queries."""
import re
import json
import logging
from typing import Dict, List, Tuple, Optional
from services.llm_client import call_llm, MODELS
from services.database import execute_query

logger = logging.getLogger(__name__)

# Schema description for the LLM
SCHEMA_CONTEXT = """
DATABASE SCHEMA (SQLite):

Table: products
  - sku_id (TEXT, PK): SKU identifier like 'ELE-000001'
  - product_name (TEXT)
  - category (TEXT): electronics, home_appliances, furniture_decor, sports_leisure, 
                     health_beauty, toys, baby_kids, fashion_bags, watches_gifts, 
                     computers_accessories, books_general, auto_accessories, 
                     kitchen_dining, construction_tools, musical_instruments, 
                     office_supplies, garden_tools, pet_supplies
  - unit_price (REAL)
  - description (TEXT)

Table: warehouses
  - warehouse_id (TEXT, PK): like 'MUM_DC_01', 'PUN_FC_02', 'BLR_HUB_01', 'DEL_NCR_WH_01', 'HYD_DC_03', 'CHE_FC_04'
  - warehouse_name (TEXT): Mumbai_DC_01, Pune_FC_02, Bengaluru_Hub_01, Delhi_NCR_WH_01, Hyderabad_DC_03, Chennai_FC_04
  - city, state, capacity, manager

Table: inventory
  - id (INTEGER, PK)
  - sku_id (TEXT, FK to products)
  - warehouse_id (TEXT, FK to warehouses)
  - rack_location (TEXT)
  - system_quantity (INTEGER)
  - physical_quantity (INTEGER)
  - discrepancy (INTEGER): physical_quantity - system_quantity (negative=missing, positive=excess)
  - last_updated (TEXT)

Table: inventory_movements
  - id (INTEGER, PK)
  - sku_id (TEXT, FK)
  - warehouse_id (TEXT, FK)
  - movement_type (TEXT): inbound, outbound, transfer, return
  - quantity (INTEGER)
  - timestamp (TEXT)
  - notes (TEXT)

Table: audits
  - audit_id (INTEGER, PK)
  - warehouse_id (TEXT, FK)
  - auditor_name (TEXT)
  - status (TEXT): pending, in_progress, paused, completed
  - progress_pct (REAL)
  - start_time, end_time (TEXT)
  - total_items, items_audited, discrepancies_found (INTEGER)
  - notes (TEXT)

Table: discrepancy_logs
  - id (INTEGER, PK)
  - audit_id (INTEGER, FK)
  - sku_id (TEXT, FK)
  - warehouse_id (TEXT, FK)
  - discrepancy_type (TEXT): missing_inventory, damaged_goods, wrong_rack_placement, duplicate_sku_scan, unrecorded_movement
  - severity (TEXT): low, medium, critical
  - system_qty, physical_qty, variance (INTEGER)
  - value_impact (REAL)
  - notes (TEXT)
  - resolved (BOOLEAN: 0 or 1)
  - created_at (TEXT)

CRITICAL RULES:
1. Only generate SELECT queries — never INSERT, UPDATE, DELETE, DROP, ALTER, or any data modification.
2. Always JOIN with products to get product_name when displaying SKUs.
3. Always JOIN with warehouses to get warehouse_name when grouping by warehouse.
4. Use LIMIT to keep results manageable (default LIMIT 50 unless user asks for "all" or aggregations).
5. Use proper SQLite syntax (date functions: date(), datetime(), strftime).
6. Negative discrepancy means missing stock; positive means excess stock.
"""


def is_safe_sql(sql: str) -> Tuple[bool, str]:
    """Validate that SQL is read-only and safe."""
    sql_lower = sql.lower().strip()
    # Strip comments
    sql_lower = re.sub(r"--.*?(\n|$)", " ", sql_lower)
    sql_lower = re.sub(r"/\*.*?\*/", " ", sql_lower, flags=re.DOTALL)

    forbidden = ["insert", "update", "delete", "drop", "alter", "create", "truncate",
                 "replace", "attach", "detach", "pragma", "vacuum", ";"]
    for word in forbidden:
        # match as whole word
        if re.search(rf"\b{word}\b", sql_lower):
            if word == ";" and sql_lower.count(";") <= 1 and sql_lower.rstrip(";").count(";") == 0:
                continue
            return False, f"Forbidden keyword detected: {word}"

    if not sql_lower.startswith("select") and not sql_lower.startswith("with"):
        return False, "Only SELECT queries are allowed"

    return True, "OK"


def is_in_context(question: str) -> bool:
    """Quick keyword check for whether question relates to inventory audit domain."""
    question_lower = question.lower()
    # Always allow short conversational acknowledgments
    if question_lower.strip() in ["hi", "hello", "hey", "thanks", "thank you", "ok", "okay"]:
        return True

    domain_keywords = [
        "inventory", "sku", "stock", "warehouse", "audit", "discrepancy", "discrepancies",
        "rack", "shelf", "product", "category", "movement", "variance", "shrinkage",
        "missing", "damaged", "auditor", "physical", "system", "quantity", "summary",
        "report", "mumbai", "pune", "bengaluru", "bangalore", "delhi", "hyderabad", "chennai",
        "dc_01", "fc_02", "hub_01", "wh_01", "today", "alert", "risk", "critical",
        "electronics", "appliances", "fashion", "toys", "kitchen", "garden",
        "value", "price", "quantity", "count", "how many", "which", "what", "list", "show",
        "kpi", "completion", "progress", "trend",
    ]
    return any(kw in question_lower for kw in domain_keywords)


async def generate_sql(question: str, conversation_history: Optional[List[Dict]] = None) -> Dict:
    """Convert natural language to SQL."""
    history_context = ""
    if conversation_history:
        recent = conversation_history[-4:]
        history_context = "\nRecent conversation:\n" + "\n".join(
            [f"{m['role']}: {m['content'][:200]}" for m in recent]
        )

    system_prompt = f"""You are an expert SQL analyst for an inventory audit system.
Convert the user's natural language question into a single SQLite SELECT query.

{SCHEMA_CONTEXT}

OUTPUT FORMAT — respond with ONLY a JSON object, no other text:
{{
  "sql": "SELECT ... FROM ...",
  "explanation": "Brief description of what this query does",
  "intent": "query_type (e.g. discrepancy_lookup, audit_status, inventory_count)"
}}

If the question is ambiguous, make a reasonable assumption and proceed.
If the question cannot be mapped to SQL, set sql to null and explain in 'explanation'.
"""

    user_prompt = f"{history_context}\n\nUser question: {question}"

    try:
        response = await call_llm(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            model=MODELS["primary"],
            fallback_model=MODELS["fast"],
            temperature=0.1,
            max_tokens=800,
        )

        # Extract JSON from response (handle markdown code blocks)
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", response, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # Find first { to last }
            start = response.find("{")
            end = response.rfind("}")
            if start >= 0 and end > start:
                json_str = response[start:end + 1]
            else:
                json_str = response

        parsed = json.loads(json_str)
        return parsed
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse SQL agent JSON: {e}, raw: {response[:300]}")
        return {"sql": None, "explanation": "Could not parse query", "intent": "unknown"}
    except Exception as e:
        logger.error(f"SQL generation failed: {e}")
        return {"sql": None, "explanation": f"Error: {str(e)[:200]}", "intent": "error"}


def execute_safe_sql(sql: str) -> Tuple[List[Dict], Optional[str]]:
    """Execute SQL with safety validation."""
    safe, msg = is_safe_sql(sql)
    if not safe:
        return [], f"Unsafe query blocked: {msg}"
    try:
        rows = execute_query(sql)
        # cap results
        if len(rows) > 200:
            rows = rows[:200]
        return rows, None
    except Exception as e:
        logger.error(f"SQL execution failed: {e}")
        return [], f"Query execution error: {str(e)[:200]}"
