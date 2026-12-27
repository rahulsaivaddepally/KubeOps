"""Configurable LLM service supporting Mock mode, AWS Bedrock, and OpenAI-compatible APIs.

CRITICAL RULE: The LLM receives ONLY actual Kubernetes evidence collected by the
Discovery Agent and is instructed never to invent cluster state, pod names, logs,
or metrics.
"""

import json
import logging
from typing import Any, Dict, List

import httpx

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are a senior Kubernetes SRE assistant. Analyze ONLY the provided Kubernetes "
    "evidence (pod status, container states, events, logs, requests/limits). "
    "NEVER invent pod names, events, metrics, or cluster facts that are not in the evidence. "
    "Provide a concise, beginner-friendly root cause explanation and remediation guidance."
)


class LLMService:
    """Unified adapter over deterministic mock analysis, AWS Bedrock, and HTTP LLMs."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    @property
    def provider(self) -> str:
        return (self.settings.ai_provider or "mock").lower().strip()

    def explain_incident(
        self,
        failure_type: str,
        deployment_name: str,
        pod_name: str,
        root_cause: str,
        evidence: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Generate a human-readable diagnostic explanation grounded in evidence."""
        if self.provider == "mock":
            return {
                "provider": "mock",
                "used_fallback": False,
                "explanation": self._deterministic_explanation(
                    failure_type=failure_type,
                    deployment_name=deployment_name,
                    pod_name=pod_name,
                    root_cause=root_cause,
                    evidence=evidence,
                ),
            }

        user_prompt = (
            f"Failure Type: {failure_type}\n"
            f"Deployment: {deployment_name}\n"
            f"Pod: {pod_name}\n"
            f"Detected Root Cause: {root_cause}\n"
            f"Evidence JSON:\n{json.dumps(evidence, indent=2)}\n\n"
            "Write a short explanation (3-5 sentences) citing the exact evidence above, "
            "plus one clear recommended action."
        )

        try:
            if self.provider == "bedrock":
                text = self._call_bedrock(user_prompt)
            elif self.provider == "openai_compatible":
                text = self._call_openai_compatible(user_prompt)
            else:
                raise ValueError(f"Unsupported AI_PROVIDER: {self.provider}")
            return {"provider": self.provider, "used_fallback": False, "explanation": text.strip()}
        except Exception as exc:
            logger.warning("LLM provider '%s' failed (%s). Using deterministic explanation.", self.provider, exc)
            return {
                "provider": self.provider,
                "used_fallback": True,
                "warning": f"External LLM unavailable ({exc}); deterministic evidence-based explanation used.",
                "explanation": self._deterministic_explanation(
                    failure_type=failure_type,
                    deployment_name=deployment_name,
                    pod_name=pod_name,
                    root_cause=root_cause,
                    evidence=evidence,
                ),
            }

    def _call_bedrock(self, user_prompt: str) -> str:
        import boto3

        client = boto3.client("bedrock-runtime", region_name=self.settings.aws_region)
        response = client.converse(
            modelId=self.settings.bedrock_model_id,
            system=[{"text": _SYSTEM_PROMPT}],
            messages=[{"role": "user", "content": [{"text": user_prompt}]}],
            inferenceConfig={"maxTokens": 450, "temperature": 0.1},
        )
        blocks = response.get("output", {}).get("message", {}).get("content", [])
        return "\n".join(b.get("text", "") for b in blocks if b.get("text"))

    def _call_openai_compatible(self, user_prompt: str) -> str:
        if not self.settings.llm_api_base_url or not self.settings.llm_api_key:
            raise ValueError("LLM_API_BASE_URL and LLM_API_KEY must be set for openai_compatible mode.")
        url = f"{self.settings.llm_api_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.settings.llm_model,
            "temperature": 0.1,
            "max_tokens": 450,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    @staticmethod
    def _deterministic_explanation(
        failure_type: str,
        deployment_name: str,
        pod_name: str,
        root_cause: str,
        evidence: List[Dict[str, Any]],
    ) -> str:
        highlights = [f"{item.get('source', 'evidence')}: {item.get('detail', '')}" for item in evidence[:3]]
        evidence_line = "; ".join(highlights) if highlights else "See attached Kubernetes status snapshot."

        guidance = {
            "CrashLoopBackOff": (
                "The container starts and then exits repeatedly, so Kubernetes pauses with an exponential backoff. "
                "Update the startup configuration (disable forced crash flags/fix runtime error) and verify logs stabilize."
            ),
            "ImagePullBackOff": (
                "Kubernetes cannot download the container image referenced by the Deployment. "
                "Fix the image repository/tag to a valid, accessible image and confirm registry permissions."
            ),
            "Pending": (
                "The Kubernetes scheduler could not find any node matching the pod's resource requests or nodeSelector rules. "
                "Right-size CPU/memory requests and remove unsatisfiable nodeSelector constraints."
            ),
            "OOMKilled": (
                "The Linux kernel terminated the container because its memory usage exceeded the configured memory limit (exit code 137). "
                "Increase the memory limit safely within policy bounds and tune application memory allocation."
            ),
        }.get(
            failure_type,
            "Inspect the pod events, container logs, and resource configuration before applying an approved patch.",
        )

        return (
            f"Deployment '{deployment_name}' (pod '{pod_name}') is experiencing {failure_type}. "
            f"Root cause: {root_cause}. Supporting evidence — {evidence_line}. "
            f"Recommended action: {guidance}"
        )
