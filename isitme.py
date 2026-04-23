from fastapi import FastAPI, Request, Header, HTTPException
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import hashlib
import subprocess
import platform
import re
import httpx
from sqlmodel import SQLModel, Field, create_engine, Session, select
from datetime import datetime
from dotenv import load_dotenv
import os
import random
import string

load_dotenv()
DB_URL = os.getenv("DB_URL")
engine = create_engine(DB_URL)
limiter = Limiter(key_func=get_remote_address)
app = FastAPI()
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

class Check(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    time: datetime
    target: str
    ping: int
    latency: float
    http: int
    http_status: int

class APIKey(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    key_hash: str
    requests_today: int = 0
    daily_limit: int = 1000


@app.on_event("startup")
def on_startup():
    SQLModel.metadata.create_all(engine)

def ping_check(target):
    system = platform.system()

    if system == "Windows":
        param = "-n"
    else:
        param = "-c"
    
    try:
        result = subprocess.run(
        ["ping", param, "1", target],
        capture_output=True,
        text=True,
        timeout=5
        )

        if result.returncode != 0:
            return {"ping": 0, "latency": -1}
        
        match = re.search(r'time[=<](\d+\.?\d*)', result.stdout)
        latency = float(match.group(1)) if match else -1

        return {"ping": 1, "latency": latency}
    except subprocess.TimeoutExpired:
        return {"ping": 0, "latency": -1}

def get_http(target):
    try:
        check = httpx.get(target, timeout=5)
        return {"http": 1, "http_status": check.status_code}
    except httpx.TimeoutException:
        return {"http": 0, "http_status": -1}
    except httpx.RequestError:
        return {"http": 0, "http_status": -1}

def generate_key():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=8))

def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()

def validate_request(key, session):
    hashed_key = hash_key(key)

    api_key = session.exec(
        select(APIKey).where(APIKey.key_hash == hashed_key)
    ).first()
    
    if not api_key:
        raise HTTPException(status_code=403, detail="invalid_api_key")
    
    if api_key.requests_today >= api_key.daily_limit:
        raise HTTPException(status_code=429, detail="daily_limit_reached")
    
    api_key.requests_today += 1

    session.add(api_key)
    session.commit()

    return True


@app.post("/request")
@limiter.limit("10000/5minutes")
def request(target: str, api_key: str, request: Request):
    with Session(engine) as session:
        if not validate_request(api_key, session):
            return {"Error": "Service Error"}


        ping_status = ping_check(target)

        http_status = {"http": 0, "http_status": -1}
        if ping_status["ping"] == 1:
            http_status = get_http(target)
        
        output = {"ping": ping_status["ping"], "latency": ping_status["latency"], "http": http_status["http"], "http_status": http_status["http_status"]}

        log = Check(time=datetime.utcnow(), target=target, ping=output["ping"], latency=output["latency"], http=output["http"], http_status=output["http_status"])
        session.add(log)
        session.commit()

        return output


@app.get("/register")
def registration():
    key = generate_key()
    hashed_key = hash_key(key)

    log = APIKey(key_hash=hashed_key)

    with Session(engine) as session:
        session.add(log)
        session.commit()
    
    return {"key": key, "warning": "This will never be shown again. Save this."}