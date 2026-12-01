import os, jwt
from datetime import datetime, timedelta, timezone

JWT_SECRET = os.getenv("JWT_SECRET")
ALGORITHM = "HS256"

def make_jwt(uid, ttl: timedelta):
    payload = {
        "sub": str(uid),
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + ttl,
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)
    return token

if __name__ == "__main__":
    uid = input("Ange UID: ")
    ttl_inp = input("Ange ttl (Ex: minutes=15): ")
    token = make_jwt(uid, timedelta(**{x.split("=")[0]: int(x.split("=")[1]) for x in ttl_inp.split()}))
    print(
        f"https://gtg-utils-production.up.railway.app/link/?token={token}"
    )