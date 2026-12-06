"""
Multi-Agent Guardrails — NutriAgent AI
Ensures safe coordination between multiple specialized agents.

Covers:
  • Agent-level access control (which agent may call which)
  • Task assignment validation
  • Cross-agent output verification
  • Agent communication monitoring
  • Conflict resolution between agents
  • Prevention of infinite agent loops
"""

import time
import logging
import hashlib
from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict, deque

logger = logging.getLogger(__name__)


class AgentViolationType(Enum):
    UNAUTHORIZED_CALL   = "unauthorized_agent_call"
    LOOP_DETECTED       = "agent_loop_detected"
    CONFLICT_DETECTED   = "agent_output_conflict"
    INVALID_TASK        = "invalid_task_assignment"
    STALE_OUTPUT        = "stale_agent_output"
    COMMUNICATION_ERROR = "communication_error"


@dataclass
class AgentCallRecord:
    caller:    str
    callee:    str
    task:      str
    timestamp: float
    request_id: str


@dataclass
class MultiAgentResult:
    allowed: bool
    violations: List[Dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)
    resolved_output: Any = None


# ── Allowed Inter-Agent Call Matrix ──────────────────────────────────────────
# Specifies which agents may call (delegate to) which other agents.
_ALLOWED_CALLS: Dict[str, Set[str]] = {
    "orchestrator": {
        "nutrition_knowledge_agent",
        "diet_recommendation_agent",
        "health_advisory_agent",
        "food_log_feedback_agent",
    },
    "diet_recommendation_agent": {
        "nutrition_knowledge_agent",    # may query nutrition facts
    },
    "health_advisory_agent": {
        "nutrition_knowledge_agent",    # may query disease food guides
    },
    "food_log_feedback_agent": {
        "nutrition_knowledge_agent",    # may query food facts for log analysis
    },
    # Agents CANNOT directly call the orchestrator or each other beyond above
    "nutrition_knowledge_agent": set(),
}

# ── Valid Task Assignments per Agent ─────────────────────────────────────────
_VALID_TASKS: Dict[str, Set[str]] = {
    "nutrition_knowledge_agent": {
        "get_food_nutrition", "search_nutrition_rag",
        "get_nutrient_comparison", "calculate_daily_requirements",
        "get_disease_food_guide",
    },
    "diet_recommendation_agent": {
        "create_meal_plan", "get_quick_meal_suggestions",
        "adjust_plan_for_preference",
    },
    "health_advisory_agent": {
        "get_health_advisory", "assess_nutrient_deficiencies",
        "get_supplement_recommendations",
    },
    "food_log_feedback_agent": {
        "log_meal_text", "log_meal_image", "log_meal_voice",
        "get_daily_summary", "get_weekly_analysis",
    },
    "orchestrator": {
        "process_query", "get_comprehensive_profile", "route",
    },
}

# ── Loop Detection Config ─────────────────────────────────────────────────────
_MAX_CALL_DEPTH       = 4       # max nesting of agent→agent calls
_MAX_SAME_CALL_REPEAT = 2       # same (caller, callee, task) in one session
_LOOP_WINDOW_SECONDS  = 60      # time window for loop detection


