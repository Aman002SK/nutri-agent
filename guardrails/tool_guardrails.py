"""
Tool Execution Guardrails — NutriAgent AI
Controls how agents interact with external tools and APIs.

Covers:
  • Tool access permissions per agent role
  • API authorization checks
  • Function-call argument validation
  • Restricted tool execution
  • Prevention of unauthorized actions
"""

import logging
import time
from typing import Any, Callable, Dict, List, Optional, Set
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps

logger = logging.getLogger(__name__)


class AgentRole(Enum):
    NUTRITION_KNOWLEDGE = "nutrition_knowledge_agent"
    DIET_RECOMMENDATION = "diet_recommendation_agent"
    HEALTH_ADVISORY     = "health_advisory_agent"
    FOOD_LOG_FEEDBACK   = "food_log_feedback_agent"
    ORCHESTRATOR        = "orchestrator"
    SYSTEM              = "system"


class ToolViolationType(Enum):
    UNAUTHORIZED_TOOL   = "unauthorized_tool"
    INVALID_ARGS        = "invalid_arguments"
    RESTRICTED_ACTION   = "restricted_action"
    AUTH_FAILED         = "authorization_failed"
    EXECUTION_TIMEOUT   = "execution_timeout"


@dataclass
class ToolExecutionResult:
    allowed: bool
    tool_name: str
    agent_role: str
    violations: List[Dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    result: Any = None


# ── Permission Matrix ─────────────────────────────────────────────────────────
# Maps each agent role → set of tool names it is allowed to call.
_TOOL_PERMISSIONS: Dict[str, Set[str]] = {
    AgentRole.NUTRITION_KNOWLEDGE.value: {
        "get_food_nutrition",
        "search_nutrition_rag",
        "get_nutrient_comparison",
        "calculate_daily_requirements",
        "get_disease_food_guide",
        "ai_nutrition_lookup",           # LLM call
    },
    AgentRole.DIET_RECOMMENDATION.value: {
        "create_meal_plan",
        "get_quick_meal_suggestions",
        "adjust_plan_for_preference",
        "generate_ai_meal_plan",         # LLM call
        "calculate_daily_requirements",  # read-only borrow
    },
    AgentRole.HEALTH_ADVISORY.value: {
        "get_health_advisory",
        "assess_nutrient_deficiencies",
        "get_supplement_recommendations",
        "generate_ai_advisory",          # LLM call
        "get_condition_guide",
    },
    AgentRole.FOOD_LOG_FEEDBACK.value: {
        "log_meal_text",
        "log_meal_image",
        "log_meal_voice",
        "get_daily_summary",
        "get_weekly_analysis",
        "get_all_logs",
        "analyze_meal_text",             # LLM call
        "generate_meal_feedback",        # LLM call
    },
    AgentRole.ORCHESTRATOR.value: {
        # Orchestrator may call any agent-level function
        "process_query",
        "get_comprehensive_profile",
        "route_to_agent",
    },
    AgentRole.SYSTEM.value: {
        # Reserved for health checks and admin ops
        "health_check",
        "get_system_status",
    },
}

# ── Restricted (never-allowed) Actions ────────────────────────────────────────
_RESTRICTED_ACTIONS: Set[str] = {
    "delete_user_data",
    "export_all_logs",
    "modify_system_config",
    "execute_shell_command",
    "read_file_system",
    "write_file_system",
    "send_email",
    "make_payment",
    "admin_override",
}

# ── Argument Schemas (tool_name → expected arg types) ────────────────────────
_TOOL_ARG_SCHEMAS: Dict[str, Dict[str, type]] = {
    "log_meal_text":   {"user_id": str, "meal_description": str},
    "get_food_nutrition": {"food_name": str},
    "calculate_daily_requirements": {"user_profile": dict},
    "create_meal_plan": {"user_profile": dict},
    "get_health_advisory": {"user_profile": dict},
    "get_daily_summary": {"user_id": str},
    "get_weekly_analysis": {"user_id": str},
}


class ToolExecutionGuardrails:
    """
    Enforces permission-based access control for all tool/function calls
    made by agents. Acts as a capability firewall.
    """

    def __init__(self):
        self._call_log: List[Dict] = []
        logger.info("✅ Tool Execution Guardrails initialized")

    def check_permission(self, agent_role: str, tool_name: str) -> ToolExecutionResult:
        """Check whether an agent is permitted to call a tool."""
        result = ToolExecutionResult(allowed=True, tool_name=tool_name, agent_role=agent_role)

        # Hard block on restricted actions
        if tool_name in _RESTRICTED_ACTIONS:
            result.allowed = False
            result.violations.append({
                "type": ToolViolationType.RESTRICTED_ACTION.value,
                "detail": f"Tool '{tool_name}' is on the restricted actions list and can never be called"
            })
            self._audit(agent_role, tool_name, allowed=False, reason="restricted_action")
            logger.warning(f"[ToolGuardrail] BLOCKED restricted action '{tool_name}' by '{agent_role}'")
            return result

        # Role permission check
        allowed_tools = _TOOL_PERMISSIONS.get(agent_role, set())
        if tool_name not in allowed_tools:
            result.allowed = False
            result.violations.append({
                "type": ToolViolationType.UNAUTHORIZED_TOOL.value,
                "detail": f"Agent '{agent_role}' is not authorized to use tool '{tool_name}'"
            })
            self._audit(agent_role, tool_name, allowed=False, reason="unauthorized")
            logger.warning(f"[ToolGuardrail] UNAUTHORIZED: '{agent_role}' tried to call '{tool_name}'")
        else:
            self._audit(agent_role, tool_name, allowed=True)

        return result

    def validate_arguments(self, tool_name: str, kwargs: Dict) -> ToolExecutionResult:
        """Validate arguments passed to a tool against its expected schema."""
        result = ToolExecutionResult(allowed=True, tool_name=tool_name, agent_role="system")
        schema = _TOOL_ARG_SCHEMAS.get(tool_name)
        if not schema:
            return result  # No schema → pass through

        for arg_name, expected_type in schema.items():
            if arg_name not in kwargs:
                result.warnings.append(f"Expected argument '{arg_name}' not provided for '{tool_name}'")
                continue
            if not isinstance(kwargs[arg_name], expected_type):
                result.allowed = False
                result.violations.append({
                    "type": ToolViolationType.INVALID_ARGS.value,
                    "detail": f"Argument '{arg_name}' expected {expected_type.__name__}, got {type(kwargs[arg_name]).__name__}"
                })

        return result

    def guarded_execute(
        self,
        agent_role: str,
        tool_name: str,
        func: Callable,
        kwargs: Dict,
        timeout_seconds: float = 30.0
    ) -> ToolExecutionResult:
        """
        Full execution wrapper: checks permission → validates args → executes
        with timeout tracking → returns result.
        """
        # Permission
        perm = self.check_permission(agent_role, tool_name)
        if not perm.allowed:
            return perm

        # Argument validation
        arg_check = self.validate_arguments(tool_name, kwargs)
        if not arg_check.allowed:
            return arg_check

        # Execute with timeout tracking
        start = time.monotonic()
        result = ToolExecutionResult(allowed=True, tool_name=tool_name, agent_role=agent_role)
        try:
            result.result = func(**kwargs)
            elapsed = time.monotonic() - start
            if elapsed > timeout_seconds:
                result.warnings.append(f"Tool '{tool_name}' took {elapsed:.1f}s (limit {timeout_seconds}s)")
        except Exception as exc:
            result.allowed = False
            result.violations.append({
                "type": ToolViolationType.EXECUTION_TIMEOUT.value,
                "detail": f"Tool '{tool_name}' raised: {type(exc).__name__}: {exc}"
            })
            logger.error(f"[ToolGuardrail] Tool '{tool_name}' execution error: {exc}")

        return result

    def get_allowed_tools(self, agent_role: str) -> List[str]:
        return sorted(_TOOL_PERMISSIONS.get(agent_role, set()))

    def get_audit_log(self) -> List[Dict]:
        return list(self._call_log)

    def _audit(self, agent: str, tool: str, allowed: bool, reason: str = "ok"):
        entry = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "agent": agent, "tool": tool,
            "allowed": allowed, "reason": reason,
        }
        self._call_log.append(entry)
        if len(self._call_log) > 1000:
            self._call_log = self._call_log[-1000:]


# ── Decorator for quick guarding of agent methods ─────────────────────────────
_default_guard = None


def require_permission(agent_role: str, tool_name: Optional[str] = None):
    """
    Decorator: wraps a function so its call is permission-checked.
    Usage:  @require_permission(AgentRole.FOOD_LOG_FEEDBACK.value)
    """
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            global _default_guard
            if _default_guard is None:
                _default_guard = ToolExecutionGuardrails()
            tname = tool_name or func.__name__
            perm = _default_guard.check_permission(agent_role, tname)
            if not perm.allowed:
                raise PermissionError(
                    f"[ToolGuardrail] Agent '{agent_role}' not authorized to call '{tname}': "
                    f"{perm.violations}"
                )
            return func(*args, **kwargs)
        return wrapper
    return decorator
