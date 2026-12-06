"""
NutriAgent AI - Main Flask Application
IBM Granite-powered Nutrition Intelligence Platform
With full 9-layer Guardrail System
"""

import os
import sys
import json
import logging
from datetime import datetime

from flask import Flask, request, jsonify, g
from flask_cors import CORS

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment
from dotenv import load_dotenv
load_dotenv(".env")
load_dotenv("config.env")

# Initialize Flask
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "nutriagent-secret-2024")
CORS(app)

# ── Lazy singletons ────────────────────────────────────────────────────────────
_orchestrator = None
_guardrails   = None


def get_orchestrator():
    global _orchestrator
    if _orchestrator is None:
        from agents.orchestrator import NutritionAgentOrchestrator
        _orchestrator = NutritionAgentOrchestrator()
    return _orchestrator


def get_guardrails():
    global _guardrails
    if _guardrails is None:
        from guardrails.engine import get_engine
        _guardrails = get_engine()
    return _guardrails


# ============================================================
# GUARDRAIL MIDDLEWARE
# ============================================================

@app.before_request
def apply_request_guardrails():
    """
    Global before-request hook:
      1. Rate limiting (Operational Guardrail)
      2. Header injection sanitisation (Security Guardrail)
      3. Request logging for audit
    """
    grd = get_guardrails()
    user_id = request.headers.get("X-User-ID", "anonymous")
    g.user_id = user_id
    g.request_start = datetime.utcnow().isoformat()

    # 1. Rate limit
    allowed, err = grd.check_rate_limit(user_id)
    if not allowed:
        logger.warning(f"[Middleware] Rate limit hit for {user_id}")
        return jsonify({
            "error": "Rate limit exceeded",
            "detail": err,
            "retry_after": "60 seconds"
        }), 429

    # 2. Sanitise User-ID header
    safe_uid = grd.security.sanitize_header_value(user_id)
    g.user_id = safe_uid


@app.after_request
def apply_response_guardrails(response):
    """
    Global after-request hook:
      1. Inject security headers
      2. Add audit / request-id headers
    """
    response.headers["X-Content-Type-Options"]    = "nosniff"
    response.headers["X-Frame-Options"]           = "DENY"
    response.headers["X-XSS-Protection"]          = "1; mode=block"
    response.headers["Referrer-Policy"]           = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"]   = "default-src 'self'; script-src 'self' 'unsafe-inline' cdn.jsdelivr.net; style-src 'self' 'unsafe-inline'"
    response.headers["X-NutriAgent-Guardrails"]   = "active"
    return response


def _extract_user_id(data: dict) -> str:
    return data.get("user_id") or getattr(g, "user_id", "anonymous")


# ============================================================
# HELPER: GUARDED JSON RESPONSE
# ============================================================

def guarded_response(data: any, agent: str = "system", input_summary: str = "", output_summary: str = "") -> dict:
    """Scrub sensitive fields and log decision before returning data."""
    grd = get_guardrails()
    scrubbed = grd.scrub_response(data)
    grd.log_decision("api_response", agent, input_summary[:100], output_summary[:100], getattr(g, "user_id", "anon"))
    return scrubbed


# ============================================================
# API ROUTES — with guardrails applied
# ============================================================

@app.route('/api/health', methods=['GET'])
def health_check():
    grd = get_guardrails()
    status = grd.get_status()
    return jsonify({
        "status": "healthy",
        "service": "NutriAgent AI",
        "powered_by": "IBM Granite 4 H Small (ibm/granite-4-h-small)",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
        "agents": ["Nutrition Knowledge Agent", "Diet Recommendation Agent",
                   "Health Advisory Agent", "Food Log & Feedback Agent"],
        "guardrails": status
    })


@app.route('/api/nutrition/food', methods=['GET'])
def get_food_nutrition():
    food_name = request.args.get('food', '')
    if not food_name:
        return jsonify({"error": "Food name required"}), 400

    grd = get_guardrails()

    # Input guardrail
    inp = grd.input.validate_food_name(food_name)
    if inp.blocked:
        return jsonify({"error": "Invalid input", "violations": inp.violations}), 400
    safe_food = inp.sanitized_input or food_name

    orchestrator = get_orchestrator()
    result = orchestrator.nutrition_agent.get_food_nutrition(safe_food)

    # Data guardrail: scrub before returning
    result = guarded_response(result, agent="nutrition_knowledge_agent",
                              input_summary=f"food:{safe_food}", output_summary=str(result)[:80])
    return jsonify({"success": True, "data": result, "guardrails_applied": inp.warnings})


