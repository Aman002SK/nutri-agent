"""
GuardrailEngine — NutriAgent AI
Unified entry point for all 9 guardrail categories.
Single import for the Flask app and agent layer.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from guardrails.input_guardrails       import InputGuardrails,       InputGuardrailResult
from guardrails.output_guardrails      import OutputGuardrails,      OutputGuardrailResult
from guardrails.tool_guardrails        import ToolExecutionGuardrails
from guardrails.data_guardrails        import DataGuardrails,        DataRole
from guardrails.security_guardrails    import SecurityGuardrails,    SecurityCheckResult
from guardrails.operational_guardrails import OperationalGuardrails, OperationalConfig
from guardrails.hitl_guardrails        import HITLGuardrails,        HITLResult
from guardrails.multiagent_guardrails  import MultiAgentGuardrails,  MultiAgentResult
from guardrails.ethics_guardrails      import EthicsComplianceGuardrails, EthicsCheckResult

logger = logging.getLogger(__name__)


class GuardrailEngine:
    """
    Single façade that exposes all 9 guardrail layers.
    Instantiate once at app startup; share the singleton via get_engine().

    Usage:
        engine = get_engine()

        # Validate chat input
        result = engine.validate_input(text, context="chat_message")
        if result.blocked:
            return error_response(result.violations)

        # Validate AI output
        out = engine.validate_output(ai_response)

        # Rate-limit a user
        ok = engine.check_rate_limit(user_id)

        # Log for audit
        engine.log_decision(...)
    """

    def __init__(self):
        self.input     = InputGuardrails()
        self.output    = OutputGuardrails()
        self.tool      = ToolExecutionGuardrails()
        self.data      = DataGuardrails()
        self.security  = SecurityGuardrails()
        self.ops       = OperationalGuardrails()
        self.hitl      = HITLGuardrails()
        self.multiagent = MultiAgentGuardrails()
        self.ethics    = EthicsComplianceGuardrails()
        logger.info("✅ GuardrailEngine — all 9 guardrail layers active")

    # ── Shortcut: full input pipeline ─────────────────────────────────────────

    def validate_input(self, text: str, context: str = "default") -> InputGuardrailResult:
        """Security scan → input validation → return result."""
        # Security first (hard threats)
        sec = self.security.scan_input(text)
        if not sec.is_safe:
            from guardrails.input_guardrails import InputGuardrailResult, InputViolationType
            r = InputGuardrailResult(is_safe=False, blocked=True)
            r.violations = [{"type": sec.threat_type, "detail": sec.detail}]
            return r
        # Use sanitized text from security scan for input validation
        clean_text = sec.sanitized or text
        return self.input._run_text_checks(clean_text, context=context)

    # ── Shortcut: full output pipeline ────────────────────────────────────────

    def validate_output(self, text: str, context: str = "general") -> OutputGuardrailResult:
        """Output validation → security scan of output → ethics check."""
        result = self.output.validate_text_response(text, context=context)
        # Secondary security pass on output
        sec = self.security.scan_output(result.response)
        if sec.sanitized and sec.sanitized != result.response:
            result.response = sec.sanitized
            result.modified = True
            result.warnings.append("Output sanitized: credential/secret stripped")
        # Ethics: bias + disclaimer
        bias = self.ethics.detect_bias(result.response)
        if not bias.is_compliant:
            result.violations.extend(bias.violations)
            result.warnings.extend(bias.recommendations)
        disc = self.ethics.check_medical_disclaimer(result.response)
        if not disc.is_compliant:
            result.warnings.extend(disc.recommendations)
        return result

    # ── Shortcuts for common operations ───────────────────────────────────────

    def check_rate_limit(self, user_id: str) -> Tuple[bool, Optional[str]]:
        """Returns (allowed, error_message_or_None)."""
        result = self.ops.check_rate_limit(user_id)
        if not result.allowed:
            msg = result.violations[0]["detail"] if result.violations else "Rate limit exceeded"
            return False, msg
        return True, None

    def scrub_response(self, data: Any) -> Any:
        """Remove forbidden fields from any dict/list before sending to client."""
        return self.data.scrub_response(data)

    def log_decision(
        self,
        decision_type: str,
        agent: str,
        input_summary: str,
        output_summary: str,
        user_id: str = "anonymous",
        flags: Optional[List[str]] = None
    ) -> str:
        return self.ethics.log_decision(
            decision_type, agent, input_summary, output_summary, user_id, flags
        )

    def get_status(self) -> Dict:
        """Return health status of all guardrail layers."""
        return {
            "guardrail_engine": "active",
            "layers": {
                "1_input_guardrails":      "✅ active",
                "2_output_guardrails":     "✅ active",
                "3_tool_guardrails":       "✅ active",
                "4_data_guardrails":       "✅ active",
                "5_security_guardrails":   "✅ active",
                "6_operational_guardrails":"✅ active",
                "7_hitl_guardrails":       "✅ active",
                "8_multiagent_guardrails": "✅ active",
                "9_ethics_guardrails":     "✅ active",
            },
            "pending_approvals": len(self.hitl.get_pending_queue()),
            "compliance_report": self.ethics.get_compliance_report(),
        }


# ── Singleton ─────────────────────────────────────────────────────────────────
_engine: Optional[GuardrailEngine] = None


def get_engine() -> GuardrailEngine:
    global _engine
    if _engine is None:
        _engine = GuardrailEngine()
    return _engine
