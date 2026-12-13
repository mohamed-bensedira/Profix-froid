from decimal import Decimal
from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ProFix Froid API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./profix-dev.db"
    # Pool de connexions (ignoré pour SQLite)
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout: int = Field(default=30, ge=1, le=300)
    db_pool_recycle: int = Field(default=1800, ge=60, le=86400)
    secret_key: str = Field(default="CHANGE-ME-IN-ENVIRONMENT-AT-LEAST-32-CHARS", min_length=32)
    access_token_minutes: int = Field(default=30, ge=5, le=1440)
    cookie_secure: bool = False
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = Field(default=8, ge=1, le=25)

    # Verrouillage de compte et MFA
    max_failed_logins: int = Field(default=5, ge=3, le=20)
    lockout_minutes: int = Field(default=15, ge=1, le=1440)
    mfa_issuer: str = "ProFix Froid"
    password_reset_minutes: int = Field(default=30, ge=5, le=240)

    # E-mail (laisser SMTP_HOST vide pour journaliser les messages au lieu de les envoyer)
    public_base_url: str = "http://localhost:8080"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "ProFix Froid <no-reply@profix.example.dz>"
    smtp_starttls: bool = True

    # Planificateur de maintenances préventives
    scheduler_enabled: bool = False
    scheduler_interval_minutes: int = Field(default=360, ge=5, le=1440)
    scheduler_months_ahead: int = Field(default=3, ge=1, le=12)

    # Mentions légales des documents commerciaux
    company_name: str = ""
    company_address: str = ""
    company_phone: str = ""
    company_email: str = ""
    company_nif: str = ""
    company_rc: str = ""
    company_nis: str = ""
    company_ai: str = ""
    company_rib: str = ""
    default_tva_rate: Decimal = Decimal("19.00")
    invoice_due_days: int = Field(default=30, ge=0, le=365)
    quote_validity_days: int = Field(default=30, ge=1, le=365)

    @property
    def legal_identity_configured(self) -> bool:
        return bool(self.company_name.strip() and self.company_nif.strip() and self.company_address.strip())

    @property
    def allowed_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.app_env.lower() == "production":
            if self.secret_key.startswith(("CHANGE-ME", "REPLACE_WITH")):
                raise ValueError("SECRET_KEY doit être remplacée par une valeur aléatoire avant la production")
            if len(self.secret_key) < 48:
                raise ValueError("SECRET_KEY doit contenir au moins 48 caractères aléatoires en production")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE=true est obligatoire en production")
            if not self.allowed_origin_list or any(not origin.startswith("https://") for origin in self.allowed_origin_list):
                raise ValueError("ALLOWED_ORIGINS doit contenir l'origine HTTPS publique en production")
            if not self.public_base_url.startswith("https://"):
                raise ValueError("PUBLIC_BASE_URL doit être une URL HTTPS en production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
