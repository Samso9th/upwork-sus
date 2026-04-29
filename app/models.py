import os
import pyotp
import base64
import sqlalchemy as sa
import sqlalchemy.orm as so
from flask_login import UserMixin
from typing import Optional
from werkzeug.security import check_password_hash, generate_password_hash

from app import db, login


@login.user_loader
def load_user(id: str) -> "User":
    return db.session.get(User, int(id))


class User(UserMixin, db.Model):
    id: so.Mapped[int] = so.mapped_column(primary_key=True)
    username: so.Mapped[str] = so.mapped_column(sa.String(64), index=True, unique=True)
    password_hash: so.Mapped[Optional[str]] = so.mapped_column(sa.String(256))
    otp_secret: so.Mapped[Optional[str]] = so.mapped_column(sa.String(32))
    otp_enabled: so.Mapped[bool] = so.mapped_column(
        sa.Boolean,
        default=False,
        server_default="0",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def get_totp_uri(self) -> str:
        return pyotp.totp.TOTP(self.otp_secret).provisioning_uri(
            name=self.username,
            issuer_name="DEX Scanner",
        )

    def verify_totp(self, token: str) -> bool:
        totp = pyotp.TOTP(self.otp_secret)
        return totp.verify(token)

    def generate_otp_secret(self) -> None:
        self.otp_secret = base64.b32encode(os.urandom(10)).decode("utf-8")