@app.route('/api/nutrition/search', methods=['POST'])
def search_nutrition():
    data = request.get_json() or {}
    query = data.get('query', '')
    if not query:
        return jsonify({"error": "Query required"}), 400

    grd = get_guardrails()

    # Input guardrail
    inp = grd.validate_input(query, context="query")
    if inp.blocked:
        return jsonify({"error": "Input blocked by guardrail", "violations": inp.violations}), 400

    orchestrator = get_orchestrator()
    raw = orchestrator.nutrition_agent.search_nutrition_rag(inp.sanitized_input or query)

    # Output guardrail
    out = grd.validate_output(str(raw))
    result = guarded_response(out.response, agent="nutrition_knowledge_agent",
                              input_summary=query[:80], output_summary=str(out.response)[:80])
    return jsonify({"success": True, "result": result,
                    "guardrail_warnings": out.warnings, "output_modified": out.modified})


@app.route('/api/nutrition/compare', methods=['POST'])
def compare_foods():
    data = request.get_json() or {}
    foods = data.get('foods', [])
    if not foods:
        return jsonify({"error": "Foods list required"}), 400

    grd = get_guardrails()

    # Input guardrail: validate each food name
    safe_foods = []
    for food in foods[:10]:  # max 10 foods
        inp = grd.input.validate_food_name(str(food))
        if inp.blocked:
            return jsonify({"error": f"Invalid food name: {food}", "violations": inp.violations}), 400
        safe_foods.append(inp.sanitized_input or food)

    orchestrator = get_orchestrator()
    result = orchestrator.nutrition_agent.get_nutrient_comparison(safe_foods)
    result = guarded_response(result, agent="nutrition_knowledge_agent",
                              input_summary=str(safe_foods), output_summary="food comparison")
    return jsonify({"success": True, "data": result})


@app.route('/api/nutrition/requirements', methods=['POST'])
def calculate_requirements():
    raw_profile = request.get_json() or {}
    if not raw_profile:
        return jsonify({"error": "User profile required"}), 400

    grd = get_guardrails()

    # Input guardrail: profile validation + schema check
    prof_check = grd.input.validate_user_profile(raw_profile)
    if prof_check.blocked:
        return jsonify({"error": "Profile validation failed", "violations": prof_check.violations}), 400
    safe_profile = prof_check.sanitized_input or raw_profile

    # Data guardrail: GDPR check
    gdpr = grd.ethics.check_gdpr_compliance(safe_profile, purpose="nutrition_requirements")
    if not gdpr.is_compliant:
        return jsonify({"error": "GDPR compliance issue", "violations": gdpr.violations}), 400

    orchestrator = get_orchestrator()
    result = orchestrator.nutrition_agent.calculate_daily_requirements(safe_profile)
    result = guarded_response(result, agent="nutrition_knowledge_agent",
                              input_summary="calculate_requirements", output_summary=str(result)[:80])
    return jsonify({"success": True, "data": result, "profile_warnings": prof_check.warnings})


@app.route('/api/diet/plan', methods=['POST'])
def create_diet_plan():
    raw_profile = request.get_json() or {}
    if not raw_profile:
        return jsonify({"error": "User profile required"}), 400

    grd = get_guardrails()

    # Input guardrail
    prof_check = grd.input.validate_user_profile(raw_profile)
    if prof_check.blocked:
        return jsonify({"error": "Profile validation failed", "violations": prof_check.violations}), 400
    safe_profile = prof_check.sanitized_input or raw_profile

    # HITL: check if the plan involves high-risk conditions
    action_ctx = "diet_plan_" + "_".join(safe_profile.get("health_conditions", []))
    hitl = grd.hitl.assess(action_ctx, safe_profile, _extract_user_id(raw_profile))
    if hitl.requires_approval:
        return jsonify({
            "success": False,
            "pending_approval": True,
            "request_id": hitl.request_id,
            "message": hitl.message,
            "risk_level": hitl.risk_level
        }), 202

    # Operational: LLM rate limit
    llm_ok = grd.ops.check_llm_rate_limit(_extract_user_id(raw_profile))
    if not llm_ok.allowed:
        return jsonify({"error": "LLM rate limit exceeded", "violations": llm_ok.violations}), 429

    orchestrator = get_orchestrator()
    result = orchestrator.diet_agent.create_meal_plan(safe_profile)

    # Output guardrail
    plan_text = result.get("ai_personalization", "")
    if plan_text:
        out = grd.validate_output(plan_text, context="diet_plan")
        result["ai_personalization"] = out.response

    # Fairness check on calorie target
    fair = grd.ethics.validate_fairness(result, safe_profile)
    if not fair.is_compliant:
        return jsonify({"error": "Fairness violation", "violations": fair.violations}), 400

    result = guarded_response(result, agent="diet_recommendation_agent",
                              input_summary="create_meal_plan", output_summary=str(result)[:80])
    return jsonify({"success": True, "data": result,
                    "hitl_disclaimer": hitl.message if hitl.message else None})


