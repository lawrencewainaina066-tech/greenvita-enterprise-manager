from app.core.config import Settings


def test_standard_postgres_url_uses_psycopg_driver():
    settings = Settings(
        database_url="postgresql://demo:placeholder@ep-example.neon.tech/app?sslmode=require",
    )

    assert settings.sqlalchemy_database_url == (
        "postgresql+psycopg://demo:placeholder@ep-example.neon.tech/app?sslmode=require"
    )


def test_explicit_psycopg_and_sqlite_urls_are_unchanged():
    postgres = Settings(database_url="postgresql+psycopg://demo:placeholder@db/app")
    sqlite = Settings(database_url="sqlite:///./test.db")

    assert postgres.sqlalchemy_database_url == postgres.database_url
    assert sqlite.sqlalchemy_database_url == sqlite.database_url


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
