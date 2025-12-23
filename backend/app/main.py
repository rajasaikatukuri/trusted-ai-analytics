from typing import Optional
from app.rate_limit import check_rate_limit
import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select
from app.db import init_db, get_session
from app.models import User, AuditLog
from app.security import hash_password, verify_password, create_access_token
from app.auth import get_current_user, require_admin
from fastapi import Depends
from app.athena import run_athena_query, AthenaQueryError
from app.cache import get_cached, set_cached
from app.registry import REGISTRY
from app.router import route_to_metric_key
from datetime import datetime
from app.models import RefreshToken
from app.security import new_refresh_token, hash_refresh_token, refresh_expires_at


load_dotenv()

app = FastAPI(title="Trusted AI Analytics API", version="0.1.0")

@app.on_event("startup")
def _startup():
    init_db()

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class HealthResponse(BaseModel):
    status: str
    environment: str
    aws_region: str | None


class TableResponse(BaseModel):
    columns: list[str]
    rows: list[list[Optional[str]]]

class ChatQueryRequest(BaseModel):
    query: str
    limit: int = 30

class RefreshRequest(BaseModel):
    refresh_token: str

class ChatQueryResponse(BaseModel):
    metric_key: str
    metric_title: str
    explanation: str
    columns: list[str]
    rows: list[list[Optional[str]]]


class SignupRequest(BaseModel):
    email: str
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class UserResponse(BaseModel):
    id: int
    email: str
    role: str
    is_active: bool

def _safe_hash(pw: str) -> str:
    try:
        return hash_password(pw)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

def _cfg():
    database = os.getenv("ATHENA_DATABASE", "olist_metrics")
    output = os.getenv("ATHENA_OUTPUT")
    if not output:
        raise HTTPException(status_code=500, detail="ATHENA_OUTPUT is not set")
    return database, output


@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(
        status="ok",
        environment=os.getenv("ENV", "local"),
        aws_region=os.getenv("AWS_REGION"),
    )


@app.get("/athena/test")
def athena_test():
    database, output = _cfg()
    sql = "SELECT 1 AS ok"
    try:
        return run_athena_query(sql=sql, database=database, output=output)
    except AthenaQueryError as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/metrics/daily-revenue", response_model=TableResponse)
def daily_revenue(limit: int = 30, user: User = Depends(get_current_user)):
    if limit < 1 or limit > 3650:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 3650")

    database, output = _cfg()
    sql = f"""
    SELECT order_date, revenue
    FROM olist_metrics.kpi_daily_revenue
    ORDER BY order_date DESC
    LIMIT {limit}
    """

    cache_key = f"daily_revenue:{limit}"
    cached = get_cached(cache_key)
    if cached:
        return TableResponse(columns=cached["columns"], rows=cached["rows"])

    try:
        res = run_athena_query(sql=sql, database=database, output=output)
        payload = {"columns": res["columns"], "rows": res["rows"]}
        set_cached(cache_key, payload, ttl_seconds=120)
        return TableResponse(columns=payload["columns"], rows=payload["rows"])
    except AthenaQueryError as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/metrics/monthly-summary", response_model=TableResponse)
def monthly_summary(limit: int = 24, user: User = Depends(get_current_user)):
    if limit < 1 or limit > 240:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 240")

    database, output = _cfg()
    sql = f"""
    SELECT month, orders, revenue, aov
    FROM olist_metrics.kpi_monthly_summary
    ORDER BY month DESC
    LIMIT {limit}
    """

    cache_key = f"monthly_summary:{limit}"
    cached = get_cached(cache_key)
    if cached:
        return TableResponse(columns=cached["columns"], rows=cached["rows"])

    try:
        res = run_athena_query(sql=sql, database=database, output=output)
        payload = {"columns": res["columns"], "rows": res["rows"]}
        set_cached(cache_key, payload, ttl_seconds=120)
        return TableResponse(columns=payload["columns"], rows=payload["rows"])
    except AthenaQueryError as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/metrics/delivery-performance", response_model=TableResponse)
def delivery_performance(limit: int = 30, user: User = Depends(get_current_user)):
    if limit < 1 or limit > 3650:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 3650")

    database, output = _cfg()
    sql = f"""
    SELECT order_date, avg_delivery_days
    FROM olist_metrics.kpi_delivery_performance
    ORDER BY order_date DESC
    LIMIT {limit}
    """

    cache_key = f"delivery_performance:{limit}"
    cached = get_cached(cache_key)
    if cached:
        return TableResponse(columns=cached["columns"], rows=cached["rows"])

    try:
        res = run_athena_query(sql=sql, database=database, output=output)
        payload = {"columns": res["columns"], "rows": res["rows"]}
        set_cached(cache_key, payload, ttl_seconds=120)
        return TableResponse(columns=payload["columns"], rows=payload["rows"])
    except AthenaQueryError as e:
        raise HTTPException(status_code=500, detail=str(e))
    

