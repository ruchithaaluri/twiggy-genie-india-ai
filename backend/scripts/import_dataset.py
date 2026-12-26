import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, SessionLocal, engine
from app.models import *  # noqa: F401, F403
from app.services.dataset_importer import import_dataset


def main() -> None:
    parser = argparse.ArgumentParser(description="Import Twiggy Genie v1 dataset into the database.")
    parser.add_argument("--dataset-dir", type=str, default=None, help="Path to dataset directory")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        stats = import_dataset(db, args.dataset_dir)
        print(json.dumps(stats, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
