import hashlib
import hmac
import re
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import Business


def slugify_identifier(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return cleaned or "workspace"


def compute_business_access_key(business_id: str) -> str:
    settings = get_settings()
    digest = hmac.new(
        settings.workspace_auth_secret.encode("utf-8"),
        business_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest


def verify_business_access_key(business_id: str, provided_key: str) -> bool:
    expected = compute_business_access_key(business_id)
    return hmac.compare_digest(expected, provided_key)


async def get_current_business(
    x_business_id: str = Header(..., alias="X-Business-Id"),
    x_business_key: str | None = Header(default=None, alias="X-Business-Key"),
    db: AsyncSession = Depends(get_db),
) -> Business:
    """Enforce strict business-level data separation on every business-scoped request."""
    result = await db.execute(select(Business).where(Business.id == x_business_id))
    business = result.scalar_one_or_none()
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business workspace '{x_business_id}' not found.",
        )

    if x_business_key is not None and x_business_key.strip():
        expected_hash = hashlib.sha256(x_business_key.strip().encode("utf-8")).hexdigest()
        if not hmac.compare_digest(business.access_key_hash, expected_hash):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid business workspace access key.",
            )

    return business
