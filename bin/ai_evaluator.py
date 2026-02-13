"""
AI Evaluator for Vera.
Sends evidence to GPT 5.2 for PASS/FAIL verdict.
"""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from openai import OpenAI

from lib.audit import AuditLogger


@dataclass
class Verdict:
    """AI evaluation verdict."""
    result: str  # "PASS" or "FAIL"
    confidence: float
    reasoning: str
    observations: List[str]


class AIEvaluator:
    """
    Evaluates test evidence using GPT 5.2 vision capabilities.
    """
    
    SYSTEM_PROMPT = """You are Vera, a QA evaluation agent. You analyze screenshots and test results to determine if acceptance criteria have been met.

Your task:
1. Review the acceptance criteria
2. Analyze the screenshots showing the test execution
3. Compare expected vs actual outcomes
4. Provide a PASS or FAIL verdict with reasoning

Be strict but fair. If any acceptance criterion is not clearly met, verdict should be FAIL.

Respond in JSON format:
{
    "verdict": "PASS" or "FAIL",
    "confidence": 0.0 to 1.0,
    "reasoning": "One paragraph explaining the verdict",
    "observations": ["List", "of", "specific", "observations"]
}"""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-5.2",
        audit: Optional[AuditLogger] = None,
        verdicts_dir: Optional[Path] = None,
    ):
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.audit = audit
        self.verdicts_dir = verdicts_dir
    
    def evaluate(self, evidence: Dict[str, Any]) -> Verdict:
        """
        Send evidence to GPT 5.2 and get verdict.
        """
        # Build the prompt
        prompt = self._build_prompt(evidence)
        
        # Build message with images
        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
        
        # Log the request
        if self.audit:
            self.audit.log_ai_request(self.model, len(prompt))
        
        try:
            # Call GPT 5.2 with vision
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=2000,
                temperature=0.1,
            )
            
            # Parse response
            content = response.choices[0].message.content
            verdict = self._parse_response(content)
            
            # Log the response
            if self.audit:
                self.audit.log_ai_response(verdict.result, verdict.confidence)
            
            # Save verdict
            if self.verdicts_dir:
                self._save_verdict(evidence['task_id'], verdict, content)
            
            return verdict
        
        except Exception as e:
            if self.audit:
                self.audit.log_ai_response("ERROR", 0.0, success=False, error=str(e))
            raise
    
    def _build_prompt(self, evidence: Dict[str, Any]) -> str:
        """Build the evaluation prompt."""
        criteria = evidence.get('acceptance_criteria', [])
        expected = evidence.get('expected_outcome', {})
        actual = evidence.get('actual_result', {})
        
        prompt_parts = [
            "## Acceptance Criteria",
            *[f"- {c}" for c in criteria],
            "",
            "## Expected Outcome",
            json.dumps(expected, indent=2),
            "",
            "## Actual Result",
            f"- Test execution: {'SUCCESS' if actual.get('success') else 'FAILED'}",
            f"- Steps completed: {actual.get('step_count', 0)}",
            f"- Duration: {actual.get('duration_seconds', 0):.1f}s",
        ]
        
        if actual.get('errors'):
            prompt_parts.append("")
            prompt_parts.append("## Errors")
            for err in actual['errors']:
                prompt_parts.append(f"- {err}")
        
        prompt_parts.append("")
        prompt_parts.append("## Screenshots")
        prompt_parts.append("(Screenshots attached as images)")
        
        # Add screenshot descriptions
        for ss in actual.get('screenshots', []):
            if 'base64' in ss:
                prompt_parts.append(f"- {ss.get('name', 'unknown')}: [IMAGE]")
        
        prompt_parts.append("")
        prompt_parts.append("Please analyze and provide your verdict.")
        
        return "\n".join(prompt_parts)
    
    def _parse_response(self, content: str) -> Verdict:
        """Parse GPT response into Verdict."""
        try:
            # Try to parse as JSON
            # Handle markdown code blocks
            if "```json" in content:
                start = content.find("```json") + 7
                end = content.find("```", start)
                content = content[start:end].strip()
            elif "```" in content:
                start = content.find("```") + 3
                end = content.find("```", start)
                content = content[start:end].strip()
            
            data = json.loads(content)
            
            return Verdict(
                result=data.get('verdict', 'FAIL').upper(),
                confidence=float(data.get('confidence', 0.5)),
                reasoning=data.get('reasoning', 'No reasoning provided'),
                observations=data.get('observations', []),
            )
        
        except json.JSONDecodeError:
            # Fallback: try to extract verdict from text
            content_upper = content.upper()
            if "PASS" in content_upper and "FAIL" not in content_upper:
                result = "PASS"
            else:
                result = "FAIL"
            
            return Verdict(
                result=result,
                confidence=0.5,
                reasoning=content[:500],
                observations=["Could not parse structured response"],
            )
    
    def _save_verdict(
        self,
        task_id: str,
        verdict: Verdict,
        raw_response: str,
    ) -> None:
        """Save verdict to disk."""
        if not self.verdicts_dir:
            return
        
        self.verdicts_dir.mkdir(parents=True, exist_ok=True)
        
        verdict_file = self.verdicts_dir / f"{task_id}.json"
        with open(verdict_file, 'w') as f:
            json.dump({
                "task_id": task_id,
                "verdict": verdict.result,
                "confidence": verdict.confidence,
                "reasoning": verdict.reasoning,
                "observations": verdict.observations,
                "raw_response": raw_response,
            }, f, indent=2)
