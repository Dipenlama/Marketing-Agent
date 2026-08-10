import base64
import hashlib
import hmac
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from marketing_agent.domain.entities.campaign import utc_now
from marketing_agent.infrastructure.persistence.database import get_session_factory
from marketing_agent.infrastructure.persistence.models import UserModel, UserSessionModel


PASSWORD_ITERATIONS = 310_000
SESSION_DAYS = 30


class AuthenticationError(ValueError):
    pass


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    email: str
    display_name: str
    organization: str
    job_title: str
    bio: str
    avatar_color: str
    created_at: datetime
    updated_at: datetime


class AuthenticationService:
    def __init__(self, session_factory: Callable[[], Session] | None = None) -> None:
        self._session_factory = session_factory or get_session_factory()

    def signup(
        self, display_name: str, email: str, password: str, organization: str = ""
    ) -> tuple[str, AuthenticatedUser]:
        normalized_email = self._normalize_email(email)
        clean_name = display_name.strip()
        if len(clean_name) < 2:
            raise AuthenticationError("Enter your full name.")
        self._validate_password(password)
        with self._session_factory() as session:
            if session.scalar(select(UserModel).where(UserModel.email == normalized_email)):
                raise AuthenticationError("An account already exists for this email.")
            user = UserModel(
                email=normalized_email,
                display_name=clean_name,
                password_hash=self._hash_password(password),
                organization=organization.strip(),
                avatar_color=self._avatar_color(normalized_email),
            )
            session.add(user)
            session.flush()
            token = self._create_session(session, user.id)
            session.commit()
            return token, self._serialize(user)

    def login(self, email: str, password: str) -> tuple[str, AuthenticatedUser]:
        normalized_email = self._normalize_email(email)
        with self._session_factory() as session:
            user = session.scalar(select(UserModel).where(UserModel.email == normalized_email))
            if user is None or not user.password_hash:
                raise AuthenticationError("Email or password is incorrect.")
            if not self._verify_password(password, user.password_hash):
                raise AuthenticationError("Email or password is incorrect.")
            session.execute(
                delete(UserSessionModel).where(UserSessionModel.expires_at <= utc_now())
            )
            token = self._create_session(session, user.id)
            session.commit()
            return token, self._serialize(user)

    def user_for_token(self, token: str) -> AuthenticatedUser | None:
        if not token:
            return None
        with self._session_factory() as session:
            model = session.scalar(
                select(UserSessionModel).where(
                    UserSessionModel.token_hash == self._token_hash(token)
                )
            )
            if model is None or self._as_utc(model.expires_at) <= utc_now():
                if model is not None:
                    session.delete(model)
                    session.commit()
                return None
            user = session.get(UserModel, model.user_id)
            if user is None:
                return None
            model.last_used_at = utc_now()
            session.commit()
            return self._serialize(user)

    def logout(self, token: str) -> None:
        with self._session_factory() as session:
            session.execute(
                delete(UserSessionModel).where(
                    UserSessionModel.token_hash == self._token_hash(token)
                )
            )
            session.commit()

    def update_profile(
        self,
        user_id: str,
        display_name: str,
        organization: str,
        job_title: str,
        bio: str,
        avatar_color: str,
    ) -> AuthenticatedUser:
        clean_name = display_name.strip()
        if len(clean_name) < 2:
            raise AuthenticationError("Enter your full name.")
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", avatar_color):
            raise AuthenticationError("Choose a valid profile color.")
        with self._session_factory() as session:
            user = session.get(UserModel, user_id)
            if user is None:
                raise AuthenticationError("Account not found.")
            user.display_name = clean_name
            user.organization = organization.strip()
            user.job_title = job_title.strip()
            user.bio = bio.strip()
            user.avatar_color = avatar_color.upper()
            user.updated_at = utc_now()
            session.commit()
            return self._serialize(user)

    def _create_session(self, session, user_id: str) -> str:
        token = secrets.token_urlsafe(40)
        session.add(
            UserSessionModel(
                user_id=user_id,
                token_hash=self._token_hash(token),
                expires_at=utc_now() + timedelta(days=SESSION_DAYS),
            )
        )
        return token

    def _hash_password(self, password: str) -> str:
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
        )
        return "$".join(
            (
                "pbkdf2_sha256",
                str(PASSWORD_ITERATIONS),
                base64.urlsafe_b64encode(salt).decode("ascii"),
                base64.urlsafe_b64encode(digest).decode("ascii"),
            )
        )

    def _verify_password(self, password: str, encoded: str) -> bool:
        try:
            algorithm, iterations, salt, expected = encoded.split("$", 3)
            if algorithm != "pbkdf2_sha256":
                return False
            digest = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                base64.urlsafe_b64decode(salt),
                int(iterations),
            )
            return hmac.compare_digest(
                base64.urlsafe_b64encode(digest).decode("ascii"), expected
            )
        except (ValueError, TypeError):
            return False

    def _validate_password(self, password: str) -> None:
        if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(
            r"\d", password
        ):
            raise AuthenticationError(
                "Use at least 8 characters with one letter and one number."
            )

    def _normalize_email(self, email: str) -> str:
        normalized = email.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", normalized):
            raise AuthenticationError("Enter a valid email address.")
        return normalized

    def _token_hash(self, token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _avatar_color(self, email: str) -> str:
        colors = ("#56CBB3", "#F07A63", "#D7C96F", "#63A8D4", "#B78AD6")
        return colors[int(hashlib.sha256(email.encode()).hexdigest()[:4], 16) % len(colors)]

    def _serialize(self, user: UserModel) -> AuthenticatedUser:
        return AuthenticatedUser(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            organization=user.organization or "",
            job_title=user.job_title or "",
            bio=user.bio or "",
            avatar_color=user.avatar_color or "#56CBB3",
            created_at=user.created_at,
            updated_at=user.updated_at or user.created_at,
        )

    def _as_utc(self, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
