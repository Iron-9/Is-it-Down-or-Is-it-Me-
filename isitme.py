from fastapi import FastAPI, Request
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import subprocess
import platform
import re
import httpx
from sqlmodel import SQLModel, Field, create_engine, Session
from datetime import datetime
from dotenv import load_dotenv
import os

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



@app.post("/request")
@limiter.limit("30/5minutes")
def request(target: str, request: Request):
    ping_status = ping_check(target)

    http_status = {"http": 0, "http_status": -1}
    if ping_status["ping"] == 1:
        http_status = get_http(target)
    
    output = {"ping": ping_status["ping"], "latency": ping_status["latency"], "http": http_status["http"], "http_status": http_status["http_status"]}

    log = Check(time=datetime.utcnow(), target=target, ping=output["ping"], latency=output["latency"], http=output["http"], http_status=output["http_status"])
    with Session(engine) as session:
        session.add(log)
        session.commit()

    return output