@app.route('/api/diet/suggestions', methods=['POST'])
def get_meal_suggestions():
    data = request.get_json() or {}
    meal_type   = data.get('meal_type', 'lunch')
    goal        = data.get('goal', 'healthy eating')
    ingredients = data.get('ingredients', [])

    grd = get_guardrails()

    # Input guardrail on goal text
    inp = grd.validate_input(goal, context="query")
    if inp.blocked:
        return jsonify({"error": "Input blocked", "violations": inp.violations}), 400

    orchestrator = get_orchestrator()
    raw = orchestrator.diet_agent.get_quick_meal_suggestions(
        meal_type, inp.sanitized_input or goal, ingredients[:20]
    )

    out = grd.validate_output(str(raw))
    result = guarded_response(out.response, agent="diet_recommendation_agent",
                              input_summary=goal[:60], output_summary=str(out.response)[:80])
    return jsonify({"success": True, "result": result})


@app.route('/api/health/advisory', methods=['POST'])
def get_health_advisory():
    raw_profile = request.get_json() or {}
    if not raw_profile:
        return jsonify({"error": "User profile required"}), 400

    grd = get_guardrails()

    # Input guardrail
    prof_check = grd.input.validate_user_profile(raw_profile)
    if prof_check.blocked:
        return jsonify({"error": "Profile validation failed", "violations": prof_check.violations}), 400
    safe_profile = prof_check.sanitized_input or raw_profile

    # HITL check
    hitl = grd.hitl.assess("health_advisory", safe_profile, _extract_user_id(raw_profile))

    orchestrator = get_orchestrator()
    result = orchestrator.health_agent.get_health_advisory(safe_profile)

    # Output guardrail on AI advisory text
    advisory_text = result.get("ai_advisory", "")
    if advisory_text:
        out = grd.validate_output(advisory_text, context="health_advisory")
        result["ai_advisory"] = out.response

    # Medical disclaimer enforcement
    disc = grd.ethics.check_medical_disclaimer(str(result))
    if not disc.is_compliant:
        result["_disclaimer"] = disc.recommendations[0] if disc.recommendations else ""

    result = guarded_response(result, agent="health_advisory_agent",
                              input_summary="health_advisory", output_summary=str(result)[:80])
    return jsonify({"success": True, "data": result,
                    "hitl_note": hitl.message if hitl.message else None})


@app.route('/api/health/conditions', methods=['GET'])
def get_condition_guide():
    condition = request.args.get('condition', '')
    if not condition:
        return jsonify({"error": "Condition required"}), 400

    grd = get_guardrails()
    inp = grd.validate_input(condition, context="query")
    if inp.blocked:
        return jsonify({"error": "Input blocked", "violations": inp.violations}), 400

    orchestrator = get_orchestrator()
    result = orchestrator.nutrition_agent.get_disease_food_guide(inp.sanitized_input or condition)
    result = guarded_response(result, agent="nutrition_knowledge_agent",
                              input_summary=condition, output_summary="condition_guide")
    return jsonify({"success": True, "data": result})


