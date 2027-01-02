import os
from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy.orm import Session

from database import get_db
from models import UserProfile

bearer = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def _jwks_client():
    project_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    if not project_url.startswith("https://"):
        raise RuntimeError("SUPABASE_URL must be configured with HTTPS")
    return PyJWKClient(project_url + "/auth/v1/.well-known/jwks.json", cache_jwk_set=True, lifespan=600)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Login required")
    issuer = os.getenv("SUPABASE_URL", "").rstrip("/") + "/auth/v1"
    if issuer == "/auth/v1":
        raise HTTPException(503, "Identity provider is not configured")
    try:
        key = _jwks_client().get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(
            credentials.credentials,
            key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
        user_id = UUID(claims["sub"])
    except Exception:
        raise HTTPException(401, "Invalid or expired access token")
    profile = db.get(UserProfile, user_id)
    is_configured_owner = bool(os.getenv("STS_OWNER_USER_ID")) and str(user_id) == os.getenv("STS_OWNER_USER_ID")
    if profile is None:
        phone = claims.get("phone") or ""
        if not phone:
            raise HTTPException(403, "Verified phone number is required")
        profile = UserProfile(id=user_id, phone=phone,
                              role="owner" if is_configured_owner else "customer")
        db.add(profile)
        db.commit()
        db.refresh(profile)
    elif is_configured_owner and profile.role != "owner":
        profile.role = "owner"
        db.commit()
        db.refresh(profile)
    if not profile.active:
        raise HTTPException(403, "Account is suspended")
    return {"id": user_id, "profile": profile, "claims": claims}


def require_roles(*roles):
    def dependency(user=Depends(current_user)):
        if user["profile"].role not in roles:
            raise HTTPException(403, "Insufficient role permission")
        return user
    return dependency


def require_owner(user=Depends(current_user)):
    owner_id = os.getenv("STS_OWNER_USER_ID", "")
    if not owner_id or str(user["id"]) != owner_id:
        raise HTTPException(403, "Owner access denied")
    if user["claims"].get("aal") != "aal2":
        raise HTTPException(403, "Owner actions require verified MFA (AAL2)")
    return user
