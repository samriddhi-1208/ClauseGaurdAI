const crypto = require('crypto');
const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const User = require('../models/User');
const OtpChallenge = require('../models/OtpChallenge');
const { db, saveData } = require('../storage/store');
const { verifyEmailConfig, sendTestEmail, sendOtpEmail } = require('../services/emailService');

const OTP_EXPIRY_MS = 5 * 60 * 1000;
const OTP_RESEND_COOLDOWN_MS = 60 * 1000;
const OTP_MAX_ATTEMPTS = 5;

function maskEmail(email) {
  const [local, domain] = String(email || '').split('@');
  if (!domain) return '***';
  const visible = local.slice(0, 2);
  return `${visible}${'*'.repeat(Math.max(2, local.length - 2))}@${domain}`;
}

function hashOtp(challengeId, otp, secret) {
  return crypto.createHmac('sha256', secret).update(`${challengeId}:${otp}`).digest('hex');
}

async function createAndSendOtpChallenge(userId, email, secret) {
  const challengeId = crypto.randomBytes(24).toString('hex');
  const otp = String(crypto.randomInt(100000, 1000000));
  const otpHash = hashOtp(challengeId, otp, secret);
  const now = new Date();
  const expiresAt = new Date(now.getTime() + OTP_EXPIRY_MS);
  const resendAvailableAt = new Date(now.getTime() + OTP_RESEND_COOLDOWN_MS);

  if (global.isMongoConnected) {
    await OtpChallenge.updateMany(
      { userId, verifiedAt: null, invalidatedAt: null },
      { $set: { invalidatedAt: now } }
    );
    await OtpChallenge.create({
      challengeId,
      userId,
      email,
      otpHash,
      expiresAt,
      resendAvailableAt
    });
  } else {
    if (!db.otpChallenges) db.otpChallenges = [];
    db.otpChallenges.forEach(c => {
      if (c.userId === userId && !c.verifiedAt && !c.invalidatedAt) {
        c.invalidatedAt = now.toISOString();
      }
    });
    db.otpChallenges.push({
      challengeId,
      userId,
      email,
      otpHash,
      expiresAt: expiresAt.toISOString(),
      resendAvailableAt: resendAvailableAt.toISOString(),
      attempts: 0,
      verifiedAt: null,
      invalidatedAt: null,
      createdAt: now.toISOString()
    });
    saveData();
  }

  await sendOtpEmail(email, otp);

  return {
    challengeId,
    maskedEmail: maskEmail(email),
    expiresInSeconds: 300,
    resendCooldownSeconds: 60
  };
}

const JWT_SECRET = process.env.JWT_SECRET || 'clauseguard_legaltech_jwt_secret_key_2026';

exports.register = async (req, res) => {
  try {
    const { name, email, password } = req.body;

    if (!name || !email || !password) {
      return res.status(400).json({ success: false, message: 'All fields (name, email, password) are required.' });
    }

    if (password.length < 6) {
      return res.status(400).json({ success: false, message: 'Password must be at least 6 characters long.' });
    }

    const normalizedEmail = email.toLowerCase().trim();

    if (global.isMongoConnected) {
      const existing = await User.findOne({ email: normalizedEmail });
      if (existing) {
        return res.status(400).json({ success: false, message: 'An account with this email already exists.' });
      }

      const hashedPassword = await bcrypt.hash(password, 10);
      const user = await User.create({
        name,
        email: normalizedEmail,
        password: hashedPassword
      });

      const token = jwt.sign({ id: user._id.toString(), email: user.email, name: user.name }, JWT_SECRET, { expiresIn: '7d' });

      return res.status(201).json({
        success: true,
        token,
        user: { id: user._id.toString(), name: user.name, email: user.email }
      });
    } else {
      // Local JSON Fallback
      const existing = db.users.find(u => u.email === normalizedEmail);
      if (existing) {
        return res.status(400).json({ success: false, message: 'An account with this email already exists.' });
      }

      const hashedPassword = await bcrypt.hash(password, 10);
      const newUser = {
        id: `user_${Date.now()}_${Math.floor(Math.random()*1000)}`,
        name,
        email: normalizedEmail,
        password: hashedPassword,
        createdAt: new Date().toISOString()
      };

      db.users.push(newUser);
      saveData();

      const token = jwt.sign({ id: newUser.id, email: newUser.email, name: newUser.name }, JWT_SECRET, { expiresIn: '7d' });

      return res.status(201).json({
        success: true,
        token,
        user: { id: newUser.id, name: newUser.name, email: newUser.email }
      });
    }
  } catch (error) {
    console.error('[Auth Register Error]', error);
    return res.status(500).json({ success: false, message: 'Server error during registration.' });
  }
};

