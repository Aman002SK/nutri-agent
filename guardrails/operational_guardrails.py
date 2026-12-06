"""
Operational Guardrails — NutriAgent AI
Controls agent execution and resource consumption.

Covers:
  • Maximum execution time per request
  • Token usage limits per LLM call
  • API rate limiting (per user / per IP)
  • Maximum agent iterations
  • Cost monitoring and budget limits
  • Retry and failure handling with exponential back-off
"""

import time
import logging
import threading
from collections import defaultdict, deque
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps

logger = logging.getLogger(__name__)


class OperationalViolationType(Enum):
    RATE_LIMIT_EXCEEDED   = "rate_limit_exceeded"
    TIMEOUT               = "execution_timeout"
    TOKEN_LIMIT_EXCEEDED  = "token_limit_exceeded"
    BUDGET_EXCEEDED       = "budget_exceeded"
    MAX_ITERATIONS        = "max_iterations_exceeded"
    RETRY_EXHAUSTED       = "retry_exhausted"


@dataclass
class OperationalResult:
    allowed: bool
    result: Any = None
    violations: List[Dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)


# ── Configuration Limits ──────────────────────────────────────────────────────
class OperationalConfig:
    # Execution timeouts (seconds)
    MAX_AGENT_EXECUTION_TIME   = 45.0
    MAX_LLM_CALL_TIME          = 30.0
    MAX_TOOL_EXECUTION_TIME    = 10.0

    # Token limits
    MAX_INPUT_TOKENS           = 2000
    MAX_OUTPUT_TOKENS          = 1000
    MAX_TOTAL_TOKENS_PER_REQ   = 3000

    # Rate limiting
    MAX_REQUESTS_PER_MINUTE    = 30    # per user
    MAX_REQUESTS_PER_HOUR      = 200   # per user
    MAX_LLM_CALLS_PER_MINUTE   = 10    # per user

    # Agent iterations
    MAX_AGENT_ITERATIONS       = 5

    # Budget (approximate cost per 1k tokens: Granite ≈ $0.0005)
    TOKEN_COST_PER_1K          = 0.0005   # USD
    MAX_DAILY_BUDGET_USD       = 5.00
    BUDGET_WARN_THRESHOLD_USD  = 4.00

    # Retry policy
    MAX_RETRIES                = 3
    RETRY_BASE_DELAY_SECONDS   = 1.0
    RETRY_MAX_DELAY_SECONDS    = 10.0


# ── Global State (thread-safe) ────────────────────────────────────────────────
_lock = threading.Lock()

# user_id → deque of (timestamp, tokens_used)
_request_windows: Dict[str, deque] = defaultdict(lambda: deque(maxlen=500))
_llm_call_windows: Dict[str, deque] = defaultdict(lambda: deque(maxlen=100))
_daily_tokens: Dict[str, int] = defaultdict(int)   # user_id → total tokens today
_daily_reset_day: Dict[str, str] = {}


