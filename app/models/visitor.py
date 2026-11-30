import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from flask import current_app

from app.extensions import db
from app.utils import sast_today


def _fernet_for(secret: str) -> Fernet:
    key = hashlib.sha256(b"opelss-visitor-id-number:" + secret.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def _id_cipher() -> MultiFernet:
    """Cipher for visitor ID numbers.

    New values are encrypted with VISITOR_ID_KEY when it is set (shared with the
    self-service portal backend), otherwise with SECRET_KEY. Decryption accepts
    either, so ID numbers stored under SECRET_KEY stay readable. If both keys
    are lost or changed, stored ID numbers can no longer be decrypted.
    """
    secrets = [current_app.config.get("VISITOR_ID_KEY"), current_app.config["SECRET_KEY"]]
    unique = [s for i, s in enumerate(secrets) if s and s not in secrets[:i]]
    return MultiFernet([_fernet_for(s) for s in unique])


class Visitor(db.Model):
    __tablename__ = "visitors"

    id = db.Column(db.Integer, primary_key=True)
    visitor_name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    student_number = db.Column(db.String(8))
    cellphone_number = db.Column(db.String(20))
    sace_number = db.Column(db.String(8))
    id_number_encrypted = db.Column(db.String(255))
    purpose = db.Column(db.Text, nullable=False)
    visit_date = db.Column(db.Date, nullable=False, default=sast_today)
    lab_id = db.Column(db.Integer, db.ForeignKey("labs.id"), nullable=False)

    lab = db.relationship("Lab", back_populates="visitors")

    @property
    def id_number(self):
        """Decrypted SA ID number, or None if not captured / unreadable."""
        if not self.id_number_encrypted:
            return None
        try:
            return _id_cipher().decrypt(self.id_number_encrypted.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError):
            return None

    @id_number.setter
    def id_number(self, value):
        if not value:
            self.id_number_encrypted = None
            return
        self.id_number_encrypted = _id_cipher().encrypt(value.encode("utf-8")).decode("ascii")

    def __repr__(self):
        return f"<Visitor {self.visitor_name} on {self.visit_date}>"
