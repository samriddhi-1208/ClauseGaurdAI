from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class ProcessDocumentRequest(BaseModel):
    userId: str
    documentId: str
    documentName: str
    filePath: str

class ExtractedClause(BaseModel):
    category: str
    content: str
    pageNumber: int = 1
    confidence: float = 0.9

class ProcessDocumentResponse(BaseModel):
    success: bool
    documentId: str
    totalPages: int
    totalClauses: int
    clauses: List[ExtractedClause]

class ClauseItem(BaseModel):
    documentId: str
    documentName: str
    category: str
    content: str
    pageNumber: int = 1

class CompareRequest(BaseModel):
    userId: str
    documentIds: List[str]
    clauses: List[ClauseItem]

class Finding(BaseModel):
    category: str
    classification: str # DIRECT_CONTRADICTION, POTENTIAL_INCONSISTENCY, RELATED_WITHOUT_CONTRADICTION, UNCERTAIN
    riskLevel: str # CRITICAL, HIGH, MEDIUM, LOW
    confidence: float
    documentA: Dict[str, Any]
    documentB: Dict[str, Any]
    clauseA: Dict[str, Any]
    clauseB: Dict[str, Any]
    explanation: str
    whyItMatters: Optional[str] = None
    recommendation: str

class CompareResponse(BaseModel):
    success: bool
    totalFindings: int
    findings: List[Finding]

class RagChatRequest(BaseModel):
    userId: str
    documentIds: Optional[List[str]] = None
    question: str

class SourceCitation(BaseModel):
    documentId: str
    documentName: str
    pageNumber: int
    snippet: str
    sectionReference: Optional[str] = None

class RagChatResponse(BaseModel):
    answer: str
    sources: List[SourceCitation]

# --- Feature 1 & 2: Risk Detection & Missing Clause Detection ---
class AnalyzeRiskRequest(BaseModel):
    userId: str
    documentId: str
    documentName: str
    filePath: Optional[str] = None
    clauses: List[Dict[str, Any]] = []

class RiskFinding(BaseModel):
    clauseCategory: str
    riskCategory: str = "Legal Risk"
    riskLevel: str # CRITICAL, HIGH, MEDIUM, LOW
    riskScore: int = 50
    scoreBreakdown: Optional[Dict[str, int]] = None
    title: str
    whyRisky: str
    possibleConsequences: str
    disadvantagedParty: str = "Receiving / Non-Drafting Party"
    documentName: str = ""
    sectionReference: str
    pageNumber: int
    originalClauseText: str
    recommendation: str
    suggestedRevision: str = ""
    isOrdinaryLanguage: bool = False

class MissingClauseItem(BaseModel):
    clauseName: str
    status: str # MISSING, PRESENT, UNCLEAR
    importance: str # HIGH, MEDIUM, LOW
    whyItMatters: str
    foundInPage: Optional[int] = None
    foundExcerpt: Optional[str] = None

class AnalyzeRiskResponse(BaseModel):
    success: bool
    documentId: str
    contractType: str
    overallRiskLevel: str # CRITICAL, HIGH, MEDIUM, LOW
    riskDistribution: Dict[str, int]
    riskFindings: List[RiskFinding]
    missingClauses: List[MissingClauseItem]

# --- Feature 3: Contract Version Comparison ---
class CompareVersionsRequest(BaseModel):
    userId: str
    documentIdV1: str
    documentNameV1: str
    filePathV1: Optional[str] = None
    clausesV1: List[Dict[str, Any]] = []
    documentIdV2: str
    documentNameV2: str
    filePathV2: Optional[str] = None
    clausesV2: List[Dict[str, Any]] = []

class VersionChangeItem(BaseModel):
    changeType: str # ADDED, REMOVED, MODIFIED
    category: str
    title: str
    v1Text: Optional[str] = None
    v2Text: Optional[str] = None
    v1Page: Optional[int] = None
    v2Page: Optional[int] = None
    substantiveSummary: str
    riskImpact: str # HIGH, MEDIUM, LOW, NEUTRAL
    riskExplanation: str

class CompareVersionsResponse(BaseModel):
    success: bool
    documentNameV1: str
    documentNameV2: str
    summary: Dict[str, int]
    changes: List[VersionChangeItem]
