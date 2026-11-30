import os
import re
import json
from typing import List, Dict, Any, Optional

STANDARD_CLAUSES = [
    {
        "name": "Confidentiality",
        "keywords": [r"confidential", r"non-disclosure", r"nda", r"proprietary information"],
        "whyItMatters": "Protects sensitive business, technical, and client information from unauthorized disclosure.",
        "importanceByType": {"NDA": "HIGH", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "MSA": "HIGH", "GENERAL": "HIGH"}
    },
    {
        "name": "Termination",
        "keywords": [r"terminate", r"termination", r"cancel", r"cancellation", r"notice period"],
        "whyItMatters": "Defines how either party can exit the agreement, required notice periods, and cure rights.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "MSA": "HIGH", "GENERAL": "HIGH"}
    },
    {
        "name": "Indemnification",
        "keywords": [r"indemnify", r"indemnification", r"hold harmless", r"defend against"],
        "whyItMatters": "Allocates financial responsibility for third-party claims, IP infringement, or negligence.",
        "importanceByType": {"NDA": "LOW", "EMPLOYMENT": "LOW", "SERVICE": "HIGH", "SAAS": "HIGH", "MSA": "HIGH", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Limitation of Liability",
        "keywords": [r"limitation of liability", r"aggregate liability", r"consequential damages", r"liability cap", r"shall not be liable"],
        "whyItMatters": "Caps maximum financial exposure in case of breach or damages; absence can leave a party with unlimited liability.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "LOW", "SERVICE": "HIGH", "SAAS": "HIGH", "MSA": "HIGH", "GENERAL": "HIGH"}
    },
    {
        "name": "Dispute Resolution",
        "keywords": [r"dispute", r"arbitration", r"mediation", r"litigation", r"jurisdiction"],
        "whyItMatters": "Establishes the mechanism (arbitration, mediation, or courts) for resolving conflicts efficiently.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "MEDIUM", "SERVICE": "MEDIUM", "SAAS": "MEDIUM", "MSA": "MEDIUM", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Governing Law",
        "keywords": [r"governing law", r"laws of", r"construed in accordance", r"state of"],
        "whyItMatters": "Specifies which jurisdiction's laws govern interpretation and enforcement of the contract.",
        "importanceByType": {"NDA": "HIGH", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "MSA": "HIGH", "GENERAL": "HIGH"}
    },
    {
        "name": "Payment Terms",
        "keywords": [r"payment", r"invoice", r"fee", r"compensation", r"salary", r"net-\d+", r"billing"],
        "whyItMatters": "Clarifies pricing, invoicing schedules, due dates, and late payment remedies.",
        "importanceByType": {"NDA": "LOW", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "MSA": "HIGH", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Intellectual Property Rights",
        "keywords": [r"intellectual property", r"copyright", r"patent", r"trademark", r"work for hire", r"ownership"],
        "whyItMatters": "Determines who owns deliverables, pre-existing IP, and derivative works created under the contract.",
        "importanceByType": {"NDA": "LOW", "EMPLOYMENT": "HIGH", "SERVICE": "HIGH", "SAAS": "HIGH", "MSA": "HIGH", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Data Protection",
        "keywords": [r"data protection", r"gdpr", r"ccpa", r"personal data", r"privacy", r"security"],
        "whyItMatters": "Ensures compliance with privacy laws and defines obligations for handling personal or regulated data.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "MEDIUM", "SERVICE": "HIGH", "SAAS": "HIGH", "MSA": "HIGH", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Force Majeure",
        "keywords": [r"force majeure", r"act of god", r"beyond.*reasonable control", r"natural disaster"],
        "whyItMatters": "Excuses performance delays or failures caused by extraordinary, unforeseeable events.",
        "importanceByType": {"NDA": "LOW", "EMPLOYMENT": "LOW", "SERVICE": "MEDIUM", "SAAS": "MEDIUM", "MSA": "MEDIUM", "GENERAL": "MEDIUM"}
    },
    {
        "name": "Renewal and Expiry",
        "keywords": [r"renewal", r"auto-renew", r"term of this agreement", r"expire", r"expiration", r"initial term"],
        "whyItMatters": "Prevents unintended automatic renewals or ambiguous contract end dates.",
        "importanceByType": {"NDA": "MEDIUM", "EMPLOYMENT": "LOW", "SERVICE": "MEDIUM", "SAAS": "HIGH", "MSA": "MEDIUM", "GENERAL": "MEDIUM"}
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


def _score_to_level(score: int) -> str:
    if score >= 78:
        return "CRITICAL"
    if score >= 62:
        return "HIGH"
    if score >= 40:
        return "MEDIUM"
    return "LOW"


def _heuristic_risk_analysis(clauses: List[Dict[str, Any]], document_name: str = "") -> List[Dict[str, Any]]:
    findings = []
    risk_rules = [
        # A. Financial Risks
        {
            "pattern": r"unlimited liability|without limitation|uncapped liability|no limit on liability",
            "riskCategory": "Financial Risk",
            "scores": {"financial": 95, "legal": 90, "operational": 60, "ambiguity": 30},
            "title": "Unlimited Financial Liability Exposure",
            "whyRisky": "The clause does not establish a financial liability cap, exposing the obligated party to unlimited damages.",
            "consequences": "A single breach or third-party claim could result in catastrophic, unbounded financial exposure.",
            "disadvantagedParty": "Service Provider / Obligated Party",
            "recommendation": "Negotiate a mutual limitation of liability cap (e.g., 12 months of fees paid) and exclude consequential damages.",
            "suggestedRevision": "The aggregate liability of either party shall not exceed the total fees paid or payable during the preceding twelve (12) months, except for liabilities that cannot legally be limited."
        },
        {
            "pattern": r"indemnify.*all claims|hold harmless.*any and all|indemnify.*without cap",
            "riskCategory": "Financial Risk",
            "scores": {"financial": 85, "legal": 80, "operational": 45, "ambiguity": 40},
            "title": "Broad One-Sided Indemnification",
            "whyRisky": "Broadly requires indemnification for all claims without fault-based qualifiers or monetary caps.",
            "consequences": "May force one party to cover legal defense costs and damages even when partially caused by the other party.",
            "disadvantagedParty": "Indemnifying Party",
            "recommendation": "Limit indemnification to third-party claims arising from gross negligence, willful misconduct, or IP infringement.",
            "suggestedRevision": "Each party shall indemnify the other solely against third-party claims arising from its gross negligence, willful misconduct, or material breach of IP warranties."
        },
        {
            "pattern": r"late.*interest|1\.5% per month|penalty|liquidated damages",
            "riskCategory": "Financial Risk",
            "scores": {"financial": 55, "legal": 45, "operational": 40, "ambiguity": 30},
            "title": "Late Payment Interest / Penalty Clause",
            "whyRisky": "Imposes compounding financial penalties or interest on delayed invoices.",
            "consequences": "Increases total cost if administrative or banking delays occur.",
            "disadvantagedParty": "Paying Party / Client",
            "recommendation": "Ensure a grace period (e.g., 10–15 days) and cap interest to the maximum permitted by law.",
            "suggestedRevision": "Undisputed overdue amounts remaining unpaid fifteen (15) days after written notice may accrue interest at 1.0% per month or the maximum legal rate, whichever is lower."
        },
        # B. Termination Risks
        {
            "pattern": r"sole discretion|at any time without cause|without prior notice|immediate termination without notice",
            "riskCategory": "Termination Risk",
            "scores": {"financial": 65, "legal": 75, "operational": 85, "ambiguity": 40},
            "title": "Unilateral Termination / Sole Discretion Right",
            "whyRisky": "Grants one party unilateral power to terminate or modify obligations without notice or cause.",
            "consequences": "Creates operational instability and leaves the other party with no cure period or transition protection.",
            "disadvantagedParty": "Non-Terminating Party",
            "recommendation": "Require mutual written notice (e.g., 30 days) and a reasonable cure period for material breaches.",
            "suggestedRevision": "Either party may terminate this Agreement for material breach upon thirty (30) days' written notice if such breach remains uncured."
        },
        {
            "pattern": r"auto-renew|automatically renew",
            "riskCategory": "Termination Risk",
            "scores": {"financial": 55, "legal": 45, "operational": 60, "ambiguity": 40},
            "title": "Automatic Renewal Lock-In",
            "whyRisky": "Contract renews automatically unless cancelled within a specific advance window.",
            "consequences": "Risk of unwanted multi-year financial lock-in if the cancellation deadline is missed.",
            "disadvantagedParty": "Subscribing / Receiving Party",
            "recommendation": "Require advance written renewal reminder or switch to mutual written renewal.",
            "suggestedRevision": "This Agreement shall renew for successive one-year terms only upon mutual written confirmation at least thirty (30) days prior to expiration."
        },
        # D. Confidentiality Risks
        {
            "pattern": r"perpetual confidentiality|confidential.*in perpetuity|indefinitely.*confidential",
            "riskCategory": "Confidentiality Risk",
            "scores": {"financial": 40, "legal": 65, "operational": 55, "ambiguity": 35},
            "title": "Perpetual / Unbounded Confidentiality Obligation",
            "whyRisky": "Imposes indefinite confidentiality obligations without a defined expiration period or standard exceptions.",
            "consequences": "Creates long-term compliance burden and potential breach exposure years after contract end.",
            "disadvantagedParty": "Receiving Party",
            "recommendation": "Cap general confidentiality survival to 3–5 years post-termination (except trade secrets).",
            "suggestedRevision": "Confidentiality obligations shall survive termination for three (3) years, except for trade secrets which remain protected as long as they qualify under applicable law."
        },
        # E. Intellectual Property Risks
        {
            "pattern": r"all intellectual property.*shall belong exclusively|assigns all right.*title.*interest.*pre-existing",
            "riskCategory": "Intellectual Property Risk",
            "scores": {"financial": 75, "legal": 80, "operational": 70, "ambiguity": 45},
            "title": "Broad IP Assignment / Pre-Existing IP Risk",
            "whyRisky": "Broadly transfers IP ownership without clearly carving out pre-existing background IP.",
            "consequences": "Vendor or creator could lose rights to reusable tools, frameworks, or background technology.",
            "disadvantagedParty": "Service Provider / Creator",
            "recommendation": "Explicitly separate Background IP (retained by creator) from Project Deliverables.",
            "suggestedRevision": "Each party retains ownership of its Background IP. Upon full payment, Client receives ownership of custom Deliverables."
        },
        # F. Data Privacy & Security Risks
        {
            "pattern": r"personal data.*without|no security|as-is.*data|not responsible for data breach",
            "riskCategory": "Data Privacy & Security Risk",
            "scores": {"financial": 75, "legal": 85, "operational": 65, "ambiguity": 50},
            "title": "Inadequate Data Protection / Breach Liability",
            "whyRisky": "Disclaims responsibility for personal data protection or security breaches.",
            "consequences": "Exposes parties to regulatory fines (GDPR/CCPA) and reputational harm.",
            "disadvantagedParty": "Data Controller / Affected Users",
            "recommendation": "Include a Data Processing Addendum (DPA) with 72-hour breach notification and encryption standards.",
            "suggestedRevision": "Processor shall maintain industry-standard technical safeguards and notify Controller within 72 hours of any confirmed personal data breach."
        }
    ]

    for c in clauses:
        content = c.get("content", "")
        if not content.strip():
            continue
        page_num = int(c.get("pageNumber", 1))
        category = c.get("category", "OTHER")
        section_ref = _extract_section_ref(content)

        for rule in risk_rules:
            if re.search(rule["pattern"], content, re.IGNORECASE):
                sb = rule["scores"]
                avg_score = round((sb["financial"] * 0.35) + (sb["legal"] * 0.35) + (sb["operational"] * 0.2) + (sb["ambiguity"] * 0.1))
                findings.append({
                    "clauseCategory": category,
                    "riskCategory": rule["riskCategory"],
                    "riskLevel": _score_to_level(avg_score),
                    "riskScore": avg_score,
                    "scoreBreakdown": sb,
                    "title": rule["title"],
                    "whyRisky": rule["whyRisky"],
                    "possibleConsequences": rule["consequences"],
                    "disadvantagedParty": rule["disadvantagedParty"],
                    "documentName": document_name,
                    "sectionReference": section_ref,
                    "pageNumber": page_num,
                    "originalClauseText": content,
                    "recommendation": rule["recommendation"],
                    "suggestedRevision": rule["suggestedRevision"],
                    "isOrdinaryLanguage": False
                })
                break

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
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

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
Evaluate risks across: Financial Risk, Termination Risk, Legal Risk, Confidentiality Risk, Intellectual Property Risk, Data Privacy & Security Risk, and Operational Risk.
Identify ONLY genuine legal/commercial risks. Distinguish actual risks from ordinary, standard contractual language.
CRITICAL RULE: Never fabricate page numbers or clause text. Use the exact "pageNumber" and exact "content" from the input clauses.

CLAUSES:
{json.dumps(clauses_payload, indent=2)}

Return ONLY a valid JSON array of risk objects:
[
  {{
    "clauseIndex": 0,
    "riskCategory": "Financial Risk",
    "riskLevel": "CRITICAL" | "HIGH" | "MEDIUM" | "LOW",
    "riskScore": 90,
    "scoreBreakdown": {{"financial": 95, "legal": 90, "operational": 60, "ambiguity": 30}},
    "title": "Short descriptive title",
    "whyRisky": "Clear explanation of why this clause is risky",
    "possibleConsequences": "Potential legal or financial consequences",
    "disadvantagedParty": "Which party is potentially disadvantaged",
    "sectionReference": "Section X.Y or Unnumbered Clause",
    "recommendation": "Practical recommendation for legal review",
    "suggestedRevision": "Balanced alternative clause wording",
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
                            "riskCategory": item.get("riskCategory", "Legal Risk"),
                            "riskLevel": lvl,
                            "riskScore": int(item.get("riskScore", 60)),
                            "scoreBreakdown": item.get("scoreBreakdown"),
                            "title": item.get("title", "Identified Contractual Risk"),
                            "whyRisky": item.get("whyRisky", ""),
                            "possibleConsequences": item.get("possibleConsequences", ""),
                            "disadvantagedParty": item.get("disadvantagedParty", "Receiving / Non-Drafting Party"),
                            "documentName": documentName,
                            "sectionReference": item.get("sectionReference") or _extract_section_ref(src.get("content", "")),
                            "pageNumber": int(src.get("pageNumber", 1)),
                            "originalClauseText": src.get("content", ""),
                            "recommendation": item.get("recommendation", "Review with legal counsel."),
                            "suggestedRevision": item.get("suggestedRevision", ""),
                            "isOrdinaryLanguage": bool(item.get("isOrdinaryLanguage", False))
                        })
        except Exception as e:
            print(f"[Risk Analyzer Gemini Fallback] {e}")
            risk_findings = _heuristic_risk_analysis(clauses, documentName)
    else:
        risk_findings = _heuristic_risk_analysis(clauses, documentName)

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