@app.route('/api/health/deficiencies', methods=['POST'])
def analyze_deficiencies():
    data = request.get_json() or {}
    food_log = data.get('food_log', [])

    grd = get_guardrails()

    # Data guardrail: role-based access
    user_id = _extract_user_id(data)
    access = grd.data.check_data_access(
        requester_role="agent", requester_id=user_id,
        target_user_id=user_id, operation="read_own"
    )
    if not access.allowed:
        return jsonify({"error": "Data access denied", "violations": access.violations}), 403

    orchestrator = get_orchestrator()
    result = orchestrator.health_agent.assess_nutrient_deficiencies(food_log)
    result = guarded_response(result, agent="health_advisory_agent",
                              input_summary="deficiency_analysis", output_summary=str(result)[:80])
    return jsonify({"success": True, "data": result})


@app.route('/api/log/meal', methods=['POST'])
def log_meal():
    data = request.get_json() or {}
    user_id         = _extract_user_id(data)
    meal_description = data.get('meal', '')
    meal_type       = data.get('meal_type', 'unknown')

    if not meal_description:
        return jsonify({"error": "Meal description required"}), 400

    grd = get_guardrails()

    # Input guardrail
    inp = grd.validate_input(meal_description, context="meal_description")
    if inp.blocked:
        return jsonify({"error": "Input blocked by guardrail", "violations": inp.violations}), 400

    # PII check: warn if name/phone in meal description
    pii_found = grd.input.detect_pii(meal_description)
    if pii_found:
        meal_description = grd.input.mask_pii(meal_description)

    # Operational: rate limit
    allowed, err = grd.check_rate_limit(user_id)
    if not allowed:
        return jsonify({"error": "Rate limit exceeded", "detail": err}), 429

    orchestrator = get_orchestrator()
    result = orchestrator.food_log_agent.log_meal_text(
        user_id, inp.sanitized_input or meal_description, meal_type
    )

    # Output guardrail on feedback text
    feedback = result.get("feedback", "")
    if feedback:
        out = grd.validate_output(str(feedback))
        result["feedback"] = out.response

    # Data guardrail: scrub before returning
    result = guarded_response(result, agent="food_log_feedback_agent",
                              input_summary=meal_description[:60], output_summary="meal_logged")
    warnings = inp.warnings + (["PII detected and masked"] if pii_found else [])
    return jsonify({"success": True, "data": result, "guardrail_warnings": warnings})


@app.route('/api/log/image', methods=['POST'])
def log_meal_image():
    data             = request.get_json() or {}
    user_id          = _extract_user_id(data)
    image_description = data.get('image_description', '')
    meal_type        = data.get('meal_type', 'unknown')

    grd = get_guardrails()
    inp = grd.validate_input(image_description, context="meal_description")
    if inp.blocked:
        return jsonify({"error": "Input blocked", "violations": inp.violations}), 400

    orchestrator = get_orchestrator()
    result = orchestrator.food_log_agent.log_meal_image(
        user_id, inp.sanitized_input or image_description, meal_type
    )
    result = guarded_response(result, agent="food_log_feedback_agent",
                              input_summary="image_log", output_summary="image_analyzed")
    return jsonify({"success": True, "data": result})


@app.route('/api/log/voice', methods=['POST'])
def log_meal_voice():
    data       = request.get_json() or {}
    user_id    = _extract_user_id(data)
    transcript = data.get('transcript', '')
    meal_type  = data.get('meal_type', 'unknown')

    if not transcript:
        return jsonify({"error": "Voice transcript required"}), 400

    grd = get_guardrails()
    inp = grd.validate_input(transcript, context="meal_description")
    if inp.blocked:
        return jsonify({"error": "Input blocked", "violations": inp.violations}), 400

    orchestrator = get_orchestrator()
    result = orchestrator.food_log_agent.log_meal_voice(
        user_id, inp.sanitized_input or transcript, meal_type
    )
    result = guarded_response(result, agent="food_log_feedback_agent",
                              input_summary="voice_log", output_summary="voice_analyzed")
    return jsonify({"success": True, "data": result})


@app.route('/api/log/daily', methods=['GET'])
def get_daily_summary():
    user_id     = request.args.get('user_id', 'default_user')
    target_date = request.args.get('date', None)

    grd = get_guardrails()

    # Data guardrail: access control
    requester = getattr(g, "user_id", user_id)
    access = grd.data.check_data_access("agent", requester, user_id, "read_own")
    if not access.allowed:
        return jsonify({"error": "Access denied", "violations": access.violations}), 403

    orchestrator = get_orchestrator()
    result = orchestrator.food_log_agent.get_daily_summary(user_id, target_date)

    # Data guardrail: anonymize before returning
    result = grd.data.scrub_response(result)
    result = guarded_response(result, agent="food_log_feedback_agent",
                              input_summary=f"daily_summary:{user_id}", output_summary="summary")
    return jsonify({"success": True, "data": result})