exports.login = async (req, res) => {
  try {
    const { email, password } = req.body;

    if (!email || !password) {
      return res.status(400).json({ success: false, message: 'Email and password are required.' });
    }

    const normalizedEmail = email.toLowerCase().trim();

    let matchedUser = null;
    if (global.isMongoConnected) {
      const user = await User.findOne({ email: normalizedEmail });
      if (user && (await bcrypt.compare(password, user.password))) {
        matchedUser = { id: user._id.toString(), name: user.name, email: user.email };
      }
    } else {
      const user = db.users.find(u => u.email === normalizedEmail);
      if (user && (await bcrypt.compare(password, user.password))) {
        matchedUser = { id: user.id, name: user.name, email: user.email };
      }
    }

    if (!matchedUser) {
      return res.status(401).json({ success: false, message: 'Invalid email or password credentials.' });
    }

    const challenge = await createAndSendOtpChallenge(matchedUser.id, matchedUser.email, JWT_SECRET);
    return res.json({
      success: true,
      requiresOtp: true,
      ...challenge
    });
  } catch (error) {
    console.error('[Auth Login Error]', error);
    return res.status(500).json({ success: false, message: 'Server error during login.' });
  }
};

exports.verifyOtp = async (req, res) => {
  try {
    const { challengeId, otp } = req.body;
    if (!challengeId || !otp || !/^\d{6}$/.test(String(otp).trim())) {
      return res.status(400).json({ success: false, message: 'Valid challengeId and 6-digit OTP are required.' });
    }

    const cleanOtp = String(otp).trim();
    const now = new Date();
    let challenge;

    if (global.isMongoConnected) {
      challenge = await OtpChallenge.findOne({ challengeId });
    } else {
      challenge = (db.otpChallenges || []).find(c => c.challengeId === challengeId);
    }

    if (!challenge || challenge.verifiedAt || challenge.invalidatedAt) {
      return res.status(400).json({ success: false, message: 'Invalid or already used verification challenge.' });
    }

    if (new Date(challenge.expiresAt) <= now) {
      return res.status(400).json({ success: false, message: 'Verification code has expired. Please request a new code.' });
    }

    if (challenge.attempts >= OTP_MAX_ATTEMPTS) {
      return res.status(429).json({ success: false, message: 'Maximum verification attempts exceeded. Please request a new code.' });
    }

    const expectedHash = hashOtp(challengeId, cleanOtp, JWT_SECRET);
    const isMatch = crypto.timingSafeEqual(Buffer.from(expectedHash), Buffer.from(challenge.otpHash));

    if (!isMatch) {
      if (global.isMongoConnected) {
        await OtpChallenge.updateOne({ _id: challenge._id }, { $inc: { attempts: 1 } });
      } else {
        challenge.attempts += 1;
        saveData();
      }
      const remaining = Math.max(0, OTP_MAX_ATTEMPTS - (challenge.attempts + 1));
      return res.status(401).json({
        success: false,
        message: remaining > 0
          ? `Invalid verification code. ${remaining} attempt(s) remaining.`
          : 'Maximum verification attempts exceeded. Please request a new code.'
      });
    }

    // Atomic single-use mark
    if (global.isMongoConnected) {
      const updated = await OtpChallenge.findOneAndUpdate(
        { _id: challenge._id, verifiedAt: null, invalidatedAt: null },
        { $set: { verifiedAt: now } },
        { new: true }
      );
      if (!updated) {
        return res.status(400).json({ success: false, message: 'Verification code already used.' });
      }
      const user = await User.findById(challenge.userId);
      if (!user) {
        return res.status(404).json({ success: false, message: 'User account not found.' });
      }
      const token = jwt.sign({ id: user._id.toString(), email: user.email, name: user.name }, JWT_SECRET, { expiresIn: '7d' });
      return res.json({
        success: true,
        token,
        user: { id: user._id.toString(), name: user.name, email: user.email }
      });
    } else {
      challenge.verifiedAt = now.toISOString();
      saveData();
      const user = db.users.find(u => u.id === challenge.userId);
      if (!user) {
        return res.status(404).json({ success: false, message: 'User account not found.' });
      }
      const token = jwt.sign({ id: user.id, email: user.email, name: user.name }, JWT_SECRET, { expiresIn: '7d' });
      return res.json({
        success: true,
        token,
        user: { id: user.id, name: user.name, email: user.email }
      });
    }
  } catch (error) {
    console.error('[Verify OTP Error]', error.message);
    return res.status(500).json({ success: false, message: 'Server error during OTP verification.' });
  }
};

