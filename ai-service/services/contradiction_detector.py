import os
import json
import re
from typing import List, Dict, Any

def analyze_cross_document_contradictions(clauses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Core USP: Group clauses by category, candidate match across distinct documents,
    and evaluate with Gemini AI or intelligent contradiction heuristic engine.
    """
    if len(clauses) < 2:
        return []

    # Step 1: Group clauses by category
    categorized: Dict[str, List[Dict[str, Any]]] = {}
    for c in clauses:
        cat = c.get("category", "OTHER")
        if cat not in categorized:
            categorized[cat] = []
        categorized[cat].append(c)

    findings = []

    # Step 2: Collect candidate pairs per (docA, docB) pair
    pair_batches: Dict[tuple, List[Dict[str, Any]]] = {}
    for cat, items in categorized.items():
        doc_grouped: Dict[str, List[Dict[str, Any]]] = {}
        for item in items:
            d_id = item["documentId"]
            doc_grouped.setdefault(d_id, []).append(item)

        doc_ids = list(doc_grouped.keys())
        if len(doc_ids) < 2:
            continue

        for i in range(len(doc_ids)):
            for j in range(i + 1, len(doc_ids)):
                docA_id, docB_id = doc_ids[i], doc_ids[j]
                key = (docA_id, docB_id)
                for itemA in doc_grouped[docA_id]:
                    for itemB in doc_grouped[docB_id]:
                        pair_batches.setdefault(key, []).append({
                            "category": cat,
                            "clauseA": itemA,
                            "clauseB": itemB
                        })

    # Step 3: Evaluate each document-pair batch (1 Gemini call per document pair, with heuristic fallback)
    for (docA_id, docB_id), batch in pair_batches.items():
        batch_findings = _evaluate_document_pair_batch(batch)
        for finding in batch_findings:
            if finding and finding["classification"] != "NO_SIGNIFICANT_CONFLICT":
                sig = (
                    finding["documentA"]["id"],
                    finding["documentB"]["id"],
                    finding["category"],
                    finding["classification"],
                    finding["explanation"][:120],
                )
                if not any(
                    (
                        f["documentA"]["id"],
                        f["documentB"]["id"],
                        f["category"],
                        f["classification"],
                        f["explanation"][:120],
                    ) == sig
                    for f in findings
                ):
                    findings.append(finding)

    return findings


def _evaluate_document_pair_batch(batch: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Evaluate all candidate clause pairs for a document pair in one batched Gemini call."""
    if not batch:
        return []

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key and api_key != "your_gemini_api_key_here":
        try:
            from services.gemini_client import generate_gemini_content

            pairs_payload = [
                {
                    "pairIndex": idx,
                    "category": p["category"],
                    "docA": p["clauseA"].get("documentName", "Document A"),
                    "clauseA": p["clauseA"]["content"][:600],
                    "docB": p["clauseB"].get("documentName", "Document B"),
                    "clauseB": p["clauseB"]["content"][:600],
                }
                for idx, p in enumerate(batch[:15])
            ]

            prompt = f"""
You are a senior legal contradiction analyst. Evaluate each candidate clause pair independently.
Distinguish:
- POTENTIAL_CONTRADICTION (High direct conflict)
- POTENTIAL_INCONSISTENCY (Medium noticeable difference or ambiguity)
- NO_SIGNIFICANT_CONFLICT (Compatible or separate scope)
- UNCERTAIN (Insufficient detail)

CANDIDATE PAIRS:
{json.dumps(pairs_payload, indent=2)}

Respond ONLY with a valid JSON array (one object per pairIndex):
[
  {{
    "pairIndex": 0,
    "classification": "POTENTIAL_CONTRADICTION",
    "riskLevel": "HIGH",
    "confidence": 0.9,
    "explanation": "Concise explanation",
    "recommendation": "Actionable recommendation"
  }}
]
"""
            raw_text = generate_gemini_content(prompt)
            if raw_text.startswith("```"):
                raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
                raw_text = re.sub(r"\s*```$", "", raw_text)
            parsed = json.loads(raw_text)
            if isinstance(parsed, list):
                results = []
                for item in parsed:
                    idx = item.get("pairIndex", -1)
                    if 0 <= idx < len(batch):
                        p = batch[idx]
                        cA, cB = p["clauseA"], p["clauseB"]
                        results.append({
                            "category": p["category"],
                            "classification": item.get("classification", "NO_SIGNIFICANT_CONFLICT"),
                            "riskLevel": item.get("riskLevel", "LOW"),
                            "confidence": float(item.get("confidence", 0.85)),
                            "documentA": {"id": cA["documentId"], "name": cA.get("documentName", "Document A")},
                            "documentB": {"id": cB["documentId"], "name": cB.get("documentName", "Document B")},
                            "clauseA": {"content": cA["content"], "pageNumber": cA.get("pageNumber", 1)},
                            "clauseB": {"content": cB["content"], "pageNumber": cB.get("pageNumber", 1)},
                            "explanation": item.get("explanation", "Evaluated by Gemini AI."),
                            "recommendation": item.get("recommendation", "Review with legal counsel.")
                        })
                return results
        except Exception as e:
            print(f"[Gemini Batch Contradiction Fallback] {e}")

    return [evaluate_clause_pair(p["clauseA"], p["clauseB"], p["category"]) for p in batch]

def evaluate_clause_pair(clauseA: Dict[str, Any], clauseB: Dict[str, Any], category: str) -> Dict[str, Any]:
    """Evaluate candidate pair using Gemini API or heuristic contradiction rules."""
    textA = clauseA["content"]
    textB = clauseB["content"]
    docA_name = clauseA.get("documentName", "Document A")
    docB_name = clauseB.get("documentName", "Document B")

    api_key = os.getenv("GEMINI_API_KEY", "")
    
    if api_key and api_key != "your_gemini_api_key_here":
        try:
            from services.gemini_client import generate_gemini_content
            
            prompt = f"""
You are a senior legal contradiction analyst. Compare the following two clauses from two different legal documents for category '{category}'.

DOCUMENT A ({docA_name}):
"{textA}"

DOCUMENT B ({docB_name}):
"{textB}"

Task:
Determine if there is a contradiction or inconsistency between these two clauses.
Classification options:
- POTENTIAL_CONTRADICTION (High direct conflict)
- POTENTIAL_INCONSISTENCY (Medium noticeable difference or ambiguity)
- NO_SIGNIFICANT_CONFLICT (Clauses are compatible or cover separate scope)
- UNCERTAIN (Insufficient detail to conclude)

Risk Level options:
- HIGH (Direct clash in legal obligations, durations, or monetary terms)
- MEDIUM (Different operational requirements or timelines)
- LOW (Minor ambiguity or subtle variation)

Respond ONLY in valid JSON format:
{{
  "classification": "POTENTIAL_CONTRADICTION",
  "riskLevel": "HIGH",
  "confidence": 0.92,
  "explanation": "Document A requires customer data retention for 5 years, whereas Document B mandates permanent deletion after 2 years. These obligations directly clash.",
  "recommendation": "Review data lifecycle obligations with legal counsel to harmonize retention schedules across both contracts."
}}
Do not add markdown backticks.
"""
            raw_text = generate_gemini_content(prompt)
            if raw_text.startswith("```"):
                raw_text = re.sub(r"^```[a-zA-Z]*\n", "", raw_text)
                raw_text = re.sub(r"\n```$", "", raw_text)
                
            res = json.loads(raw_text)
            
            return {
                "category": category,
                "classification": res.get("classification", "POTENTIAL_INCONSISTENCY"),
                "riskLevel": res.get("riskLevel", "MEDIUM"),
                "confidence": float(res.get("confidence", 0.88)),
                "documentA": {"id": clauseA["documentId"], "name": docA_name},
                "documentB": {"id": clauseB["documentId"], "name": docB_name},
                "clauseA": {"content": textA, "pageNumber": clauseA.get("pageNumber", 1)},
                "clauseB": {"content": textB, "pageNumber": clauseB.get("pageNumber", 1)},
                "explanation": res.get("explanation", "Potential inconsistency detected between document terms."),
                "recommendation": res.get("recommendation", "Review clauses with legal counsel.")
            }
        except Exception as e:
            print(f"[Gemini Contradiction Warning] API call failed: {e}. Falling back to heuristic contradiction engine.")

    # Smart Heuristic Fallback Contradiction Engine
    return evaluate_pair_heuristic(clauseA, clauseB, category)

def evaluate_pair_heuristic(clauseA: Dict[str, Any], clauseB: Dict[str, Any], category: str) -> Dict[str, Any]:
    """Smart heuristic contradiction analysis based on numeric, temporal, and semantic pattern clashes."""
    textA = clauseA["content"].lower()
    textB = clauseB["content"].lower()

    # Pattern 1: Data Retention & Deletion Clash (e.g. 5 years vs 2 years)
    if category in ["DATA_RETENTION", "DATA_PRIVACY"]:
        numsA = re.findall(r'\b\d+\b', textA)
        numsB = re.findall(r'\b\d+\b', textB)
        
        has_retain_A = "retain" in textA or "keep" in textA or "store" in textA
        has_delete_B = "delete" in textB or "destroy" in textB or "erase" in textB
        
        if (has_retain_A and (has_delete_B or "delete" in textB)) and numsA != numsB:
            return {
                "category": category,
                "classification": "POTENTIAL_CONTRADICTION",
                "riskLevel": "HIGH",
                "confidence": 0.94,
                "documentA": {"id": clauseA["documentId"], "name": clauseA.get("documentName", "Document A")},
                "documentB": {"id": clauseB["documentId"], "name": clauseB.get("documentName", "Document B")},
                "clauseA": {"content": clauseA["content"], "pageNumber": clauseA.get("pageNumber", 1)},
                "clauseB": {"content": clauseB["content"], "pageNumber": clauseB.get("pageNumber", 1)},
                "explanation": f"Document A specifies a data retention/storage requirement of {' '.join(numsA)} years/period, whereas Document B requires data deletion after {' '.join(numsB)} years. Compliance with both is impossible.",
                "recommendation": "Harmonize data retention and deletion schedules across both agreements with your data privacy officer."
            }

    # Pattern 2: Payment Days Inconsistency (e.g. 30 days vs 60 days)
    if category == "PAYMENT":
        daysA = re.findall(r'(\d+)\s*days?', textA)
        daysB = re.findall(r'(\d+)\s*days?', textB)
        
        if daysA and daysB and daysA[0] != daysB[0]:
            return {
                "category": category,
                "classification": "POTENTIAL_INCONSISTENCY",
                "riskLevel": "MEDIUM",
                "confidence": 0.89,
                "documentA": {"id": clauseA["documentId"], "name": clauseA.get("documentName", "Document A")},
                "documentB": {"id": clauseB["documentId"], "name": clauseB.get("documentName", "Document B")},
                "clauseA": {"content": clauseA["content"], "pageNumber": clauseA.get("pageNumber", 1)},
                "clauseB": {"content": clauseB["content"], "pageNumber": clauseB.get("pageNumber", 1)},
                "explanation": f"Document A mandates payment completion within {daysA[0]} days, whereas Document B specifies {daysB[0]} days. This creates ambiguity regarding payment deadlines.",
                "recommendation": "Clarify invoice payment terms and grace periods in a binding addendum."
            }

    # Default heuristic comparison
    return {
        "category": category,
        "classification": "NO_SIGNIFICANT_CONFLICT",
        "riskLevel": "LOW",
        "confidence": 0.70,
        "documentA": {"id": clauseA["documentId"], "name": clauseA.get("documentName", "Document A")},
        "documentB": {"id": clauseB["documentId"], "name": clauseB.get("documentName", "Document B")},
        "clauseA": {"content": clauseA["content"], "pageNumber": clauseA.get("pageNumber", 1)},
        "clauseB": {"content": clauseB["content"], "pageNumber": clauseB.get("pageNumber", 1)},
        "explanation": "No direct legal obligation conflict detected between these clause texts.",
        "recommendation": "No immediate legal action required."
    }
