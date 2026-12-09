"""Add Phase 2 source registry, import batches and provenance links."""
from alembic import op
from app.database import Base
from app import models

revision = "0002_phase2_data"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    # Metadata create_all creates only missing Phase 2 tables on existing databases.
    Base.metadata.create_all(bind=op.get_bind(), tables=[
        models.DataSource.__table__,
        models.ImportBatch.__table__,
        models.ProductSourceLink.__table__,
    ])

def downgrade():
    bind = op.get_bind()
    models.ProductSourceLink.__table__.drop(bind=bind, checkfirst=True)
    models.ImportBatch.__table__.drop(bind=bind, checkfirst=True)
    models.DataSource.__table__.drop(bind=bind, checkfirst=True)
