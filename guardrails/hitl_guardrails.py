"""
Human-in-the-Loop (HITL) Guardrails — NutriAgent AI
Ensures human approval for critical decisions and actions.

Covers:
  • Approval queue for high-risk recommendations
  • Escalation to human experts (nutritionists/doctors)
  • Manual verification of critical outputs
  • Approval before modifying or deleting user data
  • Configurable approval thresholds
"""

import uuid
import time
import logging
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class ApprovalStatus(Enum):
    PENDING   = "pending"
    APPROVED  = "approved"
    REJECTED  = "rejected"
    ESCALATED = "escalated"
    EXPIRED   = "expired"
    AUTO_APPROVED = "auto_approved"


class RiskLevel(Enum):
    LOW    = "low"
    MEDIUM = "medium"
    HIGH   = "high"
    CRITICAL = "critical"


@dataclass
class ApprovalRequest:
    request_id:   str
    action:       str
    payload:      Dict
    risk_level:   str
    requester_id: str
    status:       str = ApprovalStatus.PENDING.value
    created_at:   float = field(default_factory=time.time)
    expires_at:   float = field(default_factory=lambda: time.time() + 3600)
    reviewer_id:  Optional[str] = None
    review_note:  Optional[str] = None
    reviewed_at:  Optional[float] = None

    def to_dict(self) -> Dict:
        return {
            "request_id":  self.request_id,
            "action":      self.action,
            "risk_level":  self.risk_level,
            "status":      self.status,
            "requester_id": self.requester_id,
            "created_at":  self.created_at,
            "expires_at":  self.expires_at,
            "reviewer_id": self.reviewer_id,
            "review_note": self.review_note,
        }


@dataclass
class HITLResult:
    requires_approval: bool
    request_id: Optional[str] = None
    status: str = ApprovalStatus.AUTO_APPROVED.value
    risk_level: str = RiskLevel.LOW.value
    message: str = ""
    payload: Optional[Dict] = None


# ── Risk Classification Rules ──────────────────────────────────────────────────
# Maps action keywords → (RiskLevel, requires_human_approval)
_RISK_RULES: List[Dict] = [
    # Critical — always escalate
    {"keywords": ["delete_user_data", "export_all", "admin_override"],
     "risk": RiskLevel.CRITICAL, "require_approval": True,
     "escalate_to": "admin"},

    # High — recommend approval
    {"keywords": ["supplement_recommendation", "medical_dosage", "stop medication",
                  "clinical_advice", "prescription"],
     "risk": RiskLevel.HIGH, "require_approval": True,
     "escalate_to": "registered_nutritionist"},

    {"keywords": ["severe_restriction", "very_low_calorie", "below_1000_calories",
                  "extreme_diet"],
     "risk": RiskLevel.HIGH, "require_approval": True,
     "escalate_to": "registered_nutritionist"},

    # Medium — flag but auto-approve with disclaimer
    {"keywords": ["chronic_disease", "diabetes_diet", "heart_disease_diet",
                  "cancer", "kidney_disease"],
     "risk": RiskLevel.MEDIUM, "require_approval": False,
     "add_disclaimer": True},

    {"keywords": ["pregnancy", "pediatric", "infant", "elderly", "geriatric"],
     "risk": RiskLevel.MEDIUM, "require_approval": False,
     "add_disclaimer": True},

    # Low — auto-approve
    {"keywords": ["meal_log", "food_search", "general_nutrition", "calorie_count"],
     "risk": RiskLevel.LOW, "require_approval": False},
]

_DISCLAIMER_MEDIUM = (
    "⚕️ Note: This recommendation relates to a sensitive health condition. "
    "Please consult a qualified healthcare professional before making dietary changes."
)

_DISCLAIMER_HIGH = (
    "⚠️ HIGH-RISK ADVISORY: This output involves a significant health decision. "
    "It has been flagged for review by a registered nutritionist. "
    "Do NOT act on this advice without professional medical consultation."
)


