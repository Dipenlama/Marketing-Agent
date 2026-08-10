from sqlalchemy.orm import sessionmaker

from marketing_agent.infrastructure.auth.service import (
    AuthenticationError,
    AuthenticationService,
)
from marketing_agent.infrastructure.persistence.database import Base, create_database_engine


def create_service(tmp_path) -> AuthenticationService:
    engine = create_database_engine(f"sqlite+pysqlite:///{tmp_path / 'accounts.db'}")
    Base.metadata.create_all(engine)
    return AuthenticationService(sessionmaker(bind=engine, expire_on_commit=False))


def test_signup_login_profile_and_logout(tmp_path) -> None:
    service = create_service(tmp_path)
    token, user = service.signup(
        "Demo User", "demo@example.com", "Campaign123", "Example Studio"
    )

    assert user.email == "demo@example.com"
    assert service.user_for_token(token) is not None

    login_token, logged_in = service.login("DEMO@example.com", "Campaign123")
    assert logged_in.id == user.id

    updated = service.update_profile(
        user.id,
        display_name="Demo Marketer",
        organization="IMA Studio",
        job_title="Campaign Manager",
        bio="Builds thoughtful campaigns.",
        avatar_color="#F07A63",
    )
    assert updated.job_title == "Campaign Manager"
    assert updated.avatar_color == "#F07A63"

    service.logout(login_token)
    assert service.user_for_token(login_token) is None
    assert service.user_for_token(token) is not None


def test_duplicate_account_and_weak_password_are_rejected(tmp_path) -> None:
    service = create_service(tmp_path)
    try:
        service.signup("Demo User", "demo@example.com", "password", "")
        raise AssertionError("Weak password was accepted")
    except AuthenticationError as error:
        assert "one letter and one number" in str(error)

    service.signup("Demo User", "demo@example.com", "Campaign123", "")
    try:
        service.signup("Another User", "demo@example.com", "Campaign456", "")
        raise AssertionError("Duplicate account was accepted")
    except AuthenticationError as error:
        assert "already exists" in str(error)
