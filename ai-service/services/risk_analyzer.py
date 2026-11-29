import os
import re
import json
from typing import List, Dict, Any, Optional

STANDARD_CLAUSES = [
    {
        "name": "Confidentiality",
        "keywords": [r"confidential", r"non-disclosure", r"nda", r"proprietary information"],
        "whyItMatters": "Protects sensitive business, technical, and client information from unauthorized disclosure.",
        "importanceByType": {"NDA": "HIGH", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "GENERAL": "HIGH"}
    },
    {
        "name": "Termination",
        "keywords": [r"terminate", r"termination", r"cancel", r"cancellation", r"notice period"],
        "whyItMatters": "Defines how either party can exit the agreement, required notice periods, and cure rights.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "GENERAL": "HIGH"}
    },
    {
        "name": "Indemnification",
        "keywords": [r"indemnify", r"indemnification", r"hold harmless", r"defend against"],
        "whyItMatters": "Allocates financial responsibility for third-party claims, IP infringement, or negligence.",
        "importanceByType": {"NDA": "LOW", "EMPLOYMENT": "LOW", "SERVICE": "HIGH", "SAAS": "HIGH", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Limitation of Liability",
        "keywords": [r"limitation of liability", r"aggregate liability", r"consequential damages", r"liability cap", r"shall not be liable"],
        "whyItMatters": "Caps maximum financial exposure in case of breach or damages; absence can leave a party with unlimited liability.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "LOW", "SERVICE": "HIGH", "SAAS": "HIGH", "GENERAL": "HIGH"}
    },
    {
        "name": "Dispute Resolution",
        "keywords": [r"dispute", r"arbitration", r"mediation", r"litigation", r"jurisdiction"],
        "whyItMatters": "Establishes the mechanism (arbitration, mediation, or courts) for resolving conflicts efficiently.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "MEDIUM", "SERVICE": "MEDIUM", "SAAS": "MEDIUM", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Governing Law",
        "keywords": [r"governing law", r"laws of", r"construed in accordance", r"state of"],
        "whyItMatters": "Specifies which jurisdiction's laws govern interpretation and enforcement of the contract.",
        "importanceByType": {"NDA": "HIGH", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "GENERAL": "HIGH"}
    },
    {
        "name": "Payment Terms",
        "keywords": [r"payment", r"invoice", r"fee", r"compensation", r"salary", r"net-\d+", r"billing"],
        "whyItMatters": "Clarifies pricing, invoicing schedules, due dates, and late payment remedies.",
        "importanceByType": {"NDA": "LOW", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Intellectual Property Rights",
        "keywords": [r"intellectual property", r"copyright", r"patent", r"trademark", r"work for hire", r"ownership"],
        "whyItMatters": "Determines who owns deliverables, pre-existing IP, and derivative works created under the contract.",
        "importanceByType": {"NDA": "LOW", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Data Protection",
        "keywords": [r"data protection", r"gdpr", r"ccpa", r"personal data", r"privacy", r"security"],
        "whyItMatters": "Ensures compliance with privacy laws and defines obligations for handling personal or regulated data.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "MEDIUM", "SERVICE": "HIGH", "SAAS": "HIGH", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Force Majeure",
        "keywords": [r"force majeure", r"act of god", r"beyond.*reasonable control", r"natural disaster"],
        "whyItMatters": "Excuses performance delays or failures caused by extraordinary, unforeseeable events.",
        "importanceByType": {"NDA": "LOW", "EMPLOYMENT": "LOW", "SERVICE": "MEDIUM", "SAAS": "MEDIUM", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Renewal and Expiry",
        "keywords": [r"renewal", r"auto-renew", r"term of this agreement", r"expire", r"expiration", r"initial term"],
        "whyItMatters": "Prevents unintended automatic renewals or ambiguous contract end dates.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "LOW", "SERVICE": "MEDIUM", "SAAS": "HIGH", "GENERAL": "MEDIUM"}
    }
]


def detect_contract_type(text: str, document_name: str = "") -> str:
    """
    Weighted multi-indicator contract type classification.
    Prevents service/SaaS/employment agreements from being misclassified as NDA
    solely because they include a standard confidentiality clause.
    """
    combined = f"{document_name} {text[:4000]}".lower()
    scores = {
        "NDA": 0,
        "EMPLOYMENT": 0,
        "SAAS": 0,
        "MSA": 0,
        "SERVICE": 0,
    }

    indicators = {
        "NDA": [("non-disclosure", 4), ("nda", 4), ("mutual confidentiality", 4), ("receiving party", 2), ("disclosing party", 2)],
        "EMPLOYMENT": [("employment agreement", 5), ("offer letter", 5), ("employee", 2), ("salary", 3), ("wages", 3), ("benefits", 2)],
        "SAAS": [("saas", 5), ("software as a service", 5), ("subscription", 3), ("cloud service", 3), ("uptime", 2), ("license fee", 2)],
        "MSA": [("master services agreement", 5), ("master service agreement", 5), ("statement of work", 3), ("sow", 2)],
        "SERVICE": [("service agreement", 5), ("services", 2), ("deliverables", 3), ("consulting", 3), ("vendor", 2), ("invoice", 2), ("payment", 2)],
    }

    for ctype, pairs in indicators.items():
        for kw, weight in pairs:
            if kw in combined:
                scores[ctype] += weight

    best_type = max(scores, key=scores.get)
    if scores[best_type] < 3:
        return "GENERAL"
    return best_type


def _extract_section_ref(text: str) -> str:
    match = re.search(r"(Section\s+\d+(?:\.\d+)*|Article\s+[IVX\d]+|Clause\s+\d+(?:\.\d+)*)", text, re.IGNORECASE)
    return match.group(1) if match else "Unnumbered Clause"


def analyze_missing_clauses(clauses: List[Dict[str, Any]], full_text: str, contract_type: str) -> List[Dict[str, Any]]:
    results = []
    text_lower = full_text.lower()

    for spec in STANDARD_CLAUSES:
        importance = spec["importanceByType"].get(contract_type, "MEDIUM")
        found_page = None
        found_excerpt = None
        match_count = 0

        for c in clauses:
            c_text = c.get("content", "")
            c_lower = c_text.lower()
            if any(re.search(kw, c_lower) for kw in spec["keywords"]):
                match_count += 1
                if found_page is None:
                    found_page = c.get("pageNumber", 1)
                    found_excerpt = c_text[:180] + ("..." if len(c_text) > 180 else "")

        if match_count == 0 and any(re.search(kw, text_lower) for kw in spec["keywords"]):
            status = "UNCLEAR"
            why = f"Keywords related to {spec['name']} appear in the text, but no dedicated structured clause was isolated. {spec['whyItMatters']}"
        elif match_count > 0:
            status = "PRESENT"
            why = f"{spec['name']} is addressed in the agreement. {spec['whyItMatters']}"
        else:
            status = "MISSING"
            if importance == "LOW":
                why = f"Not detected, which is often acceptable for a {contract_type} agreement, though worth confirming if needed. {spec['whyItMatters']}"
            else:
                why = f"Not detected in this {contract_type} agreement. {spec['whyItMatters']}"

        results.append({
            "clauseName": spec["name"],
            "status": status,
            "importance": importance,
            "whyItMatters": why,
            "foundInPage": found_page,
            "foundExcerpt": found_excerpt
        })

    return results


def _heuristic_risk_analysis(clauses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    findings = []
    risk_rules = [
        {
            "pattern": r"unlimited liability|without limitation|uncapped liability|no limit on liability",
            "level": "CRITICAL",
            "title": "Uncapped / Unlimited Liability Exposure",
            "whyRisky": "The clause exposes a party to unlimited financial liability without a monetary cap.",
            "consequences": "A single breach or third-party claim could result in catastrophic, unbounded financial damages.",
            "recommendation": "Negotiate a mutual limitation of liability cap (e.g., 12 months of fees paid) and exclude consequential damages."
        },
        {
            "pattern": r"sole discretion|at any time without cause|without prior notice|immediate termination without notice",
            "level": "HIGH",
            "title": "Unilateral Termination / Sole Discretion Right",
            "whyRisky": "Grants one party unilateral power to terminate or modify obligations without notice or cause.",
            "consequences": "Creates operational instability and leaves the other party with no cure period or transition protection.",
            "recommendation": "Require mutual written notice (e.g., 30 days) and a reasonable cure period for material breaches."
        },
        {
            "pattern": r"indemnify.*all claims|hold harmless.*any and all",
            "level": "HIGH",
            "title": "Broad One-Sided Indemnification",
            "whyRisky": "Broadly requires indemnification for all claims without fault-based qualifiers or caps.",
            "consequences": "May force one party to cover legal costs and damages even when partially caused by the other party.",
            "recommendation": "Limit indemnification to third-party claims arising from gross negligence, willful misconduct, or IP infringement."
        },
        {
            "pattern": r"auto-renew|automatically renew",
            "level": "MEDIUM",
            "title": "Automatic Renewal Lock-In",
            "whyRisky": "Contract renews automatically unless cancelled within a specific window.",
            "consequences": "Risk of unwanted multi-year lock-in if the cancellation deadline is missed.",
            "recommendation": "Add a calendar reminder or request written confirmation prior to renewal."
        },
        {
            "pattern": r"late.*interest|1\.5% per month|penalty|liquidated damages",
            "level": "MEDIUM",
            "title": "Late Payment Interest / Penalty Clause",
            "whyRisky": "Imposes compounding financial penalties or interest on delayed invoices.",
            "consequences": "Increases total cost if administrative or banking delays occur.",
            "recommendation": "Ensure a grace period (e.g., 10–15 days) and cap interest to the maximum permitted by law."
        }
    ]

    for c in clauses:
        content = c.get("content", "")
        if not content.strip():
            continue
        page_num = int(c.get("pageNumber", 1))
        category = c.get("category", "OTHER")
        section_ref = _extract_section_ref(content)
        matched = False

        for rule in risk_rules:
            if re.search(rule["pattern"], content, re.IGNORECASE):
                findings.append({
                    "clauseCategory": category,
                    "riskLevel": rule["level"],
                    "title": rule["title"],
                    "whyRisky": rule["whyRisky"],
                    "possibleConsequences": rule["consequences"],
                    "sectionReference": section_ref,
                    "pageNumber": page_num,
                    "originalClauseText": content,
                    "recommendation": rule["recommendation"],
                    "isOrdinaryLanguage": False
                })
                matched = True
                break

        if not matched and len(findings) < 12:
            # Mark as ordinary contractual language (LOW) only if needed, or skip if we want clean risk focus
            pass

    return findings


def analyze_document_risk(
    documentId: str,
    documentName: str,
    clauses: List[Dict[str, Any]],
    full_text: str = ""
) -> Dict[str, Any]:
    if not full_text:
        full_text = "\n\n".join([c.get("content", "") for c in clauses])

    contract_type = detect_contract_type(full_text, documentName)
    missing_clauses = analyze_missing_clauses(clauses, full_text, contract_type)

    risk_findings: List[Dict[str, Any]] = []
    api_key = os.getenv("GEMINI_API_KEY", "")

    if api_key and api_key != "your_gemini_api_key_here" and clauses:
        try:
            from services.gemini_client import generate_gemini_content
            clauses_payload = [
                {
                    "index": idx,
                    "category": c.get("category", "OTHER"),
                    "pageNumber": c.get("pageNumber", 1),
                    "content": c.get("content", "")[:1000]
                }
                for idx, c in enumerate(clauses[:25])
            ]

            prompt = f"""
You are a senior legal risk analyst. Analyze the following extracted clauses from a {contract_type} contract ("{documentName}").
Identify ONLY genuine legal/commercial risks. Distinguish actual risks from ordinary, standard contractual language.
CRITICAL RULE: Never fabricate page numbers or clause text. Use the exact "pageNumber" and exact "content" from the input clauses.

CLAUSES:
{json.dumps(clauses_payload, indent=2)}

Return ONLY a valid JSON array of risk objects:
[
  {{
    "clauseIndex": 0,
    "riskLevel": "CRITICAL" | "HIGH" | "MEDIUM" | "LOW",
    "title": "Short descriptive title",
    "whyRisky": "Clear explanation of why this clause is risky",
    "possibleConsequences": "Potential legal or financial consequences",
    "sectionReference": "Section X.Y or Unnumbered Clause",
    "recommendation": "Practical recommendation for legal review",
    "isOrdinaryLanguage": false
  }}
]
If no significant risks exist, return [].
"""
            raw = generate_gemini_content(prompt)
            if raw.startswith("```"):
                raw = re.sub(r"^```(?:json)?\s*", "", raw)
                raw = re.sub(r"\s*```$", "", raw)
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                for item in parsed:
                    idx = item.get("clauseIndex", 0)
                    if 0 <= idx < len(clauses):
                        src = clauses[idx]
                        lvl = str(item.get("riskLevel", "MEDIUM")).upper()
                        if lvl not in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
                            lvl = "MEDIUM"
                        risk_findings.append({
                            "clauseCategory": src.get("category", "OTHER"),
                            "riskLevel": lvl,
                            "title": item.get("title", "Identified Contractual Risk"),
                            "whyRisky": item.get("whyRisky", ""),
                            "possibleConsequences": item.get("possibleConsequences", ""),
                            "sectionReference": item.get("sectionReference") or _extract_section_ref(src.get("content", "")),
                            "pageNumber": int(src.get("pageNumber", 1)),
                            "originalClauseText": src.get("content", ""),
                            "recommendation": item.get("recommendation", "Review with legal counsel."),
                            "isOrdinaryLanguage": bool(item.get("isOrdinaryLanguage", False))
                        })
        except Exception as e:
            print(f"[Risk Analyzer Gemini Fallback] {e}")
            risk_findings = _heuristic_risk_analysis(clauses)
    else:
        risk_findings = _heuristic_risk_analysis(clauses)

    dist = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for f in risk_findings:
        lvl = f["riskLevel"]
        if lvl in dist:
            dist[lvl] += 1

    if dist["CRITICAL"] > 0:
        overall = "CRITICAL"
    elif dist["HIGH"] > 0:
        overall = "HIGH"
    elif dist["MEDIUM"] > 0:
        overall = "MEDIUM"
    else:
        overall = "LOW"

    return {
        "success": True,
        "documentId": documentId,
        "contractType": contract_type,
        "overallRiskLevel": overall,
        "riskDistribution": dist,
        "riskFindings": risk_findings,
        "missingClauses": missing_clauses
    }
