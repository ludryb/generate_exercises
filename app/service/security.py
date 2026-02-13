from passlib.context import CryptContext

PWD = CryptContext(schemes=["bcrypt_sha256", "bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return PWD.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return PWD.verify(plain_password, hashed_password)

