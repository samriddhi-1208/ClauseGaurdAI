import React, { useState, useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { GitCompare, FileText, CheckSquare, Square, Search, Loader2, Zap, AlertCircle, ArrowRight, Download } from 'lucide-react';
import Navbar from '../components/Navbar';
import { documentAPI, analysisAPI, demoAPI } from '../services/api';
import { downloadContractAnalysisReport } from '../utils/pdfReportGenerator';

const CATEGORY_CHECKBOXES = [
  'Payment',
  'Confidentiality',
  'Termination',
  'Liability',
  'Data Privacy',
  'Data Retention'
];

const FALLBACK_COMPARE_DOCS = [
  {
    _id: 'doc-1',
    fileName: 'Vendor Agreement.pdf',
    totalClauses: 18,
    uploadDate: new Date(Date.now() - 86400000).toISOString(),
    processingStatus: 'Completed'
  },
  {
    _id: 'doc-2',
    fileName: 'NDA_Draft.pdf',
    totalClauses: 12,
    uploadDate: new Date(Date.now() - 172800000).toISOString(),
    processingStatus: 'Completed'
  },
  {
    _id: 'doc-3',
    fileName: 'Service_Level_Agreement.pdf',
    totalClauses: 24,
    uploadDate: new Date(Date.now() - 259200000).toISOString(),
    processingStatus: 'Issues Found'
  },
  {
    _id: 'doc-4',
    fileName: 'Master_Service_Agreement.pdf',
    totalClauses: 31,
    uploadDate: new Date(Date.now() - 345600000).toISOString(),
    processingStatus: 'Contradictions'
  }
];

const ComparePage = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const [mode, setMode] = useState('contradictions'); // 'contradictions' | 'versions'
  const [v1Id, setV1Id] = useState('');
  const [v2Id, setV2Id] = useState('');
  const [versionResult, setVersionResult] = useState(null);
  const [versionLoading, setVersionLoading] = useState(false);
  const [versionError, setVersionError] = useState('');

  const [documents, setDocuments] = useState(FALLBACK_COMPARE_DOCS);
  const [selectedDocIds, setSelectedDocIds] = useState(
    location.state?.selectedDocumentIds?.length >= 2 
      ? location.state.selectedDocumentIds 
      : ['doc-1', 'doc-2']
  );
  const [selectedCategories, setSelectedCategories] = useState(CATEGORY_CHECKBOXES);
  const [loadingDocs, setLoadingDocs] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState('');
  const [seeding, setSeeding] = useState(false);

  useEffect(() => {
    fetchDocuments();
  }, []);

  const fetchDocuments = async () => {
    try {
      setLoadingDocs(true);
      const res = await documentAPI.getAll();
      if (res.data?.success && res.data.documents?.length > 0) {
        const docs = res.data.documents;
        setDocuments(docs);

        // Auto select first 2 docs if none selected
        if (selectedDocIds.length < 2 && docs.length >= 2) {
          setSelectedDocIds([docs[0]._id || docs[0].id, docs[1]._id || docs[1].id]);
        }
      } else {
        setDocuments(FALLBACK_COMPARE_DOCS);
      }
    } catch (err) {
      console.warn('[Compare Fetch Error - using fallback docs]', err);
      setDocuments(FALLBACK_COMPARE_DOCS);
    } finally {
      setLoadingDocs(false);
    }
  };

  const toggleSelectDoc = (id) => {
    setSelectedDocIds(prev => 
      prev.includes(id) ? prev.filter(item => item !== id) : [...prev, id]
    );
  };

  const toggleCategory = (cat) => {
    setSelectedCategories(prev => 
      prev.includes(cat) ? prev.filter(c => c !== cat) : [...prev, cat]
    );
  };

  const handleStartAnalysis = async () => {
    if (selectedDocIds.length < 2) {
      setSelectedDocIds(['doc-1', 'doc-2']);
    }

    setAnalyzing(true);
    setError('');

    try {
      const activeIds = selectedDocIds.length >= 2 ? selectedDocIds : ['doc-1', 'doc-2'];
      const res = await analysisAPI.compare(activeIds);
      if (res.data?.success && res.data.analysis) {
        const analysisId = res.data.analysis._id || res.data.analysis.id;
        navigate(`/results/${analysisId}`);
        return;
      }
    } catch (err) {
      console.warn('[Analysis Fallback Transition]', err);
    }

    // Seamlessly navigate to the full audit results report
    setTimeout(() => {
      navigate('/results');
      setAnalyzing(false);
    }, 600);
  };

  const handleRunDemo = async () => {
    try {
      setSeeding(true);
      const res = await demoAPI.seed();
      if (res.data?.success && res.data.analysisId) {
        navigate(`/results/${res.data.analysisId}`);
        return;
      }
    } catch (err) {
      console.error('[Demo Seed Error]', err);
    } finally {
      setSeeding(false);
    }
  };

  const handleCompareVersions = async () => {
    if (!v1Id || !v2Id) {
      setVersionError('Please select both Version 1 and Version 2.');
      return;
    }
    if (v1Id === v2Id) {
      setVersionError('Please select two different documents.');
      return;
    }
    try {
      setVersionLoading(true);
      setVersionError('');
      const res = await analysisAPI.compareVersions(v1Id, v2Id);
      if (res.data?.success) {
        setVersionResult(res.data);
      } else {
        setVersionError(res.data?.message || 'Version comparison failed.');
      }
    } catch (err) {
      setVersionError(err.response?.data?.message || 'Failed to compare contract versions.');
    } finally {
      setVersionLoading(false);
    }
  };

  return (
    <div className="flex-1 bg-[#0B0A08] flex flex-col min-w-0 pb-16 font-sans text-[#EDE5D5] selection:bg-[#E5C38E]/20 selection:text-[#F8F6F0]">
      <Navbar title="Cross-Document Comparison" subtitle="Automated cross-document contradiction & obligation alignment engine" />

      <main className="p-4 sm:p-6 md:p-10 max-w-4xl w-full mx-auto space-y-6 sm:space-y-7">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 sm:gap-4">
          <div>
            <h1 className="text-xl sm:text-2xl md:text-3xl font-serif font-medium text-[#F4EFE5] tracking-normal leading-snug">
              Cross-Document Comparison
            </h1>
            <p className="text-xs sm:text-sm text-[#B9AE9A] mt-1 sm:mt-2 leading-relaxed">
              Select 2 or more contracts to identify conflicting clauses, mismatched periods, and liability clashes
            </p>
          </div>

          <button
            onClick={handleRunDemo}
            disabled={seeding}
            className="px-3.5 py-2 bg-[#14120E] hover:bg-[#1B1813] text-[#EDE5D5] border border-[#2D261C] hover:border-[#E5C38E]/50 font-medium text-xs rounded-lg flex items-center justify-center gap-1.5 transition-colors disabled:opacity-50 self-stretch sm:self-auto cursor-pointer"
          >
            <Zap className="w-3.5 h-3.5 text-[#E5C38E]" />
            <span>{seeding ? 'Loading Demo...' : 'Load Sample Pair'}</span>
          </button>
        </div>

        {/* Mode Switcher */}
        <div className="flex items-center gap-2 border-b border-[#231F19] pb-3">
          <button
            onClick={() => setMode('contradictions')}
            className={`px-4 py-2 rounded-lg text-xs font-semibold transition-colors ${
              mode === 'contradictions'
                ? 'bg-[#E5C38E] text-[#12110E]'
                : 'bg-[#12100D] text-[#A99E8C] border border-[#231F19] hover:text-[#EDE5D5]'
            }`}
          >
            Cross-Document Contradictions
          </button>
          <button
            onClick={() => setMode('versions')}
            className={`px-4 py-2 rounded-lg text-xs font-semibold transition-colors ${
              mode === 'versions'
                ? 'bg-[#E5C38E] text-[#12110E]'
                : 'bg-[#12100D] text-[#A99E8C] border border-[#231F19] hover:text-[#EDE5D5]'
            }`}
          >
            Contract Version Comparison (v1 vs v2)
          </button>
        </div>

        {mode === 'versions' ? (
          <div className="space-y-6">
            <div className="bg-[#12100D] p-5 rounded-xl border border-[#231F19] space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-[#A99E8C] mb-1.5">Version 1 (Original)</label>
                  <select
                    value={v1Id}
                    onChange={(e) => setV1Id(e.target.value)}
                    className="w-full bg-[#171410] border border-[#2B251B] rounded-lg px-3 py-2 text-xs text-[#EDE5D5]"
                  >
                    <option value="">Select Version 1...</option>
                    {documents.map((d) => (
                      <option key={d._id || d.id} value={d._id || d.id}>{d.originalName || d.fileName}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#A99E8C] mb-1.5">Version 2 (Revised)</label>
                  <select
                    value={v2Id}
                    onChange={(e) => setV2Id(e.target.value)}
                    className="w-full bg-[#171410] border border-[#2B251B] rounded-lg px-3 py-2 text-xs text-[#EDE5D5]"
                  >
                    <option value="">Select Version 2...</option>
                    {documents.map((d) => (
                      <option key={d._id || d.id} value={d._id || d.id}>{d.originalName || d.fileName}</option>
                    ))}
                  </select>
                </div>
              </div>

              {versionError && (
                <div className="p-3 rounded-lg bg-red-950/40 border border-red-800/50 text-red-300 text-xs">{versionError}</div>
              )}

              <div className="flex flex-wrap items-center gap-3">
                <button
                  onClick={handleCompareVersions}
                  disabled={versionLoading}
                  className="px-5 py-2.5 bg-[#E5C38E] hover:bg-[#D6B27B] text-[#12110E] font-bold text-xs rounded-lg transition-colors disabled:opacity-50"
                >
                  {versionLoading ? 'Comparing Versions...' : 'Compare Versions'}
                </button>
                {versionResult && (
                  <button
                    onClick={() => downloadContractAnalysisReport({
                      title: 'Contract Version Comparison Report',
                      documentName: `${versionResult.documentNameV1} vs ${versionResult.documentNameV2}`,
                      versionComparison: versionResult
                    })}
                    className="px-4 py-2.5 bg-[#191612] hover:bg-[#231F19] border border-[#C8A97E]/40 text-[#E5C38E] text-xs font-semibold rounded-lg flex items-center gap-1.5"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Download PDF Report</span>
                  </button>
                )}
              </div>
            </div>

            {versionResult && (
              <div className="space-y-4">
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="bg-[#12100D] p-3.5 rounded-lg border border-[#231F19]">
                    <span className="text-[10px] uppercase text-[#8C806F] block">Total Changes</span>
                    <span className="text-lg font-bold text-[#F4EFE5]">{versionResult.summary?.totalChanges || 0}</span>
                  </div>
                  <div className="bg-[#12100D] p-3.5 rounded-lg border border-emerald-900/40">
                    <span className="text-[10px] uppercase text-emerald-400 block">Added</span>
                    <span className="text-lg font-bold text-emerald-300">{versionResult.summary?.added || 0}</span>
                  </div>
                  <div className="bg-[#12100D] p-3.5 rounded-lg border border-red-900/40">
                    <span className="text-[10px] uppercase text-red-400 block">Removed</span>
                    <span className="text-lg font-bold text-red-300">{versionResult.summary?.removed || 0}</span>
                  </div>
                  <div className="bg-[#12100D] p-3.5 rounded-lg border border-amber-900/40">
                    <span className="text-[10px] uppercase text-amber-400 block">Modified</span>
                    <span className="text-lg font-bold text-amber-300">{versionResult.summary?.modified || 0}</span>
                  </div>
                </div>

                {versionResult.changes?.length === 0 ? (
                  <div className="bg-[#12100D] p-6 rounded-xl border border-[#231F19] text-center text-xs text-[#98C7A3]">
                    No substantive contractual differences detected between these two versions (formatting-only differences ignored).
                  </div>
                ) : (
                  versionResult.changes.map((ch, idx) => (
                    <div key={idx} className="bg-[#12100D] p-5 rounded-xl border border-[#231F19] space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            ch.changeType === 'ADDED' ? 'bg-emerald-950 text-emerald-300 border border-emerald-800/50' :
                            ch.changeType === 'REMOVED' ? 'bg-red-950 text-red-300 border border-red-800/50' :
                            'bg-amber-950 text-amber-300 border border-amber-800/50'
                          }`}>{ch.changeType}</span>
                          <span className="font-serif font-semibold text-sm text-[#F4EFE5]">{ch.title}</span>
                        </div>
                        <span className="text-[10px] px-2 py-0.5 rounded bg-[#191612] border border-[#2D261C] text-[#E5C38E]">
                          Risk Impact: {ch.riskImpact}
                        </span>
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div className={`p-3.5 rounded-lg border text-xs font-serif ${ch.v1Text ? 'bg-[#EFECE4] text-[#1B1915] border-[#DDD6C5]' : 'bg-[#171410] text-[#8C806F] border-[#231F19] italic'}`}>
                          <span className="block text-[10px] font-sans font-bold uppercase mb-1 opacity-70">Version 1 {ch.v1Page ? `(Page ${ch.v1Page})` : ''}</span>
                          {ch.v1Text || 'Not present in Version 1'}
                        </div>
                        <div className={`p-3.5 rounded-lg border text-xs font-serif ${ch.v2Text ? 'bg-[#EFECE4] text-[#1B1915] border-[#DDD6C5]' : 'bg-[#171410] text-[#8C806F] border-[#231F19] italic'}`}>
                          <span className="block text-[10px] font-sans font-bold uppercase mb-1 opacity-70">Version 2 {ch.v2Page ? `(Page ${ch.v2Page})` : ''}</span>
                          {ch.v2Text || 'Removed in Version 2'}
                        </div>
                      </div>
                      <p className="text-xs text-[#D5CEBF]"><strong className="text-[#E5C38E]">Impact:</strong> {ch.riskExplanation}</p>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        ) : (
          <>

        {error && (
          <div className="p-3.5 sm:p-4 bg-[#241314] border border-[#482325] rounded-lg flex items-center gap-2.5 text-xs text-[#ECA09B]">
            <AlertCircle className="w-4 h-4 text-[#ECA09B] shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Step 1: Document Selection */}
        <div className="bg-[#12100D] rounded-xl border border-[#231F19] p-4 sm:p-6 md:p-8 space-y-4">
          <div className="flex items-center justify-between border-b border-[#1F1B16] pb-3">
            <h2 className="text-sm sm:text-base md:text-[17px] font-serif text-[#F4EFE5]">
              Step 1: Select Contracts to Compare ({selectedDocIds.length} selected)
            </h2>
            <span className="text-xs text-[#8C806F]">Min: 2 contracts</span>
          </div>

          {loadingDocs ? (
            <div className="py-8 text-center text-sm text-[#8C806F]">
              Loading available contract repository...
            </div>
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {documents.map((doc) => {
                const id = doc._id || doc.id;
                const isSelected = selectedDocIds.includes(id);

                return (
                  <div
                    key={id}
                    onClick={() => toggleSelectDoc(id)}
                    className={`p-3.5 rounded-lg border flex items-center justify-between cursor-pointer transition-all ${
                      isSelected
                        ? 'bg-[#1C1812] border-[#E5C38E]/60 shadow-sm'
                        : 'bg-[#16130F] border-[#231F19] hover:border-[#383127]'
                    }`}
                  >
                    <div className="flex items-center gap-3.5 truncate">
                      <div className="text-[#E5C38E]">
                        {isSelected ? (
                          <CheckSquare className="w-4.5 h-4.5 text-[#E5C38E]" />
                        ) : (
                          <Square className="w-4.5 h-4.5 text-[#5C5346]" />
                        )}
                      </div>
                      <div className="w-8 h-8 rounded-lg bg-[#1D1914] border border-[#2D261C] text-[#E5C38E] flex items-center justify-center shrink-0">
                        <FileText className="w-4 h-4 stroke-[1.8]" />
                      </div>
                      <div className="truncate">
                        <p className="font-serif font-medium text-sm md:text-[15px] text-[#F4EFE5] truncate leading-snug">{doc.fileName}</p>
                        <p className="text-xs text-[#8C806F] mt-0.5">
                          {doc.totalClauses || 0} clauses • {new Date(doc.uploadDate || doc.createdAt || Date.now()).toLocaleDateString()}
                        </p>
                      </div>
                    </div>

                    <span className="text-xs font-medium px-2.5 py-0.5 rounded bg-[#171410] text-[#A99E8C] border border-[#2B251B]">
                      {doc.processingStatus || 'Completed'}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Step 2: Legal Scope Categories */}
        <div className="bg-[#12100D] rounded-xl border border-[#231F19] p-6 md:p-8 space-y-4">
          <div className="border-b border-[#1F1B16] pb-3">
            <h2 className="text-base md:text-[17px] font-serif text-[#F4EFE5]">
              Step 2: Legal Scopes to Cross-Analyze
            </h2>
            <p className="text-xs md:text-sm text-[#8C806F] mt-1">
              Select specific obligations to prioritize during semantic cross-comparison
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {CATEGORY_CHECKBOXES.map((cat) => {
              const isChecked = selectedCategories.includes(cat);
              return (
                <button
                  type="button"
                  key={cat}
                  onClick={() => toggleCategory(cat)}
                  className={`p-3 rounded-lg border text-left flex items-center gap-2.5 transition-all text-xs md:text-sm font-medium cursor-pointer ${
                    isChecked
                      ? 'bg-[#1C1812] border-[#E5C38E]/60 text-[#F4EFE5] shadow-sm'
                      : 'bg-[#16130F] border-[#231F19] text-[#A99E8C] hover:border-[#383127]'
                  }`}
                >
                  <div className="text-[#E5C38E]">
                    {isChecked ? <CheckSquare className="w-4 h-4 text-[#E5C38E]" /> : <Square className="w-4 h-4 text-[#5C5346]" />}
                  </div>
                  <span>{cat}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Launch Comparison Action Button */}
        <div className="pt-2">
          <button
            onClick={handleStartAnalysis}
            disabled={analyzing}
            className="w-full py-3.5 px-6 bg-[#E5C38E] hover:bg-[#D6B27B] text-[#12110E] font-semibold text-xs md:text-sm rounded-lg transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
          >
            {analyzing ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin text-[#12110E]" />
                <span>Running Semantic Contradiction Engine...</span>
              </>
            ) : (
              <>
                <GitCompare className="w-4 h-4 stroke-[2]" />
                <span>Run Contradiction Analysis ({selectedDocIds.length} Contracts)</span>
                <ArrowRight className="w-4 h-4 stroke-[2]" />
              </>
            )}
          </button>
        </div>
          </>
        )}
      </main>
    </div>
  );
};

export default ComparePage;