class MultiAgentGuardrails:
    """
    Governs inter-agent coordination in NutriAgent's multi-agent system.
    Prevents loops, enforces call topology, verifies cross-agent outputs.
    """

    def __init__(self):
        # session_id → list of AgentCallRecord
        self._call_history: Dict[str, List[AgentCallRecord]] = defaultdict(list)
        # session_id → current call depth
        self._call_depth: Dict[str, int] = defaultdict(int)
        self._audit: List[Dict] = []
        logger.info("✅ Multi-Agent Guardrails initialized")

    # ── Permission Check ───────────────────────────────────────────────────────

    def check_agent_call(
        self,
        caller: str,
        callee: str,
        task: str,
        session_id: str = "default"
    ) -> MultiAgentResult:
        """Validate that caller is allowed to invoke callee for given task."""
        result = MultiAgentResult(allowed=True)

        # 1. Allowed-call matrix check
        allowed_callees = _ALLOWED_CALLS.get(caller, set())
        if callee not in allowed_callees:
            result.allowed = False
            result.violations.append({
                "type": AgentViolationType.UNAUTHORIZED_CALL.value,
                "detail": f"Agent '{caller}' is not authorized to call '{callee}'"
            })
            logger.warning(f"[MultiAgentGuardrail] Unauthorized: '{caller}' → '{callee}'")
            return result

        # 2. Task validation
        valid_tasks = _VALID_TASKS.get(callee, set())
        if task not in valid_tasks:
            result.violations.append({
                "type": AgentViolationType.INVALID_TASK.value,
                "detail": f"Task '{task}' is not valid for agent '{callee}'"
            })
            result.warnings.append(f"Task '{task}' unknown for '{callee}' — proceeding with caution")

        # 3. Call depth check
        depth = self._call_depth[session_id]
        if depth >= _MAX_CALL_DEPTH:
            result.allowed = False
            result.violations.append({
                "type": AgentViolationType.LOOP_DETECTED.value,
                "detail": f"Max agent call depth ({_MAX_CALL_DEPTH}) reached in session '{session_id}'"
            })
            logger.error(f"[MultiAgentGuardrail] Max call depth reached in session '{session_id}'")
            return result

        # 4. Loop detection: same (caller, callee, task) repeated too many times
        now = time.time()
        history = self._call_history[session_id]
        recent_same = sum(
            1 for r in history
            if r.caller == caller and r.callee == callee
            and r.task == task and now - r.timestamp < _LOOP_WINDOW_SECONDS
        )
        if recent_same >= _MAX_SAME_CALL_REPEAT:
            result.allowed = False
            result.violations.append({
                "type": AgentViolationType.LOOP_DETECTED.value,
                "detail": f"Agent loop detected: '{caller}'→'{callee}'/{task} called {recent_same+1} times in {_LOOP_WINDOW_SECONDS}s"
            })
            logger.warning(f"[MultiAgentGuardrail] Loop detected: {caller}→{callee}/{task}")
            return result

        # Record call
        record = AgentCallRecord(
            caller=caller, callee=callee, task=task,
            timestamp=now,
            request_id=hashlib.md5(f"{caller}{callee}{task}{now}".encode()).hexdigest()[:8]
        )
        history.append(record)
        self._call_depth[session_id] += 1
        result.metadata["call_depth"] = self._call_depth[session_id]
        self._audit_call(record, session_id, "allowed")

        return result

    def release_depth(self, session_id: str):
        """Call after an agent invocation completes to decrement depth counter."""
        if self._call_depth[session_id] > 0:
            self._call_depth[session_id] -= 1

    # ── Cross-Agent Output Verification ───────────────────────────────────────

    def verify_outputs(
        self,
        outputs: Dict[str, Any],
        output_type: str = "calories"
    ) -> MultiAgentResult:
        """
        Compare outputs from multiple agents on the same field.
        Flags conflicts when values diverge beyond tolerance.
        """
        result = MultiAgentResult(allowed=True, resolved_output=outputs)
        numeric_values = []
        for agent, out in outputs.items():
            if isinstance(out, (int, float)):
                numeric_values.append((agent, float(out)))
            elif isinstance(out, dict):
                val = out.get(output_type) or out.get("calories") or out.get("total_calories")
                if val is not None:
                    try:
                        numeric_values.append((agent, float(val)))
                    except (TypeError, ValueError):
                        pass

        if len(numeric_values) >= 2:
            values = [v for _, v in numeric_values]
            spread = max(values) - min(values)
            avg = sum(values) / len(values)
            tolerance = avg * 0.30  # 30% tolerance

            if spread > tolerance and avg > 0:
                result.violations.append({
                    "type": AgentViolationType.CONFLICT_DETECTED.value,
                    "detail": f"Agent outputs conflict on '{output_type}': {dict(numeric_values)} (spread={spread:.1f})"
                })
                result.warnings.append(f"Using average value ({avg:.1f}) to resolve conflict")
                # Resolve: use average
                result.resolved_output = {"resolved_value": round(avg, 2), "method": "average", "inputs": dict(numeric_values)}
                logger.warning(f"[MultiAgentGuardrail] Output conflict resolved by averaging: {dict(numeric_values)}")

        return result

    # ── Stale Output Detection ─────────────────────────────────────────────────

    def check_output_freshness(
        self, generated_at: float, max_age_seconds: float = 300
    ) -> MultiAgentResult:
        """Flag outputs older than max_age_seconds as stale."""
        result = MultiAgentResult(allowed=True)
        age = time.time() - generated_at
        if age > max_age_seconds:
            result.violations.append({
                "type": AgentViolationType.STALE_OUTPUT.value,
                "detail": f"Agent output is {age:.0f}s old (max {max_age_seconds}s)"
            })
            result.warnings.append("Output may be stale — consider refreshing")
        return result

    # ── Session Management ─────────────────────────────────────────────────────

    def reset_session(self, session_id: str):
        """Clear call history and depth for a session (call at request end)."""
        self._call_history.pop(session_id, None)
        self._call_depth[session_id] = 0

    def get_call_history(self, session_id: str) -> List[Dict]:
        return [
            {"caller": r.caller, "callee": r.callee, "task": r.task,
             "timestamp": r.timestamp, "request_id": r.request_id}
            for r in self._call_history.get(session_id, [])
        ]

    def get_audit_trail(self) -> List[Dict]:
        return list(self._audit)

    # ── Internal ──────────────────────────────────────────────────────────────

    def _audit_call(self, record: AgentCallRecord, session_id: str, outcome: str):
        self._audit.append({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "session_id": session_id,
            "caller": record.caller, "callee": record.callee,
            "task": record.task, "outcome": outcome,
        })
        if len(self._audit) > 2000:
            self._audit = self._audit[-2000:]
