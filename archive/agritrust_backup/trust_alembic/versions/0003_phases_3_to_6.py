"""Add scanning, assessment, reporting, alerts and price observation tables."""
from alembic import op
from app.database import Base
from app import models

revision = "0003_phases_3_6"
down_revision = "0002_phase2_data"
branch_labels = None
depends_on = None

def upgrade():
    Base.metadata.create_all(bind=op.get_bind(), tables=[
        models.OCRScan.__table__,
        models.RiskAssessment.__table__,
        models.ReportAttachment.__table__,
        models.PriceObservation.__table__,
        models.FarmerAlert.__table__,
        models.ReportReviewEvent.__table__,
    ])

def downgrade():
    bind = op.get_bind()
    for table in [
        models.ReportReviewEvent.__table__, models.FarmerAlert.__table__,
        models.PriceObservation.__table__, models.ReportAttachment.__table__,
        models.RiskAssessment.__table__, models.OCRScan.__table__,
    ]:
        table.drop(bind=bind, checkfirst=True)