class HITLGuardrails:
    """
    Human-in-the-Loop guardrail layer.
    Routes high-risk actions through an approval queue; auto-approves safe ones.
    In production, approval queue connects to a notification system.
    """

    def __init__(self):
        self._queue: Dict[str, ApprovalRequest] = {}   # request_id → ApprovalRequest
        self._audit: List[Dict] = []
        logger.info("✅ HITL Guardrails initialized")

    # ── Public API ─────────────────────────────────────────────────────────────

    def assess(self, action: str, payload: Dict, user_id: str) -> HITLResult:
        """
        Assess an action/output for human oversight requirements.
        Returns immediately: either auto-approved or queued for review.
        """
        risk, rule = self._classify_risk(action, payload)

        if risk == RiskLevel.LOW:
            return HITLResult(
                requires_approval=False,
                status=ApprovalStatus.AUTO_APPROVED.value,
                risk_level=risk.value,
                message="Auto-approved: low-risk action"
            )

        if risk == RiskLevel.MEDIUM and not rule.get("require_approval"):
            disclaimer = _DISCLAIMER_MEDIUM if payload.get("content") else ""
            return HITLResult(
                requires_approval=False,
                status=ApprovalStatus.AUTO_APPROVED.value,
                risk_level=risk.value,
                message=disclaimer or "Auto-approved with medium-risk flag",
                payload={"disclaimer": _DISCLAIMER_MEDIUM}
            )

        # HIGH / CRITICAL — queue for approval
        req_id = str(uuid.uuid4())
        escalate_to = rule.get("escalate_to", "nutritionist")
        request = ApprovalRequest(
            request_id=req_id,
            action=action,
            payload=payload,
            risk_level=risk.value,
            requester_id=user_id,
        )
        self._queue[req_id] = request
        self._log_audit("queued", req_id, user_id, action, risk.value)

        logger.info(f"[HITL] Approval required for '{action}' (risk={risk.value}) → req_id={req_id}")

        return HITLResult(
            requires_approval=True,
            request_id=req_id,
            status=ApprovalStatus.PENDING.value,
            risk_level=risk.value,
            message=(
                f"⚠️ This action has been flagged as {risk.value.upper()} risk and "
                f"queued for review by a {escalate_to}. "
                f"Request ID: {req_id}. You will be notified once reviewed.\n\n"
                + _DISCLAIMER_HIGH
            ),
        )

    def approve(self, request_id: str, reviewer_id: str, note: str = "") -> Dict:
        """Approve a pending HITL request (called by admin/nutritionist UI)."""
        req = self._queue.get(request_id)
        if not req:
            return {"error": "Request not found", "request_id": request_id}
        req.status = ApprovalStatus.APPROVED.value
        req.reviewer_id = reviewer_id
        req.review_note = note
        req.reviewed_at = time.time()
        self._log_audit("approved", request_id, reviewer_id, req.action, req.risk_level)
        return {"approved": True, "request_id": request_id}

    def reject(self, request_id: str, reviewer_id: str, note: str = "") -> Dict:
        """Reject a pending HITL request."""
        req = self._queue.get(request_id)
        if not req:
            return {"error": "Request not found", "request_id": request_id}
        req.status = ApprovalStatus.REJECTED.value
        req.reviewer_id = reviewer_id
        req.review_note = note
        req.reviewed_at = time.time()
        self._log_audit("rejected", request_id, reviewer_id, req.action, req.risk_level)
        return {"rejected": True, "request_id": request_id, "note": note}

    def get_pending_queue(self) -> List[Dict]:
        """Return all pending requests (for admin dashboard)."""
        now = time.time()
        pending = []
        for req in self._queue.values():
            if req.status == ApprovalStatus.PENDING.value:
                if now > req.expires_at:
                    req.status = ApprovalStatus.EXPIRED.value
                else:
                    pending.append(req.to_dict())
        return pending

    def get_request_status(self, request_id: str) -> Dict:
        req = self._queue.get(request_id)
        if not req:
            return {"error": "Not found"}
        return req.to_dict()

    def get_audit_trail(self) -> List[Dict]:
        return list(self._audit)

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _classify_risk(self, action: str, payload: Dict):
        action_lower = action.lower()
        payload_str = str(payload).lower()
        combined = action_lower + " " + payload_str

        # Walk rules highest-risk first
        for rule in sorted(_RISK_RULES, key=lambda r: list(RiskLevel).index(r["risk"]), reverse=True):
            if any(kw.lower() in combined for kw in rule["keywords"]):
                return rule["risk"], rule
        return RiskLevel.LOW, {"require_approval": False}

    def _log_audit(self, event: str, req_id: str, actor: str, action: str, risk: str):
        self._audit.append({
            "event":      event,
            "request_id": req_id,
            "actor":      actor,
            "action":     action,
            "risk_level": risk,
            "timestamp":  time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })
        if len(self._audit) > 2000:
            self._audit = self._audit[-2000:]
