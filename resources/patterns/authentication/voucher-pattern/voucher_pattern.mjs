// HMAC-signed vouchers: issue short-lived claims, verify without a lookup.
import crypto from "node:crypto";

const SECRET_KEY = "shared-secret-key-between-services";

function signVoucher(voucher) {
  const payload = JSON.stringify(voucher);
  const signature = crypto
    .createHmac("sha256", SECRET_KEY)
    .update(payload)
    .digest("base64url");
  return Buffer.from(payload).toString("base64url") + "." + signature;
}

function verifyVoucher(token) {
  try {
    const [payloadB64, sig] = token.split(".");
    const payload = JSON.parse(Buffer.from(payloadB64, "base64url").toString());

    const expectedSig = crypto
      .createHmac("sha256", SECRET_KEY)
      .update(Buffer.from(payloadB64, "base64url"))
      .digest("base64url");

    if (
      sig.length !== expectedSig.length ||
      !crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expectedSig))
    ) {
      return null;
    }

    if (Date.now() / 1000 > payload.expires_at) return null;
    return payload;
  } catch {
    return null;
  }
}

function issueVoucher(userId, permissions) {
  const voucher = {
    issuer: "auth-service",
    subject: userId,
    claims: { permissions, tenant: "acme" },
    issued_at: Date.now() / 1000,
    expires_at: Date.now() / 1000 + 300,
  };
  return signVoucher(voucher);
}

function handleRequest(authHeader) {
  const token = authHeader.replace("Bearer ", "");
  const voucher = verifyVoucher(token);
  if (!voucher) throw new Error("Invalid or expired voucher");
  if (!voucher.claims.permissions.includes("read:reports")) {
    throw new Error("Insufficient permissions");
  }
  return `Report delivered to ${voucher.subject}`;
}

const token = issueVoucher("user-123", ["read:reports", "write:reports"]);
console.log(handleRequest(`Bearer ${token}`));
try {
  handleRequest(`Bearer ${token.slice(0, -4)}AAAA`);
} catch (e) {
  console.log("Tampered voucher rejected:", e.message);
}
