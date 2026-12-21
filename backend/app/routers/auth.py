import hashlib
import logging
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app import config
from app.database import get_db
from app.dependencies import get_current_user
from app.models import CreatorProfile, PasswordResetToken, User, UserRole
from app.schemas import LoginRequest, RegisterRequest, TokenOut, UserOut
from app.security import create_access_token, hash_password, verify_password
from app.workspace_access import create_workspace_membership, user_response


router = APIRouter(prefix="/auth", tags=["authentication"])
logger = logging.getLogger(__name__)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=128)
    password: str = Field(min_length=8, max_length=128)


def _send_reset_link(user: User, link: str) -> None:
    subject = "Reset your CreatorIQ password"
    body = (
        f"Hello {user.full_name},\n\nUse this link to reset your CreatorIQ password. "
        f"It expires in 30 minutes and can only be used once:\n\n{link}\n\n"
        "If you did not request this, you can ignore this email."
    )
    if config.RESEND_API_KEY and config.RESEND_FROM_EMAIL:
        try:
            response = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {config.RESEND_API_KEY}"},
                json={
                    "from": config.RESEND_FROM_EMAIL,
                    "to": [user.email],
                    "subject": subject,
                    "text": body,
                    "html": (
                        "<p>Use the link below to reset your CreatorIQ password. "
                        "It expires in 30 minutes and can only be used once.</p>"
                        f'<p><a href="{link}">Reset your password</a></p>'
                        "<p>If you did not request this, you can ignore this email.</p>"
                    ),
                },
                timeout=15,
            )
            response.raise_for_status()
        except httpx.HTTPError:
            logger.exception("Could not send password reset email through Resend.")
    elif config.SMTP_HOST and config.SMTP_FROM_EMAIL:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = config.SMTP_FROM_EMAIL
        message["To"] = user.email
        message.set_content(body)
        try:
            if config.SMTP_PORT == 465:
                with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=10) as server:
                    if config.SMTP_USERNAME:
                        server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
                    server.send_message(message)
            else:
                with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=10) as server:
                    server.starttls()
                    if config.SMTP_USERNAME:
                        server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
                    server.send_message(message)
        except (OSError, smtplib.SMTPException):
            logger.exception("Could not send password reset email.")
            if config.APP_ENV in {"development", "local"}:
                logger.info("Development password reset link for %s: %s", user.email, link)
    elif config.APP_ENV in {"development", "local"}:
        logger.info("Development password reset link for %s: %s", user.email, link)
    else:
        logger.warning("Password reset email is unavailable because no email provider is configured.")


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email, User.is_active.is_(True)))
    if user is not None:
        now = datetime.now(timezone.utc)
        for existing in db.scalars(select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )).all():
            existing.used_at = now
        raw_token = secrets.token_urlsafe(32)
        db.add(PasswordResetToken(
            user_id=user.id,
            token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=now + timedelta(minutes=30),
        ))
        db.commit()
        _send_reset_link(user, f"{config.FRONTEND_URL}/reset-password?token={raw_token}")
    response = {"message": "If an active account matches that email, password reset instructions have been sent."}
    email_configured = bool(
        (config.RESEND_API_KEY and config.RESEND_FROM_EMAIL)
        or (config.SMTP_HOST and config.SMTP_FROM_EMAIL)
    )
    if config.APP_ENV in {"development", "local"} and not email_configured:
        response["delivery_hint"] = "For local development, check the backend terminal for the reset link."
    return response


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
    reset = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    now = datetime.now(timezone.utc)
    expires_at = reset.expires_at if reset else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if reset is None or reset.used_at is not None or expires_at <= now:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or has expired. Request a new one.")
    user = db.get(User, reset.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or has expired. Request a new one.")
    user.password_hash = hash_password(payload.password)
    for outstanding in db.scalars(select(PasswordResetToken).where(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
    )).all():
        outstanding.used_at = now
    db.commit()
    return {"message": "Your password has been reset. You can now sign in."}


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    user = User(
        email=payload.email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole(payload.workspace_type.value),
    )
    user.creator_profile = CreatorProfile()
    db.add(user)
    try:
        db.flush()
        workspace_type = payload.workspace_type.value
        label = {"creator": "creator space", "agency": "agency workspace", "marketing": "marketing workspace"}[workspace_type]
        create_workspace_membership(db, user, f"{user.full_name}'s {label}", workspace_type)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    user = db.scalar(select(User).options(joinedload(User.creator_profile)).where(User.id == user.id))
    return user_response(db, user)


@router.post("/login", response_model=TokenOut)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive.",
        )
    return TokenOut(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut)
def read_current_user(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_response(db, user)