exports.resendOtp = async (req, res) => {
  try {
    const { challengeId } = req.body;
    if (!challengeId) {
      return res.status(400).json({ success: false, message: 'challengeId is required.' });
    }

    const now = new Date();
    let challenge;
    if (global.isMongoConnected) {
      challenge = await OtpChallenge.findOne({ challengeId });
    } else {
      challenge = (db.otpChallenges || []).find(c => c.challengeId === challengeId);
    }

    if (!challenge || challenge.verifiedAt) {
      return res.status(400).json({ success: false, message: 'Invalid verification session. Please sign in again.' });
    }

    if (new Date(challenge.resendAvailableAt) > now) {
      const waitSec = Math.ceil((new Date(challenge.resendAvailableAt) - now) / 1000);
      return res.status(429).json({ success: false, message: `Please wait ${waitSec}s before requesting a new code.` });
    }

    const nextChallenge = await createAndSendOtpChallenge(challenge.userId, challenge.email, JWT_SECRET);
    return res.json({
      success: true,
      requiresOtp: true,
      ...nextChallenge
    });
  } catch (error) {
    console.error('[Resend OTP Error]', error.message);
    return res.status(500).json({ success: false, message: 'Failed to resend verification code.' });
  }
};

function isAdminUser(user) {
  if (!user) return false;
  if (user.role === 'admin') return true;
  const adminEmail = (process.env.ADMIN_EMAIL || '').trim().toLowerCase();
  return Boolean(adminEmail && user.email && user.email.toLowerCase() === adminEmail);
}

exports.getMe = async (req, res) => {
  return res.json({
    success: true,
    user: req.user
  });
};

exports.getEmailHealth = async (req, res) => {
  if (!isAdminUser(req.user)) {
    return res.status(403).json({ success: false, message: 'Forbidden: Administrator access required.' });
  }
  const status = await verifyEmailConfig();
  return res.status(status.ok ? 200 : 503).json({ success: status.ok, ...status });
};

exports.sendTestEmailEndpoint = async (req, res) => {
  if (!isAdminUser(req.user)) {
    return res.status(403).json({ success: false, message: 'Forbidden: Administrator access required.' });
  }
  try {
    const result = await sendTestEmail(req.body?.recipient);
    return res.json({
      success: true,
      message: 'Test email delivered successfully.',
      messageId: result.messageId,
      recipient: result.recipient
    });
  } catch (error) {
    console.error('[Test Email Error]', error.message);
    return res.status(502).json({
      success: false,
      message: `Email delivery failed: ${error.message}`
    });
  }
};
