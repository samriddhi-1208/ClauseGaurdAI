const mongoose = require('mongoose');

const riskAnalysisSchema = new mongoose.Schema({
  userId: { type: String, required: true, index: true },
  documentId: { type: String, required: true, index: true },
  documentName: { type: String, required: true },
  contractType: { type: String, default: 'GENERAL' },
  overallRiskLevel: { type: String, enum: ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'], default: 'LOW' },
  riskDistribution: {
    CRITICAL: { type: Number, default: 0 },
    HIGH: { type: Number, default: 0 },
    MEDIUM: { type: Number, default: 0 },
    LOW: { type: Number, default: 0 }
  },
  riskFindings: { type: Array, default: [] },
  missingClauses: { type: Array, default: [] },
  updatedAt: { type: Date, default: Date.now }
});

riskAnalysisSchema.index({ userId: 1, documentId: 1 }, { unique: true });

module.exports = mongoose.model('RiskAnalysis', riskAnalysisSchema);
