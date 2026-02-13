"""
Evidence capture for Vera.
Compiles screenshots and test results into evidence packet for AI evaluation.
"""
import base64
import json
from pathlib import Path
from typing import Any, Dict, List


class EvidenceCapture:
    """
    Captures and packages test evidence for AI evaluation.
    """
    
    def __init__(self, evidence_dir: Path):
        self.evidence_dir = evidence_dir
    
    def compile_evidence(
        self,
        task_id: str,
        acceptance_criteria: List[str],
        expected_outcome: Dict[str, Any],
        execution_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Compile all evidence into a packet for AI evaluation.
        """
        screenshots = self._encode_screenshots(
            execution_result.get('screenshots', [])
        )
        
        return {
            "task_id": task_id,
            "acceptance_criteria": acceptance_criteria,
            "expected_outcome": expected_outcome,
            "actual_result": {
                "success": execution_result.get('success', False),
                "errors": execution_result.get('errors', []),
                "step_count": execution_result.get('step_count', 0),
                "duration_seconds": execution_result.get('duration_seconds', 0),
                "screenshots": screenshots,
            },
        }
    
    def _encode_screenshots(
        self,
        screenshots: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Encode screenshots as base64 for API transmission.
        Keeps only the most relevant screenshots to stay within token limits.
        """
        encoded = []
        
        # Prioritize: first, last, and any error screenshots
        priority_names = {'step_1', 'final_state'}
        priority_prefixes = {'error_'}
        
        for ss in screenshots:
            name = ss.get('name', '')
            path = ss.get('path', '')
            
            is_priority = (
                name in priority_names or
                any(name.startswith(p) for p in priority_prefixes)
            )
            
            # Always include priority, limit others
            if is_priority or len(encoded) < 5:
                try:
                    with open(path, 'rb') as f:
                        image_data = f.read()
                    
                    encoded.append({
                        "step": ss.get('step', 0),
                        "name": name,
                        "base64": base64.b64encode(image_data).decode('utf-8'),
                    })
                except Exception as e:
                    encoded.append({
                        "step": ss.get('step', 0),
                        "name": name,
                        "error": str(e),
                    })
        
        return encoded
    
    def save_evidence(
        self,
        task_id: str,
        evidence: Dict[str, Any],
    ) -> Path:
        """
        Save evidence to disk (without base64 images for space).
        Returns path to saved file.
        """
        # Create a copy without base64 data for disk storage
        disk_evidence = evidence.copy()
        if 'actual_result' in disk_evidence:
            disk_evidence['actual_result'] = disk_evidence['actual_result'].copy()
            disk_evidence['actual_result']['screenshots'] = [
                {k: v for k, v in ss.items() if k != 'base64'}
                for ss in disk_evidence['actual_result'].get('screenshots', [])
            ]
        
        evidence_file = self.evidence_dir / f"{task_id}_evidence.json"
        with open(evidence_file, 'w') as f:
            json.dump(disk_evidence, f, indent=2)
        
        return evidence_file