class OperationalGuardrails:
    """
    Enforces execution limits, rate limits, token budgets, and
    resilient retry/failure policies for all NutriAgent operations.
    """

    def __init__(self, config: Optional[OperationalConfig] = None):
        self.config = config or OperationalConfig()
        logger.info("✅ Operational Guardrails initialized")

    # ── Rate Limiting ──────────────────────────────────────────────────────────

    def check_rate_limit(self, user_id: str) -> OperationalResult:
        """Check whether user has exceeded request rate limits."""
        result = OperationalResult(allowed=True)
        now = time.time()

        with _lock:
            window = _request_windows[user_id]
            # Prune entries older than 1 hour
            while window and window[0] < now - 3600:
                window.popleft()

            # Per-minute check
            recent_minute = sum(1 for t in window if t > now - 60)
            if recent_minute >= self.config.MAX_REQUESTS_PER_MINUTE:
                result.allowed = False
                result.violations.append({
                    "type": OperationalViolationType.RATE_LIMIT_EXCEEDED.value,
                    "detail": f"Rate limit: {self.config.MAX_REQUESTS_PER_MINUTE} requests/min exceeded",
                    "retry_after_seconds": 60
                })
                logger.warning(f"[OpGuardrail] Rate limit hit for user '{user_id}'")
                return result

            # Per-hour check
            if len(window) >= self.config.MAX_REQUESTS_PER_HOUR:
                result.allowed = False
                result.violations.append({
                    "type": OperationalViolationType.RATE_LIMIT_EXCEEDED.value,
                    "detail": f"Rate limit: {self.config.MAX_REQUESTS_PER_HOUR} requests/hour exceeded",
                    "retry_after_seconds": 3600
                })
                return result

            window.append(now)

        result.metadata["requests_in_last_minute"] = recent_minute + 1
        return result

    def check_llm_rate_limit(self, user_id: str) -> OperationalResult:
        """Check LLM-specific call rate limit."""
        result = OperationalResult(allowed=True)
        now = time.time()

        with _lock:
            window = _llm_call_windows[user_id]
            while window and window[0] < now - 60:
                window.popleft()

            if len(window) >= self.config.MAX_LLM_CALLS_PER_MINUTE:
                result.allowed = False
                result.violations.append({
                    "type": OperationalViolationType.RATE_LIMIT_EXCEEDED.value,
                    "detail": f"LLM rate limit: {self.config.MAX_LLM_CALLS_PER_MINUTE} calls/min exceeded",
                    "retry_after_seconds": 60
                })
                return result

            window.append(now)
        return result

    # ── Token Limits ───────────────────────────────────────────────────────────

    def check_token_budget(self, user_id: str, estimated_tokens: int) -> OperationalResult:
        """Check whether the token request is within budget."""
        result = OperationalResult(allowed=True)

        if estimated_tokens > self.config.MAX_TOTAL_TOKENS_PER_REQ:
            result.allowed = False
            result.violations.append({
                "type": OperationalViolationType.TOKEN_LIMIT_EXCEEDED.value,
                "detail": f"Request requires ~{estimated_tokens} tokens, limit is {self.config.MAX_TOTAL_TOKENS_PER_REQ}"
            })
            return result

        # Daily budget check
        today = time.strftime("%Y-%m-%d")
        with _lock:
            if _daily_reset_day.get(user_id) != today:
                _daily_tokens[user_id] = 0
                _daily_reset_day[user_id] = today

            projected_cost = (_daily_tokens[user_id] + estimated_tokens) / 1000 * self.config.TOKEN_COST_PER_1K

            if projected_cost >= self.config.MAX_DAILY_BUDGET_USD:
                result.allowed = False
                result.violations.append({
                    "type": OperationalViolationType.BUDGET_EXCEEDED.value,
                    "detail": f"Daily token budget of ${self.config.MAX_DAILY_BUDGET_USD:.2f} exceeded"
                })
                return result

            if projected_cost >= self.config.BUDGET_WARN_THRESHOLD_USD:
                result.warnings.append(f"Approaching daily budget limit: ${projected_cost:.3f} / ${self.config.MAX_DAILY_BUDGET_USD}")

            _daily_tokens[user_id] += estimated_tokens

        result.metadata["estimated_cost_usd"] = round(estimated_tokens / 1000 * self.config.TOKEN_COST_PER_1K, 5)
        return result

    def record_token_usage(self, user_id: str, tokens_used: int):
        """Record actual token usage after an LLM call."""
        today = time.strftime("%Y-%m-%d")
        with _lock:
            if _daily_reset_day.get(user_id) != today:
                _daily_tokens[user_id] = 0
                _daily_reset_day[user_id] = today
            _daily_tokens[user_id] += tokens_used

    def get_token_usage(self, user_id: str) -> Dict:
        today = time.strftime("%Y-%m-%d")
        with _lock:
            if _daily_reset_day.get(user_id) != today:
                return {"tokens_today": 0, "cost_today_usd": 0.0, "budget_remaining_usd": self.config.MAX_DAILY_BUDGET_USD}
            tokens = _daily_tokens[user_id]
        cost = tokens / 1000 * self.config.TOKEN_COST_PER_1K
        return {
            "tokens_today": tokens,
            "cost_today_usd": round(cost, 4),
            "budget_remaining_usd": round(self.config.MAX_DAILY_BUDGET_USD - cost, 4),
            "budget_limit_usd": self.config.MAX_DAILY_BUDGET_USD,
        }

    # ── Execution Time ─────────────────────────────────────────────────────────

    def timed_execute(
        self,
        func: Callable,
        kwargs: Dict,
        timeout: float = None,
        label: str = "operation"
    ) -> OperationalResult:
        """Execute a function with timeout monitoring."""
        limit = timeout or self.config.MAX_AGENT_EXECUTION_TIME
        result = OperationalResult(allowed=True)
        start = time.monotonic()

        try:
            result.result = func(**kwargs)
            elapsed = time.monotonic() - start
            result.metadata["execution_time_s"] = round(elapsed, 3)
            if elapsed > limit * 0.8:
                result.warnings.append(f"{label} took {elapsed:.1f}s (80% of {limit}s limit)")
        except Exception as exc:
            elapsed = time.monotonic() - start
            result.allowed = False
            result.violations.append({
                "type": OperationalViolationType.TIMEOUT.value,
                "detail": f"{label} failed after {elapsed:.1f}s: {type(exc).__name__}: {exc}"
            })

        return result

    # ── Retry Handler ──────────────────────────────────────────────────────────

    def with_retry(
        self,
        func: Callable,
        kwargs: Dict,
        max_retries: Optional[int] = None,
        label: str = "operation"
    ) -> OperationalResult:
        """
        Execute func(**kwargs) with exponential back-off retry.
        Returns the result of the last attempt.
        """
        retries = max_retries if max_retries is not None else self.config.MAX_RETRIES
        delay = self.config.RETRY_BASE_DELAY_SECONDS
        last_error = None

        for attempt in range(retries + 1):
            try:
                val = func(**kwargs)
                return OperationalResult(
                    allowed=True, result=val,
                    metadata={"attempts": attempt + 1}
                )
            except Exception as exc:
                last_error = exc
                if attempt < retries:
                    wait = min(delay * (2 ** attempt), self.config.RETRY_MAX_DELAY_SECONDS)
                    logger.warning(f"[OpGuardrail] {label} attempt {attempt+1} failed: {exc}. Retry in {wait:.1f}s")
                    time.sleep(wait)

        logger.error(f"[OpGuardrail] {label} failed after {retries+1} attempts: {last_error}")
        return OperationalResult(
            allowed=False,
            violations=[{
                "type": OperationalViolationType.RETRY_EXHAUSTED.value,
                "detail": f"{label} failed after {retries+1} attempts: {last_error}"
            }],
            metadata={"attempts": retries + 1}
        )

    # ── Max Iterations ─────────────────────────────────────────────────────────

    def check_iteration_limit(self, iteration: int) -> OperationalResult:
        """Check whether an agent loop has exceeded max allowed iterations."""
        result = OperationalResult(allowed=True, metadata={"iteration": iteration})
        if iteration >= self.config.MAX_AGENT_ITERATIONS:
            result.allowed = False
            result.violations.append({
                "type": OperationalViolationType.MAX_ITERATIONS.value,
                "detail": f"Agent exceeded maximum iterations ({self.config.MAX_AGENT_ITERATIONS})"
            })
            logger.warning(f"[OpGuardrail] Max agent iterations ({self.config.MAX_AGENT_ITERATIONS}) reached")
        return result

    # ── Convenience Decorators ─────────────────────────────────────────────────

    def rate_limited(self, user_id_kwarg: str = "user_id"):
        """Decorator that applies rate limiting based on a user_id kwarg."""
        def decorator(func: Callable):
            @wraps(func)
            def wrapper(*args, **kwargs):
                uid = kwargs.get(user_id_kwarg, "anonymous")
                check = self.check_rate_limit(uid)
                if not check.allowed:
                    raise RuntimeError(
                        f"Rate limit exceeded for user '{uid}': {check.violations}"
                    )
                return func(*args, **kwargs)
            return wrapper
        return decorator
