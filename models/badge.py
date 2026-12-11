"""Achievement badge model for verified donor milestones."""

from datetime import datetime, timezone

from models import db


def utc_now():
    return datetime.now(timezone.utc)


class AchievementBadge(db.Model):
    """Earned recognition badge awarded strictly from verified actions/records."""

    __tablename__ = "achievement_badges"
    __table_args__ = (
        db.UniqueConstraint("donor_id", "badge_code", name="uq_donor_badge_code"),
    )

    id = db.Column(db.Integer, primary_key=True)
    donor_id = db.Column(db.Integer, db.ForeignKey("donors.id", ondelete="CASCADE"), nullable=False, index=True)
    badge_code = db.Column(db.String(50), nullable=False)
    badge_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    awarded_reason = db.Column(db.String(255), nullable=False)
    earned_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    donor = db.relationship("Donor", back_populates="badges")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "badge_code": self.badge_code,
            "badge_name": self.badge_name,
            "description": self.description,
            "awarded_reason": self.awarded_reason,
            "earned_at": self.earned_at.isoformat() if self.earned_at else None,
        }
