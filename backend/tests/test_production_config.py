from app.core.config import Settings


def test_production_rejects_local_http_cors_origins():
    settings = Settings(
        environment="production",
        jwt_secret_key="a" * 48,
        bootstrap_admin_token="b" * 48,
        database_url="postgresql://user:pass@db.example.com/app",
        cors_origins="https://greenvita.example.com,http://localhost:5173",
    )

    issues = settings.production_security_issues()

    assert any("Every production CORS origin must use HTTPS" in issue for issue in issues)


def test_production_accepts_explicit_https_cors_origins():
    settings = Settings(
        environment="production",
        jwt_secret_key="a" * 48,
        bootstrap_admin_token="b" * 48,
        database_url="postgresql://user:pass@db.example.com/app",
        cors_origins="https://greenvita.example.com,https://admin.greenvita.example.com",
    )

    assert settings.production_security_issues() == []