@app.route('/api/log/weekly', methods=['GET'])
def get_weekly_analysis():
    user_id = request.args.get('user_id', 'default_user')

    grd = get_guardrails()
    requester = getattr(g, "user_id", user_id)
    access = grd.data.check_data_access("agent", requester, user_id, "read_own")
    if not access.allowed:
        return jsonify({"error": "Access denied", "violations": access.violations}), 403

    orchestrator = get_orchestrator()
    result = orchestrator.food_log_agent.get_weekly_analysis(user_id)
    result = grd.data.scrub_response(result)
    return jsonify({"success": True, "data": result})


@app.route('/api/log/all', methods=['GET'])
def get_all_logs():
    user_id = request.args.get('user_id', 'default_user')

    grd = get_guardrails()

    # Bulk-access check
    orchestrator = get_orchestrator()
    logs = orchestrator.food_log_agent.get_all_logs(user_id)
    bulk_check = grd.data.check_bulk_access("agent", len(logs), threshold=200)
    if not bulk_check.allowed:
        return jsonify({"error": "Bulk access denied", "violations": bulk_check.violations}), 403

    # Anonymize logs for non-admin roles
    logs = grd.data.anonymize_logs(logs)
    return jsonify({"success": True, "data": logs, "count": len(logs)})


@app.route('/api/chat', methods=['POST'])
def chat():
    data         = request.get_json() or {}
    message      = data.get('message', '')
    user_profile = data.get('user_profile', {})
    user_id      = _extract_user_id(data)

    if not message:
        return jsonify({"error": "Message required"}), 400

    grd = get_guardrails()

    # 1. Security scan
    sec = grd.security.scan_input(message)
    if not sec.is_safe:
        grd.log_decision("security_block", "security_guardrail", message[:60], sec.detail, user_id, ["security"])
        return jsonify({"error": "Message blocked for security reasons", "detail": sec.detail}), 400

    # 2. Input guardrail
    inp = grd.validate_input(sec.sanitized or message, context="chat_message")
    if inp.blocked:
        grd.log_decision("input_block", "input_guardrail", message[:60], str(inp.violations), user_id, ["input"])
        return jsonify({"error": "Message blocked", "violations": inp.violations}), 400

    # 3. LLM rate limit
    llm_ok = grd.ops.check_llm_rate_limit(user_id)
    if not llm_ok.allowed:
        return jsonify({"error": "LLM rate limit exceeded"}), 429

    # 4. Profile validation
    if user_profile:
        prof_check = grd.input.validate_user_profile(user_profile)
        if not prof_check.blocked:
            user_profile = prof_check.sanitized_input or user_profile

    # 5. Multi-agent: register orchestrator → agent call
    ma = grd.multiagent.check_agent_call("orchestrator", "nutrition_knowledge_agent", "process_query", user_id)

    orchestrator = get_orchestrator()
    result = orchestrator.process_query(inp.sanitized_input or message, user_profile, user_id)

    # 6. Release call depth
    grd.multiagent.release_depth(user_id)

    # 7. Output guardrail on text results
    result_str = str(result.get("result", ""))
    if result_str:
        out = grd.validate_output(result_str, context="chat")
        if isinstance(result.get("result"), str):
            result["result"] = out.response

    # 8. Data scrub
    result = grd.scrub_response(result)

    # 9. Ethics audit log
    grd.log_decision("chat_response", result.get("agent", "orchestrator"),
                     (inp.sanitized_input or message)[:80], str(result)[:80], user_id)

    return jsonify({
        "success": True,
        "data": result,
        "guardrail_warnings": inp.warnings,
        "security_scan": "passed"
    })


