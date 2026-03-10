"""Application auth service (simple learning-friendly implementation)."""

from datetime import datetime, timedelta
from typing import Optional

import bcrypt
from jose import JWTError, jwt

from src.application.config import AppConfig


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def authenticate_user(fake_db: dict, username: str, password: str) -> Optional[dict]:
    user = fake_db.get(username)
    if not user:
        return None
    if not verify_password(password, user["hashed_password"]):
        return None
    return user


def create_access_token(config: AppConfig, data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=config.jwt_expire_minutes))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, config.jwt_secret_key, algorithm=config.jwt_algorithm)


def decode_token(config: AppConfig, token: str) -> dict:
    return jwt.decode(token, config.jwt_secret_key, algorithms=[config.jwt_algorithm])


def token_username(config: AppConfig, token: str) -> Optional[str]:
    try:
        payload = decode_token(config, token)
    except JWTError:
        return None
    return payload.get("sub")

