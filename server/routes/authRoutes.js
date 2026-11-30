const express = require('express');
const router = express.Router();
const authController = require('../controllers/authController');
const authMiddleware = require('../middleware/authMiddleware');
const { authLimiter } = require('../middleware/rateLimiter');

router.post('/register', authLimiter, authController.register);
router.post('/login', authLimiter, authController.login);
router.post('/verify-otp', authLimiter, authController.verifyOtp);
router.post('/resend-otp', authLimiter, authController.resendOtp);
router.get('/me', authMiddleware, authController.getMe);
router.get('/email-health', authMiddleware, authController.getEmailHealth);
router.post('/test-email', authMiddleware, authController.sendTestEmailEndpoint);

module.exports = router;

