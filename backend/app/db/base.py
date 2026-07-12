from sqlalchemy.orm import declarative_base

# Single shared Base — every model in app/models imports this.
# Alembic's env.py points target_metadata at Base.metadata, so any
# model that doesn't import from here won't be picked up by migrations.
Base = declarative_base()
