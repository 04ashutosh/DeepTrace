import json
import os
import re
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional

from .react_agent import (
    AgentStep,
    BasePlanner,
    DeterministicSrePlanner,
    PlannerDecision,
)

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*:\s*", re.IGNORECASE),
    re.compile(r"<\s*/?\s*system\s*>", re.IGNORECASE),
]


def sanitize_untrusted_text(text: str, max_length: int = 500) -> str:
    """Sanitizes untrusted telemetry error strings before inserting into LLM prompts."""
    cleaned = "".join(ch if ch.isprintable() else " " for ch in (text or ""))
    for pattern in _INJECTION_PATTERNS:
        cleaned = pattern.sub("[REDACTED_DIRECTIVE]", cleaned)
    return cleaned.strip()[:max_length]


def _default_http_post(url: str, payload: Dict[str, Any], timeout_sec: float) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        return json.loads(resp.read().decode("utf-8"))


class OllamaReActPlanner(BasePlanner):
    """
    Local-first LLM planner targeting Ollama's /api/chat JSON mode,
    with strict schema/tool guardrails and automatic DeterministicSrePlanner fallback.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout_sec: float = 8.0,
        fallback_planner: Optional[BasePlanner] = None,
        http_post: Optional[Callable[[str, Dict[str, Any], float], Dict[str, Any]]] = None,
    ):
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3.2")
        self.timeout_sec = timeout_sec
        self.fallback_planner = fallback_planner or DeterministicSrePlanner()
        self._http_post = http_post or _default_http_post

    def plan_next(
        self,
        incident_id: str,
        trace_id: str,
        service_name: str,
        error_message: str,
        history: List[AgentStep],
        available_tools: List[Dict[str, Any]],
    ) -> PlannerDecision:
        safe_error = sanitize_untrusted_text(error_message)
        prompt = self._build_prompt(
            incident_id=incident_id,
            trace_id=trace_id,
            service_name=service_name,
            error_message=safe_error,
            history=history,
            available_tools=available_tools,
        )

        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an autonomous SRE incident investigation agent. "
                        "Always respond strictly with valid JSON matching PlannerDecision: "
                        '{"thought": str, "action_tool": str|null, "action_input": dict, "final_conclusion": str|null}.'
                    ),
                },
                {"role": "user", "content": prompt},
            ],
        }

        try:
            response = self._http_post(f"{self.base_url}/api/chat", payload, self.timeout_sec)
            raw_content = response.get("message", {}).get("content", "")
            decision = self._parse_and_validate(raw_content, available_tools)
            if decision is not None:
                return decision
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, Exception):
            pass

        # Resilient fallback when Ollama is offline, times out, or violates guardrails
        return self.fallback_planner.plan_next(
            incident_id=incident_id,
            trace_id=trace_id,
            service_name=service_name,
            error_message=safe_error,
            history=history,
            available_tools=available_tools,
        )

    @staticmethod
    def _build_prompt(
        incident_id: str,
        trace_id: str,
        service_name: str,
        error_message: str,
        history: List[AgentStep],
        available_tools: List[Dict[str, Any]],
    ) -> str:
        tool_names = [t["name"] for t in available_tools]
        recent_steps = [
            {
                "step_type": s.step_type.value,
                "tool_name": s.tool_name,
                "content": s.content[:250],
                "tool_output": s.tool_output_json[:400] if s.tool_output_json else "",
            }
            for s in history[-6:]
        ]
        return json.dumps(
            {
                "incident_id": incident_id,
                "trace_id": trace_id,
                "service_name": service_name,
                "error_message": error_message,
                "available_tools": tool_names,
                "recent_history": recent_steps,
            }
        )

    @staticmethod
    def _parse_and_validate(
        raw_content: str, available_tools: List[Dict[str, Any]]
    ) -> Optional[PlannerDecision]:
        cleaned = raw_content.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)

        try:
            decision = PlannerDecision.model_validate_json(cleaned)
        except Exception:
            return None

        allowed_tools = {t["name"] for t in available_tools}
        if decision.action_tool and decision.action_tool not in allowed_tools:
            return None

        if not decision.action_tool and not decision.final_conclusion:
            return None

        return decision


def create_default_planner() -> BasePlanner:
    """Selects OllamaReActPlanner if DEEPTRACE_USE_OLLAMA=true, otherwise DeterministicSrePlanner."""
    if os.getenv("DEEPTRACE_USE_OLLAMA", "false").lower() == "true":
        return OllamaReActPlanner()
    return DeterministicSrePlanner()