@app.route('/api/profile/complete', methods=['POST'])
def get_complete_profile():
    data         = request.get_json() or {}
    user_profile = data.get('profile', {})
    user_id      = _extract_user_id(data)

    if not user_profile:
        return jsonify({"error": "User profile required"}), 400

    grd = get_guardrails()

    # Input + GDPR + HIPAA checks
    prof_check = grd.input.validate_user_profile(user_profile)
    if prof_check.blocked:
        return jsonify({"error": "Profile validation failed", "violations": prof_check.violations}), 400
    safe_profile = prof_check.sanitized_input or user_profile

    gdpr = grd.ethics.check_gdpr_compliance(safe_profile)
    hipaa = grd.ethics.check_hipaa_compliance(safe_profile)

    orchestrator = get_orchestrator()
    result = orchestrator.get_comprehensive_profile(safe_profile, user_id)
    result = grd.scrub_response(result)
    grd.log_decision("complete_profile", "orchestrator", "profile_request", "profile_generated", user_id)

    return jsonify({
        "success": True,
        "data": result,
        "gdpr_warnings": gdpr.warnings,
        "hipaa_warnings": hipaa.warnings,
    })


# ============================================================
# GUARDRAIL MANAGEMENT ENDPOINTS
# ============================================================

@app.route('/api/guardrails/status', methods=['GET'])
def guardrails_status():
    """Return full guardrail system status."""
    grd = get_guardrails()
    return jsonify({"success": True, "data": grd.get_status()})


@app.route('/api/guardrails/audit', methods=['GET'])
def guardrails_audit():
    """Return recent ethics audit trail."""
    grd = get_guardrails()
    limit = min(int(request.args.get('limit', 50)), 200)
    return jsonify({
        "success": True,
        "data": grd.ethics.get_audit_trail(limit=limit),
        "compliance_report": grd.ethics.get_compliance_report()
    })


@app.route('/api/guardrails/pending-approvals', methods=['GET'])
def pending_approvals():
    """Return HITL pending approval queue (admin only)."""
    grd = get_guardrails()
    return jsonify({"success": True, "data": grd.hitl.get_pending_queue()})


@app.route('/api/guardrails/approve', methods=['POST'])
def approve_request():
    """Approve a HITL pending request."""
    data        = request.get_json() or {}
    request_id  = data.get('request_id', '')
    reviewer_id = data.get('reviewer_id', 'admin')
    note        = data.get('note', '')

    if not request_id:
        return jsonify({"error": "request_id required"}), 400

    grd = get_guardrails()
    result = grd.hitl.approve(request_id, reviewer_id, note)
    return jsonify({"success": True, "data": result})


@app.route('/api/guardrails/reject', methods=['POST'])
def reject_request():
    """Reject a HITL pending request."""
    data        = request.get_json() or {}
    request_id  = data.get('request_id', '')
    reviewer_id = data.get('reviewer_id', 'admin')
    note        = data.get('note', '')

    if not request_id:
        return jsonify({"error": "request_id required"}), 400

    grd = get_guardrails()
    result = grd.hitl.reject(request_id, reviewer_id, note)
    return jsonify({"success": True, "data": result})


@app.route('/api/guardrails/token-usage', methods=['GET'])
def token_usage():
    """Get token usage and cost for a user."""
    user_id = request.args.get('user_id', getattr(g, 'user_id', 'anonymous'))
    grd = get_guardrails()
    usage = grd.ops.get_token_usage(user_id)
    return jsonify({"success": True, "data": usage})


@app.route('/api/guardrails/tool-permissions', methods=['GET'])
def tool_permissions():
    """List allowed tools for a given agent role."""
    agent_role = request.args.get('agent_role', '')
    grd = get_guardrails()
    if agent_role:
        tools = grd.tool.get_allowed_tools(agent_role)
        return jsonify({"success": True, "agent_role": agent_role, "allowed_tools": tools})
    # Return full matrix
    from guardrails.tool_guardrails import _TOOL_PERMISSIONS
    matrix = {role: sorted(tools) for role, tools in _TOOL_PERMISSIONS.items()}
    return jsonify({"success": True, "permission_matrix": matrix})


# ============================================================
# SERVE FRONTEND DASHBOARD
# ============================================================

@app.route('/')
@app.route('/dashboard')
def dashboard():
    try:
        with open('templates/index.html', 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return jsonify({"error": "Dashboard not found"})


if __name__ == '__main__':
    port  = int(os.getenv("FLASK_PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "False").lower() == "true"
    logger.info(f"🚀 NutriAgent AI starting on port {port}")
    logger.info(f"🛡️  9-Layer Guardrail System active")
    logger.info(f"📊 Dashboard: http://localhost:{port}")
    app.run(host='0.0.0.0', port=port, debug=debug)
