import os
import re
import json
from difflib import SequenceMatcher
from typing import List, Dict, Any

def _normalize_for_diff(text: str) -> str:
    """Normalize whitespace and punctuation so formatting-only changes are ignored."""
    return re.sub(r"\s+", " ", (text or "").strip()).lower()


def _assess_risk_impact(v1_text: str, v2_text: str, category: str) -> (str, str):
    combined = f"{v1_text or ''} {v2_text or ''}".lower()
    if any(k in combined for k in ["liability", "indemnif", "unlimited", "cap", "damages"]):
        return "HIGH", "Changes to liability or indemnification directly alter financial risk exposure."
    if any(k in combined for k in ["terminat", "notice", "cancel", "breach"]):
        return "HIGH", "Modifications to termination rights or notice periods affect exit flexibility."
    if any(k in combined for k in ["payment", "fee", "invoice", "$", "usd", "net-", "interest"]):
        return "MEDIUM", "Changes to payment amounts, deadlines, or penalties impact commercial terms."
    if any(k in combined for k in ["confidential", "data", "privacy", "retention", "gdpr"]):
        return "MEDIUM", "Changes to confidentiality or data obligations affect compliance posture."
    return "LOW", "Substantive wording adjustment; verify alignment with commercial intent."


def compare_contract_versions(
    documentNameV1: str,
    clausesV1: List[Dict[str, Any]],
    documentNameV2: str,
    clausesV2: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Compare two versions of a contract (V1 vs V2).
    Detects ADDED, REMOVED, and MODIFIED clauses while ignoring formatting-only changes.
    """
    changes: List[Dict[str, Any]] = []
    used_v2 = set()

    for c1 in clausesV1:
        t1 = c1.get("content", "")
        n1 = _normalize_for_diff(t1)
        if not n1:
            continue

        best_idx = -1
        best_ratio = 0.0
        for idx2, c2 in enumerate(clausesV2):
            if idx2 in used_v2:
                continue
            n2 = _normalize_for_diff(c2.get("content", ""))
            if not n2:
                continue
            if n1 == n2:
                best_idx = idx2
                best_ratio = 1.0
                break
            ratio = SequenceMatcher(None, n1, n2).ratio()
            # Boost if same category (cap at 0.98 so only exact normalized matches are >= 0.99)
            if c1.get("category") == c2.get("category"):
                ratio = min(0.98, ratio + 0.1)
            if ratio > best_ratio:
                best_ratio = ratio
                best_idx = idx2

        if best_idx != -1 and best_ratio >= 0.99:
            # Identical (or formatting-only difference) -> ignore
            used_v2.add(best_idx)
            continue
        elif best_idx != -1 and best_ratio >= 0.55:
            used_v2.add(best_idx)
            c2 = clausesV2[best_idx]
            risk_impact, risk_expl = _assess_risk_impact(t1, c2.get("content", ""), c1.get("category", "OTHER"))
            changes.append({
                "changeType": "MODIFIED",
                "category": c2.get("category", c1.get("category", "OTHER")),
                "title": f"Modified {c2.get('category', 'Clause').replace('_', ' ').title()} Clause",
                "v1Text": t1,
                "v2Text": c2.get("content", ""),
                "v1Page": int(c1.get("pageNumber", 1)),
                "v2Page": int(c2.get("pageNumber", 1)),
                "substantiveSummary": "Substantive terms or obligations were updated between Version 1 and Version 2.",
                "riskImpact": risk_impact,
                "riskExplanation": risk_expl
            })
        else:
            risk_impact, risk_expl = _assess_risk_impact(t1, "", c1.get("category", "OTHER"))
            changes.append({
                "changeType": "REMOVED",
                "category": c1.get("category", "OTHER"),
                "title": f"Removed {c1.get('category', 'Clause').replace('_', ' ').title()} Clause",
                "v1Text": t1,
                "v2Text": None,
                "v1Page": int(c1.get("pageNumber", 1)),
                "v2Page": None,
                "substantiveSummary": "This clause was present in Version 1 but removed from Version 2.",
                "riskImpact": risk_impact,
                "riskExplanation": risk_expl
            })

    for idx2, c2 in enumerate(clausesV2):
        if idx2 in used_v2:
            continue
        t2 = c2.get("content", "")
        if not _normalize_for_diff(t2):
            continue
        risk_impact, risk_expl = _assess_risk_impact("", t2, c2.get("category", "OTHER"))
        changes.append({
            "changeType": "ADDED",
            "category": c2.get("category", "OTHER"),
            "title": f"Added {c2.get('category', 'Clause').replace('_', ' ').title()} Clause",
            "v1Text": None,
            "v2Text": t2,
            "v1Page": None,
            "v2Page": int(c2.get("pageNumber", 1)),
            "substantiveSummary": "New clause introduced in Version 2.",
            "riskImpact": risk_impact,
            "riskExplanation": risk_expl
        })

    summary = {
        "added": sum(1 for ch in changes if ch["changeType"] == "ADDED"),
        "removed": sum(1 for ch in changes if ch["changeType"] == "REMOVED"),
        "modified": sum(1 for ch in changes if ch["changeType"] == "MODIFIED"),
        "totalChanges": len(changes)
    }

    return {
        "success": True,
        "documentNameV1": documentNameV1,
        "documentNameV2": documentNameV2,
        "summary": summary,
        "changes": changes
    }
