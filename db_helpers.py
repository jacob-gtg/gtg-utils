import os, json

# Detta krävs eftersom intelisense hatar mig
DB_BASE_PATH_ = os.getenv("DB_BASE_PATH")
assert DB_BASE_PATH_ is not None
DB_BASE_PATH: str = DB_BASE_PATH_

LATEST_DB_VERSION = 1

class Database:
    def __init__(self, name: str):
        self.path: str = os.path.join(DB_BASE_PATH, name)

    def read(self) -> dict:
        with open(self.path, "r") as f:
            return json.load(f)

    def write(self, data: dict):
        with open(self.path, "w") as f:
            json.dump(data, f)

    def exists(self):
        return os.path.exists(self.path)

def migrate(dbl: dict):
    current_version = dbl["version"] if "version" in dbl else 0
    if current_version == 0:
        current_version = 1
        dbl = {"day-statuses": dbl}

    dbl["version"] = current_version
    return dbl

def init_db():
    db = Database("main_db.json")
    if not db.exists():
        db.write({})
    dbl = db.read()

    if (dbl["version"] if "version" in dbl else 0) < LATEST_DB_VERSION:
        dbl = migrate(dbl)

    db.write(dbl)
    return db
