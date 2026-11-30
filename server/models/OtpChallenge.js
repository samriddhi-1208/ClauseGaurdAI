const mongoose = require('mongoose');

const otpChallengeSchema = new mongoose.Schema({
  challengeId: { type: String, required: true, unique: true, index: true },
  userId: { type: String, required: true, index: true },
  email: { type: String, required: true },
  otpHash: { type: String, required: true },
  expiresAt: { type: Date, required: true, index: { expires: 0 } },
  attempts: { type: Number, default: 0 },
  resendAvailableAt: { type: Date, required: true },
  verifiedAt: { type: Date, default: null },
  invalidatedAt: { type: Date, default: null },
  createdAt: { type: Date, default: Date.now }
});

module.exports = mongoose.model('OtpChallenge', otpChallengeSchema);
