import os, json

# Detta krävs eftersom intelisense hatar mig
DB_BASE_PATH_ = os.getenv("DB_BASE_PATH")
assert DB_BASE_PATH_ is not None
DB_BASE_PATH: str = DB_BASE_PATH_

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

def init_db():
    db = Database("main_db.json")
    if not db.exists():
        db.write({})
    return db