@app.get("/metrics/{metric_key}", response_model=TableResponse)
def metric(metric_key: str, limit: int = 30, user: User = Depends(get_current_user)):
    spec = REGISTRY.get(metric_key)
    if not spec:
        raise HTTPException(status_code=404, detail=f"Unknown metric_key: {metric_key}")

    if limit < 1 or limit > 3650:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 3650")

    database, output = _cfg()
    sql = spec.sql_template.format(limit=limit)

    cache_key = f"metric:{metric_key}:{limit}"
    cached = get_cached(cache_key)
    if cached:
        return TableResponse(columns=cached["columns"], rows=cached["rows"])

    try:
        res = run_athena_query(sql=sql, database=database, output=output)
        payload = {"columns": res["columns"], "rows": res["rows"]}
        set_cached(cache_key, payload, ttl_seconds=120)
        return TableResponse(columns=payload["columns"], rows=payload["rows"])
    except AthenaQueryError as e:
        raise HTTPException(status_code=500, detail=str(e))
    

@app.post("/chat/query", response_model=ChatQueryResponse)
def chat_query(
    req: ChatQueryRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    try:
        check_rate_limit(user.id, max_requests=30, window_seconds=60)
    except RuntimeError as e:
        raise HTTPException(status_code=429, detail=str(e))

    if req.limit < 1 or req.limit > 3650:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 3650")

    metric_key = route_to_metric_key(req.query)
    spec = REGISTRY.get(metric_key)
    if not spec:
        raise HTTPException(status_code=500, detail="Router chose an unknown metric key")

    database, output = _cfg()
    sql = spec.sql_template.format(limit=req.limit)

    cache_key = f"chat:{metric_key}:{req.limit}"
    cached = get_cached(cache_key)
    if cached:
        return ChatQueryResponse(
            metric_key=metric_key,
            metric_title=spec.title,
            explanation=f"Showing {spec.title}. (cached)",
            columns=cached["columns"],
            rows=cached["rows"],
        )

    try:
        res = run_athena_query(sql=sql, database=database, output=output)
        payload = {"columns": res["columns"], "rows": res["rows"]}
        set_cached(cache_key, payload, ttl_seconds=120)
        

        session.add(
        AuditLog(
            user_id=user.id,
            event="chat_query",
            metric_key=metric_key,
            limit=req.limit,
            query_text=req.query,
            athena_query_execution_id=res.get("query_execution_id"),
        )
        )
        session.commit()


        return ChatQueryResponse(
            metric_key=metric_key,
            metric_title=spec.title,
            explanation=f"Mapped your question to: {spec.title}.",
            columns=payload["columns"],
            rows=payload["rows"],
        )
    except AthenaQueryError as e:
        raise HTTPException(status_code=500, detail=str(e))
    

@app.post("/auth/signup", response_model=UserResponse)
def signup(req: SignupRequest, session: Session = Depends(get_session)):
    email = req.email.strip().lower()
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Invalid email")

    existing = session.exec(select(User).where(User.email == email)).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=email,
        password_hash=hash_password(req.password),
        role="analyst",
        is_active=True,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    return UserResponse(id=user.id, email=user.email, role=user.role, is_active=user.is_active)


@app.post("/auth/login", response_model=TokenResponse)
def login(req: LoginRequest, session: Session = Depends(get_session)):
    email = req.email.strip().lower()
    user = session.exec(select(User).where(User.email == email)).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access = create_access_token(subject=user.email, extra={"role": user.role})

    refresh = new_refresh_token()
    rt = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh),
        expires_at=refresh_expires_at(),
        revoked_at=None,
    )
    session.add(rt)
    session.commit()

    return TokenResponse(access_token=access, refresh_token=refresh)


@app.get("/admin/audit-logs")
def list_audit_logs(
    limit: int = 50,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
):
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 500")

    logs = session.exec(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    ).all()

    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "event": l.event,
            "metric_key": l.metric_key,
            "limit": l.limit,
            "query_text": l.query_text,
            "athena_query_execution_id": l.athena_query_execution_id,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]

@app.post("/auth/refresh", response_model=TokenResponse)
def refresh_token(req: RefreshRequest, session: Session = Depends(get_session)):
    token_hash = hash_refresh_token(req.refresh_token)

    rt = session.exec(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).first()
    if not rt:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    if rt.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Refresh token revoked")

    if rt.expires_at <= datetime.utcnow():
        raise HTTPException(status_code=401, detail="Refresh token expired")

    user = session.exec(select(User).where(User.id == rt.user_id)).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    # rotate refresh token (best practice)
    rt.revoked_at = datetime.utcnow()
    session.add(rt)

    new_refresh = new_refresh_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(new_refresh),
            expires_at=refresh_expires_at(),
            revoked_at=None,
        )
    )

    access = create_access_token(subject=user.email, extra={"role": user.role})
    session.commit()

    return TokenResponse(access_token=access, refresh_token=new_refresh)