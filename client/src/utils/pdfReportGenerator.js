/**
 * Generates a clean, professionally structured PDF report using a dedicated
 * print-ready HTML document window (zero external dependencies).
 * Users can save directly as PDF via browser print dialog.
 */
export function downloadContractAnalysisReport({
  title = 'ClauseGuard AI — Contract Analysis Report',
  documentName = 'Contract Document',
  contractType = 'GENERAL',
  overallRiskLevel = 'LOW',
  riskDistribution = { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 },
  riskFindings = [],
  missingClauses = [],
  contradictions = [],
  versionComparison = null,
}) {
  const escapeHtml = (str) =>
    String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');

  const dateStr = new Date().toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  });

  const criticalOrHigh = riskFindings.filter(
    (r) => r.riskLevel === 'CRITICAL' || r.riskLevel === 'HIGH'
  );
  const missingOnly = missingClauses.filter((m) => m.status === 'MISSING');

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${escapeHtml(title)}</title>
  <style>
    body { font-family: Georgia, 'Times New Roman', serif; color: #1a1815; margin: 40px; line-height: 1.55; }
    h1, h2, h3 { font-family: Georgia, serif; color: #12100d; margin-top: 24px; margin-bottom: 8px; }
    h1 { font-size: 24px; border-bottom: 2px solid #c8a97e; padding-bottom: 8px; }
    h2 { font-size: 17px; border-bottom: 1px solid #ddd6c5; padding-bottom: 4px; margin-top: 28px; }
    .meta { font-family: Arial, sans-serif; font-size: 12px; color: #555; margin-bottom: 20px; }
    .grid { display: flex; gap: 16px; margin: 14px 0; flex-wrap: wrap; }
    .stat-box { border: 1px solid #d4ccb8; background: #f8f6f0; padding: 10px 16px; border-radius: 6px; min-width: 110px; font-family: Arial, sans-serif; }
    .stat-label { font-size: 11px; text-transform: uppercase; color: #666; }
    .stat-val { font-size: 18px; font-weight: bold; color: #14120e; }
    .card { border: 1px solid #d4ccb8; border-left: 4px solid #c8a97e; padding: 12px 16px; margin: 12px 0; border-radius: 4px; background: #fff; page-break-inside: avoid; }
    .badge { display: inline-block; font-family: Arial, sans-serif; font-size: 10px; font-weight: bold; padding: 2px 8px; border-radius: 4px; text-transform: uppercase; }
    .CRITICAL { background: #fee2e2; color: #991b1b; }
    .HIGH { background: #ffedd5; color: #9a3412; }
    .MEDIUM { background: #fef3c7; color: #92400e; }
    .LOW { background: #dcfce7; color: #166534; }
    .quote { font-style: italic; background: #f5f2eb; padding: 8px 12px; border-left: 2px solid #999; margin: 8px 0; font-size: 13px; }
    @media print { body { margin: 20px; } }
  </style>
</head>
<body>
  <h1>${escapeHtml(title)}</h1>
  <div class="meta">
    <strong>Document:</strong> ${escapeHtml(documentName)} &nbsp;|&nbsp;
    <strong>Contract Type:</strong> ${escapeHtml(contractType)} &nbsp;|&nbsp;
    <strong>Overall Risk:</strong> ${escapeHtml(overallRiskLevel)} &nbsp;|&nbsp;
    <strong>Generated:</strong> ${escapeHtml(dateStr)}
  </div>

  <h2>1. Risk Distribution Summary</h2>
  <div class="grid">
    <div class="stat-box"><div class="stat-label">Critical</div><div class="stat-val">${riskDistribution.CRITICAL || 0}</div></div>
    <div class="stat-box"><div class="stat-label">High</div><div class="stat-val">${riskDistribution.HIGH || 0}</div></div>
    <div class="stat-box"><div class="stat-label">Medium</div><div class="stat-val">${riskDistribution.MEDIUM || 0}</div></div>
    <div class="stat-box"><div class="stat-label">Low</div><div class="stat-val">${riskDistribution.LOW || 0}</div></div>
  </div>

  <h2>2. Critical &amp; High-Risk Clauses (${criticalOrHigh.length})</h2>
  ${
    criticalOrHigh.length === 0
      ? '<p>No critical or high-risk clauses identified.</p>'
      : criticalOrHigh
          .map(
            (r) => `
      <div class="card">
        <div><span class="badge ${escapeHtml(r.riskLevel)}">${escapeHtml(r.riskLevel)}</span> <strong>${escapeHtml(r.title)}</strong> (${escapeHtml(r.sectionReference)}, Page ${r.pageNumber || 1})</div>
        <p><strong>Why Risky:</strong> ${escapeHtml(r.whyRisky)}</p>
        <p><strong>Possible Consequences:</strong> ${escapeHtml(r.possibleConsequences)}</p>
        <div class="quote">"${escapeHtml(r.originalClauseText)}"</div>
        <p><strong>Recommendation:</strong> ${escapeHtml(r.recommendation)}</p>
      </div>`
          )
          .join('')
  }

  <h2>3. Missing Clauses (${missingOnly.length})</h2>
  ${
    missingOnly.length === 0
      ? '<p>All standard clauses for this contract type were detected.</p>'
      : missingOnly
          .map(
            (m) => `
      <div class="card">
        <div><span class="badge ${escapeHtml(m.importance)}">${escapeHtml(m.importance)} IMPORTANCE</span> <strong>${escapeHtml(m.clauseName)}</strong></div>
        <p>${escapeHtml(m.whyItMatters)}</p>
      </div>`
          )
          .join('')
  }

  ${
    contradictions.length > 0
      ? `<h2>4. Cross-Document Contradictions (${contradictions.length})</h2>
      ${contradictions
        .map(
          (c) => `
        <div class="card">
          <div><span class="badge ${escapeHtml(c.riskLevel || 'MEDIUM')}">${escapeHtml(c.classification || 'CONTRADICTION')}</span> <strong>${escapeHtml(c.category)}</strong></div>
          <p>${escapeHtml(c.explanation)}</p>
          <p><strong>Recommendation:</strong> ${escapeHtml(c.recommendation)}</p>
        </div>`
        )
        .join('')}`
      : ''
  }

  ${
    versionComparison && versionComparison.changes && versionComparison.changes.length > 0
      ? `<h2>5. Version Comparison Findings (${versionComparison.changes.length})</h2>
      ${versionComparison.changes
        .map(
          (ch) => `
        <div class="card">
          <div><span class="badge ${escapeHtml(ch.riskImpact || 'LOW')}">${escapeHtml(ch.changeType)}</span> <strong>${escapeHtml(ch.title)}</strong></div>
          <p>${escapeHtml(ch.substantiveSummary)} — ${escapeHtml(ch.riskExplanation)}</p>
        </div>`
        )
        .join('')}`
      : ''
  }

  <script>
    window.onload = function() { window.print(); };
  </script>
</body>
</html>`;

  const win = window.open('', '_blank', 'width=900,height=700');
  if (win) {
    win.document.open();
    win.document.write(html);
    win.document.close();
  }
}
