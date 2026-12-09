"""Minimal FastAPI adapter for the TOTP service.

Run with: uvicorn app:app --reload
The password check is intentionally outside this demo: create a challenge only
after your existing login flow has verified the first factor.
"""

import base64
import hashlib
import io
import os

import qrcode
from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

from totp_service import TOTPService

app = FastAPI(title="TOTP production harness")
service = TOTPService(
    db_path=os.environ.get("TOTP_DB", "totp.sqlite3"),
    issuer=os.environ.get("TOTP_ISSUER", "StackPractices Demo"),
)


class EnrollRequest(BaseModel):
    user_id: str
    email: str


class ConfirmRequest(BaseModel):
    user_id: str
    token: str


class ChallengeRequest(BaseModel):
    user_id: str


class VerifyRequest(BaseModel):
    challenge_id: str
    user_id: str
    token: str


def qr_data_url(uri: str) -> str:
    image = qrcode.make(uri)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


@app.post("/2fa/enroll")
def enroll(body: EnrollRequest):
    result = service.enroll(body.user_id, body.email)
    return {**result, "qr_data_url": qr_data_url(result["provisioning_uri"])}


@app.post("/2fa/confirm")
def confirm(body: ConfirmRequest):
    result = service.confirm(body.user_id, body.token)
    if not result["enabled"]:
        raise HTTPException(status_code=400, detail=result["reason"])
    return result


@app.post("/2fa/login-challenges", status_code=201)
def create_challenge(body: ChallengeRequest):
    # In a real application this is inside the password-login handler, not a
    # public endpoint. It exists here so the state machine is executable.
    return {"challenge_id": service.create_challenge(body.user_id), "expires_in": service.CHALLENGE_TTL_SECONDS}


@app.post("/2fa/verify")
def verify(body: VerifyRequest, response: Response, request: Request):
    if not service.consume_challenge(body.challenge_id, body.user_id):
        raise HTTPException(status_code=401, detail="invalid_or_expired_challenge")
    client_ip = request.client.host if request.client else "unknown"
    rate_key = hashlib.sha256(f"{body.user_id}|{client_ip}".encode()).hexdigest()[:32]
    result = service.verify(body.user_id, body.token, rate_limit_key=rate_key)
    if result.status == "accepted":
        return {"status": "accepted"}
    if result.status == "rate_limited":
        response.status_code = 429
    else:
        response.status_code = 401
    return {"status": result.status}


@app.delete("/2fa/{user_id}")
def disable(user_id: str, token: str):
    result = service.verify(user_id, token, rate_limit_key=f"disable:{user_id}")
    if not result.accepted:
        raise HTTPException(status_code=401, detail=result.status)
    service.disable(user_id)
    return {"disabled": True}
