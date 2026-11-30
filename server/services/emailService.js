const nodemailer = require('nodemailer');

function getSmtpConfig() {
  const host = (process.env.SMTP_HOST || '').trim();
  const port = parseInt(process.env.SMTP_PORT || '587', 10);
  const user = (process.env.SMTP_USER || '').trim();
  const pass = (process.env.SMTP_PASS || '').trim();
  const from = (process.env.SMTP_FROM || user).trim();

  if (!host || !user || !pass) {
    return null;
  }

  return {
    host,
    port,
    secure: port === 465,
    auth: { user, pass },
    from
  };
}

function createTransporter(cfg) {
  return nodemailer.createTransport({
    host: cfg.host,
    port: cfg.port,
    secure: cfg.secure,
    auth: cfg.auth,
    connectionTimeout: 10000,
    greetingTimeout: 10000
  });
}

/**
 * Health-check function to verify SMTP connectivity without exposing credentials.
 */
async function verifyEmailConfig() {
  const cfg = getSmtpConfig();
  if (!cfg) {
    return {
      configured: false,
      ok: false,
      message: 'SMTP environment variables (SMTP_HOST, SMTP_USER, SMTP_PASS) are not configured.'
    };
  }

  try {
    const transporter = createTransporter(cfg);
    await transporter.verify();
    return {
      configured: true,
      ok: true,
      host: cfg.host,
      port: cfg.port,
      message: 'SMTP connection verified successfully.'
    };
  } catch (err) {
    return {
      configured: true,
      ok: false,
      host: cfg.host,
      port: cfg.port,
      message: `SMTP verification failed: ${err.message}`
    };
  }
}

/**
 * Send a real test email to the configured test recipient.
 * Never falls back to mock delivery in production.
 */
async function sendTestEmail(recipient) {
  const cfg = getSmtpConfig();
  if (!cfg) {
    throw new Error('SMTP is not configured. Set SMTP_HOST, SMTP_PORT, SMTP_USER, and SMTP_PASS.');
  }

  const target = (recipient || process.env.TEST_EMAIL_RECIPIENT || '').trim();
  if (!target) {
    throw new Error('No test recipient specified. Set TEST_EMAIL_RECIPIENT or provide recipient in request.');
  }

  const transporter = createTransporter(cfg);
  const info = await transporter.sendMail({
    from: cfg.from,
    to: target,
    subject: 'ClauseGuard AI — SMTP Configuration Test',
    text: `This is a live SMTP configuration test from ClauseGuard AI (${new Date().toISOString()}).`,
    html: `<p>This is a live SMTP configuration test from <strong>ClauseGuard AI</strong>.</p><p>Timestamp: ${new Date().toISOString()}</p>`
  });

  return {
    success: true,
    messageId: info.messageId,
    recipient: target
  };
}

/**
 * Send a 6-digit OTP verification email using ClauseGuard AI branding.
 * Never logs the OTP value.
 */
async function sendOtpEmail(recipient, otp) {
  const cfg = getSmtpConfig();
  if (!cfg) {
    throw new Error('SMTP is not configured. Unable to deliver verification code.');
  }

  const transporter = createTransporter(cfg);
  const html = `
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8" /></head>
<body style="margin:0;padding:0;background-color:#0B0A08;font-family:Georgia,'Times New Roman',serif;color:#EDE5D5;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background-color:#0B0A08;padding:32px 16px;">
    <tr>
      <td align="center">
        <table width="100%" style="max-width:520px;background-color:#12100D;border:1px solid #2D261C;border-radius:12px;padding:32px;">
          <tr>
            <td align="center" style="padding-bottom:20px;border-bottom:1px solid #231F19;">
              <div style="font-size:20px;font-weight:bold;color:#E5C38E;letter-spacing:0.5px;">ClauseGuard AI</div>
              <div style="font-size:12px;color:#A99E8C;font-family:Arial,sans-serif;margin-top:4px;">Two-Factor Authentication</div>
            </td>
          </tr>
          <tr>
            <td style="padding:24px 0;font-family:Arial,sans-serif;font-size:14px;line-height:1.6;color:#D5CEBF;">
              <p style="margin:0 0 16px;">Use the verification code below to complete your sign-in to <strong>ClauseGuard AI</strong>:</p>
              <div style="background-color:#171410;border:1px solid #C8A97E;border-radius:8px;padding:18px;text-align:center;margin:20px 0;">
                <span style="font-family:monospace;font-size:32px;font-weight:bold;letter-spacing:8px;color:#E5C38E;">${otp}</span>
              </div>
              <p style="margin:0 0 12px;font-size:13px;color:#EDE5D5;">This code expires in <strong>5 minutes</strong>.</p>
              <p style="margin:0;font-size:12px;color:#8C806F;">Security notice: Never share this code with anyone. ClauseGuard AI staff will never ask for your verification code.</p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>`;

  const info = await transporter.sendMail({
    from: cfg.from,
    to: recipient,
    subject: 'ClauseGuard AI — Your 6-Digit Verification Code',
    text: `Your ClauseGuard AI verification code is: ${otp}. It expires in 5 minutes. Never share this code with anyone.`,
    html
  });

  return { success: true, messageId: info.messageId };
}

module.exports = {
  verifyEmailConfig,
  sendTestEmail,
  sendOtpEmail
};
