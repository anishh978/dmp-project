from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Cookie, Header
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import uuid
import asyncio
import httpx
import resend
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Literal
from datetime import datetime, timezone, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="DMP - Department Management Portal")
api_router = APIRouter(prefix="/api")

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# ====================== EMAIL (Resend) ======================
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "").strip()
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "onboarding@resend.dev").strip()
if RESEND_API_KEY:
    resend.api_key = RESEND_API_KEY


async def send_email(recipients: List[str], subject: str, html: str) -> dict:
    """Fire-and-forget email via Resend. Gracefully no-ops if no API key."""
    recipients = [r for r in recipients if r and "@" in r and not r.endswith("@dmp.local")]
    if not recipients:
        return {"skipped": True, "reason": "no valid recipients"}
    if not RESEND_API_KEY:
        logger.info(f"[email skipped — no RESEND_API_KEY] to={recipients} subject={subject!r}")
        return {"skipped": True, "reason": "RESEND_API_KEY not configured"}
    try:
        params = {"from": SENDER_EMAIL, "to": recipients, "subject": subject, "html": html}
        result = await asyncio.to_thread(resend.Emails.send, params)
        logger.info(f"[email sent] to={recipients} id={result.get('id') if isinstance(result, dict) else result}")
        return {"ok": True, "result": result}
    except Exception as e:
        logger.error(f"[email failed] {e}")
        return {"ok": False, "error": str(e)}


def _email_layout(title: str, body_html: str, cta_label: Optional[str] = None, cta_url: Optional[str] = None) -> str:
    cta_block = ""
    if cta_label and cta_url:
        cta_block = f'<tr><td style="padding:24px 0 0 0"><a href="{cta_url}" style="display:inline-block;background:#2563eb;color:#fff;padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:600;font-family:Arial,sans-serif">{cta_label}</a></td></tr>'
    return f"""<table width="100%" cellpadding="0" cellspacing="0" style="background:#0b1020;padding:32px 0;font-family:Arial,sans-serif;color:#e2e8f0">
<tr><td align="center">
<table width="560" cellpadding="0" cellspacing="0" style="background:#101936;border:1px solid rgba(255,255,255,0.08);border-radius:14px;padding:28px">
<tr><td style="font-size:11px;letter-spacing:0.2em;color:#60a5fa;text-transform:uppercase;font-weight:700">DMP · Department Portal</td></tr>
<tr><td style="font-size:22px;font-weight:800;color:#fff;padding:10px 0 14px 0;line-height:1.25">{title}</td></tr>
<tr><td style="font-size:14px;line-height:1.6;color:#cbd5e1">{body_html}</td></tr>
{cta_block}
<tr><td style="font-size:11px;color:#64748b;padding-top:28px;border-top:1px solid rgba(255,255,255,0.06);margin-top:24px">You're receiving this because you have an active DMP account.</td></tr>
</table></td></tr></table>"""

# ====================== MODELS ======================
Role = Literal["admin", "hod", "executive", "non_executive"]

class User(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    role: Role = "non_executive"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[Role] = None
    picture: Optional[str] = None

class Job(BaseModel):
    job_id: str = Field(default_factory=lambda: f"job_{uuid.uuid4().hex[:10]}")
    title: str
    description: str = ""
    assigned_to: str  # user_id
    assigned_by: str  # user_id
    status: Literal["pending", "in_progress", "completed"] = "pending"
    progress: int = 0
    priority: Literal["low", "medium", "high"] = "medium"
    due_date: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class JobCreate(BaseModel):
    title: str
    description: str = ""
    assigned_to: str
    priority: Literal["low", "medium", "high"] = "medium"
    due_date: Optional[str] = None

class JobUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[Literal["pending", "in_progress", "completed"]] = None
    progress: Optional[int] = None
    priority: Optional[Literal["low", "medium", "high"]] = None
    due_date: Optional[str] = None

class Asset(BaseModel):
    asset_id: str = Field(default_factory=lambda: f"ast_{uuid.uuid4().hex[:10]}")
    name: str
    category: str = "General"
    total_quantity: float
    consumed: float = 0
    unit: str = "units"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AssetCreate(BaseModel):
    name: str
    category: str = "General"
    total_quantity: float
    consumed: float = 0
    unit: str = "units"

class FileDoc(BaseModel):
    doc_id: str = Field(default_factory=lambda: f"doc_{uuid.uuid4().hex[:10]}")
    kind: Literal["circular", "format", "upload"]
    title: str
    description: str = ""
    file_base64: str
    file_name: str
    file_type: str
    uploaded_by: str
    uploaded_by_name: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class FileDocCreate(BaseModel):
    kind: Literal["circular", "format", "upload"]
    title: str
    description: str = ""
    file_base64: str
    file_name: str
    file_type: str

class Notice(BaseModel):
    notice_id: str = Field(default_factory=lambda: f"not_{uuid.uuid4().hex[:10]}")
    title: str
    message: str
    priority: Literal["low", "medium", "high"] = "medium"
    created_by: str
    created_by_name: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class NoticeCreate(BaseModel):
    title: str
    message: str
    priority: Literal["low", "medium", "high"] = "medium"

class DemoLoginRequest(BaseModel):
    role: Role


class Notification(BaseModel):
    notif_id: str = Field(default_factory=lambda: f"ntf_{uuid.uuid4().hex[:10]}")
    user_id: str
    type: Literal["job_assigned", "job_milestone", "notice", "role_change"] = "notice"
    title: str
    body: str = ""
    link: Optional[str] = None
    read: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AuditEntry(BaseModel):
    audit_id: str = Field(default_factory=lambda: f"aud_{uuid.uuid4().hex[:10]}")
    actor_id: str
    actor_name: str
    actor_role: str
    action: str  # e.g. "create", "update", "delete"
    resource: str  # e.g. "job", "asset", "notice", "doc", "user"
    resource_id: str
    summary: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ====================== AUTH HELPERS ======================
def _now():
    return datetime.now(timezone.utc)

async def get_current_user(
    request: Request,
    session_token: Optional[str] = Cookie(default=None),
    authorization: Optional[str] = Header(default=None),
) -> User:
    token = session_token
    if not token and authorization:
        if authorization.lower().startswith("bearer "):
            token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    sess = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
    if not sess:
        raise HTTPException(status_code=401, detail="Invalid session")

    expires_at = sess.get("expires_at")
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < _now():
        raise HTTPException(status_code=401, detail="Session expired")

    user_doc = await db.users.find_one({"user_id": sess["user_id"]}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="User not found")
    if isinstance(user_doc.get("created_at"), str):
        user_doc["created_at"] = datetime.fromisoformat(user_doc["created_at"])
    return User(**user_doc)

def _serialize(doc: dict) -> dict:
    out = {}
    for k, v in doc.items():
        if isinstance(v, datetime):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


# ====================== NOTIFICATIONS / AUDIT HELPERS ======================
# TTL retention (auto-deleted by Mongo via index on `expires_at`)
NOTIF_TTL_DAYS = 90
AUDIT_TTL_DAYS = 365
DIGEST_PENDING_TTL_DAYS = 14  # safety net


async def push_notifications(user_ids: List[str], n_type: str, title: str, body: str, link: Optional[str] = None) -> None:
    seen = set()
    docs = []
    expires_at = _now() + timedelta(days=NOTIF_TTL_DAYS)
    for uid in user_ids:
        if not uid or uid in seen:
            continue
        seen.add(uid)
        n = Notification(user_id=uid, type=n_type, title=title, body=body, link=link)  # type: ignore[arg-type]
        doc = _serialize(n.model_dump())
        doc["expires_at"] = expires_at  # BSON date for TTL
        docs.append(doc)
    if docs:
        await db.notifications.insert_many(docs)


async def audit(actor: "User", action: str, resource: str, resource_id: str, summary: str = "") -> None:
    entry = AuditEntry(
        actor_id=actor.user_id, actor_name=actor.name, actor_role=actor.role,
        action=action, resource=resource, resource_id=resource_id, summary=summary,
    )
    doc = _serialize(entry.model_dump())
    doc["expires_at"] = _now() + timedelta(days=AUDIT_TTL_DAYS)
    await db.audit_log.insert_one(doc)


async def queue_digest(user_ids: List[str], kind: str, title: str, body: str) -> None:
    """Queue an entry to be included in the daily 09:00 UTC digest email."""
    seen = set()
    docs = []
    expires_at = _now() + timedelta(days=DIGEST_PENDING_TTL_DAYS)
    created_at = _now().isoformat()
    for uid in user_ids:
        if not uid or uid in seen:
            continue
        seen.add(uid)
        docs.append({
            "user_id": uid,
            "kind": kind,
            "title": title,
            "body": body,
            "created_at": created_at,
            "expires_at": expires_at,
        })
    if docs:
        await db.digest_pending.insert_many(docs)


async def send_daily_digests() -> None:
    """Bundle each user's queued notifications into one email per user, then clear."""
    pending = await db.digest_pending.find({}, {"_id": 0}).to_list(50000)
    if not pending:
        logger.info("[digest] nothing to send")
        return
    by_user: dict = {}
    for e in pending:
        by_user.setdefault(e["user_id"], []).append(e)
    users = await db.users.find(
        {"user_id": {"$in": list(by_user.keys())}},
        {"_id": 0, "user_id": 1, "email": 1, "name": 1},
    ).to_list(2000)
    user_map = {u["user_id"]: u for u in users}

    kind_label = {
        "notice": "Notices",
        "job_assigned": "New Jobs Assigned to You",
        "job_milestone": "Progress Milestones",
        "role_change": "Role Updates",
    }

    sent = 0
    for uid, items in by_user.items():
        user = user_map.get(uid)
        if not user or not user.get("email") or user["email"].endswith("@dmp.local"):
            continue
        items.sort(key=lambda x: x.get("created_at", ""))
        groups: dict = {}
        for it in items:
            groups.setdefault(it["kind"], []).append(it)
        sections_html = ""
        for kind, group_items in groups.items():
            rows = "".join(
                f'<li style="margin:0 0 10px 0"><strong style="color:#fff">{it["title"]}</strong>'
                f'<br/><span style="color:#94a3b8;font-size:13px">{it.get("body","")}</span></li>'
                for it in group_items
            )
            sections_html += (
                f'<div style="margin:18px 0 4px 0;font-size:11px;letter-spacing:0.18em;'
                f'text-transform:uppercase;color:#60a5fa;font-weight:700">'
                f'{kind_label.get(kind, kind)} · {len(group_items)}</div>'
                f'<ul style="list-style:none;padding-left:0;margin:6px 0 0 0">{rows}</ul>'
            )
        body_html = (
            f'<p>Hi <strong>{user.get("name","")}</strong>,</p>'
            f'<p>Here\'s what happened in DMP in the last 24 hours.</p>'
            f"{sections_html}"
        )
        subject = f"DMP Daily Digest — {len(items)} update{'s' if len(items) != 1 else ''}"
        await send_email([user["email"]], subject,
                         _email_layout("Your daily DMP digest", body_html,
                                       "Open DMP", os.environ.get("APP_URL", "") or "https://dmp.local"))
        sent += 1
    # Clear all processed entries (delete by user_ids we just handled)
    await db.digest_pending.delete_many({"user_id": {"$in": list(by_user.keys())}})
    logger.info(f"[digest] sent {sent} digest email(s); cleared {len(pending)} pending entries")

# ====================== SEED DATA ======================
DEMO_USERS = [
    {"user_id": "demo_admin", "email": "admin@dmp.local", "name": "Aarav Mehta (Admin)", "role": "admin", "picture": "https://api.dicebear.com/7.x/initials/svg?seed=AM&backgroundColor=2563eb"},
    {"user_id": "demo_hod", "email": "hod@dmp.local", "name": "Priya Sharma (HOD)", "role": "hod", "picture": "https://api.dicebear.com/7.x/initials/svg?seed=PS&backgroundColor=10b981"},
    {"user_id": "demo_exec", "email": "executive@dmp.local", "name": "Rohan Verma (Executive)", "role": "executive", "picture": "https://api.dicebear.com/7.x/initials/svg?seed=RV&backgroundColor=f59e0b"},
    {"user_id": "demo_emp", "email": "employee@dmp.local", "name": "Sneha Patel (Non-Exec)", "role": "non_executive", "picture": "https://api.dicebear.com/7.x/initials/svg?seed=SP&backgroundColor=ef4444"},
]

async def seed_demo_data():
    # Seed demo users
    for u in DEMO_USERS:
        existing = await db.users.find_one({"user_id": u["user_id"]})
        if not existing:
            doc = {**u, "created_at": _now().isoformat()}
            await db.users.insert_one(doc)
            logger.info(f"Seeded user: {u['email']}")

    # Seed jobs
    if await db.jobs.count_documents({}) == 0:
        seed_jobs = [
            {"title": "Quarterly Audit Report", "assigned_to": "demo_exec", "assigned_by": "demo_hod", "status": "in_progress", "progress": 65, "priority": "high"},
            {"title": "Inventory Reconciliation", "assigned_to": "demo_emp", "assigned_by": "demo_hod", "status": "pending", "progress": 0, "priority": "medium"},
            {"title": "Vendor Documentation Review", "assigned_to": "demo_exec", "assigned_by": "demo_admin", "status": "in_progress", "progress": 30, "priority": "medium"},
            {"title": "Annual Asset Verification", "assigned_to": "demo_emp", "assigned_by": "demo_hod", "status": "completed", "progress": 100, "priority": "low"},
            {"title": "Compliance Filing Q3", "assigned_to": "demo_exec", "assigned_by": "demo_admin", "status": "in_progress", "progress": 80, "priority": "high"},
            {"title": "Office Supplies Procurement", "assigned_to": "demo_emp", "assigned_by": "demo_hod", "status": "pending", "progress": 0, "priority": "low"},
        ]
        for j in seed_jobs:
            job = Job(**j, description=f"Auto-seeded: {j['title']}")
            doc = _serialize(job.model_dump())
            await db.jobs.insert_one(doc)

    # Seed assets
    if await db.assets.count_documents({}) == 0:
        seed_assets = [
            {"name": "Printer Paper (A4)", "category": "Stationery", "total_quantity": 500, "consumed": 320, "unit": "reams"},
            {"name": "Toner Cartridges", "category": "Stationery", "total_quantity": 50, "consumed": 38, "unit": "units"},
            {"name": "Laptops", "category": "IT Hardware", "total_quantity": 25, "consumed": 22, "unit": "units"},
            {"name": "Office Chairs", "category": "Furniture", "total_quantity": 40, "consumed": 35, "unit": "units"},
            {"name": "Diesel (Generator)", "category": "Fuel", "total_quantity": 2000, "consumed": 1340, "unit": "litres"},
            {"name": "Network Switches", "category": "IT Hardware", "total_quantity": 12, "consumed": 10, "unit": "units"},
        ]
        for a in seed_assets:
            asset = Asset(**a)
            await db.assets.insert_one(_serialize(asset.model_dump()))

    # Seed notices
    if await db.notices.count_documents({}) == 0:
        seed_notices = [
            {"title": "Annual Compliance Deadline", "message": "All departments must submit annual compliance documents by March 31st.", "priority": "high", "created_by": "demo_admin", "created_by_name": "Aarav Mehta (Admin)"},
            {"title": "Office Closure - Holiday", "message": "Office will remain closed on the 26th in observance of Republic Day.", "priority": "medium", "created_by": "demo_hod", "created_by_name": "Priya Sharma (HOD)"},
            {"title": "New Asset Tracking System", "message": "Please familiarize yourself with the new asset tracking module rolling out next week.", "priority": "low", "created_by": "demo_admin", "created_by_name": "Aarav Mehta (Admin)"},
        ]
        for n in seed_notices:
            notice = Notice(**n)
            await db.notices.insert_one(_serialize(notice.model_dump()))

# ====================== AUTH ROUTES ======================
@api_router.post("/auth/session")
async def exchange_session(request: Request, response: Response):
    """Exchange Emergent session_id for a persistent session_token."""
    body = await request.json()
    session_id = body.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")

    async with httpx.AsyncClient(timeout=15.0) as ac:
        r = await ac.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": session_id},
        )
    if r.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid Emergent session")
    data = r.json()

    email = data["email"]
    name = data.get("name") or email.split("@")[0]
    picture = data.get("picture")
    session_token = data["session_token"]

    # Find or create user
    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing:
        user_id = existing["user_id"]
        role = existing.get("role", "non_executive")
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {"name": name, "picture": picture}}
        )
    else:
        # First registered user = admin, others = non_executive by default
        is_first = await db.users.count_documents({"user_id": {"$not": {"$regex": "^demo_"}}}) == 0
        role = "admin" if is_first else "non_executive"
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id": user_id,
            "email": email,
            "name": name,
            "picture": picture,
            "role": role,
            "created_at": _now().isoformat(),
        })

    # Save session
    expires_at = _now() + timedelta(days=7)
    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": expires_at.isoformat(),
        "created_at": _now().isoformat(),
    })

    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7 * 24 * 60 * 60,
    )
    return {"user_id": user_id, "email": email, "name": name, "picture": picture, "role": role}


@api_router.post("/auth/demo-login")
async def demo_login(req: DemoLoginRequest, response: Response):
    """Bypass Google login for demo accounts. Returns session_token in body + cookie."""
    role_to_user = {
        "admin": "demo_admin",
        "hod": "demo_hod",
        "executive": "demo_exec",
        "non_executive": "demo_emp",
    }
    user_id = role_to_user.get(req.role)
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid role")

    user_doc = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=404, detail="Demo user not seeded")

    session_token = f"demo_{uuid.uuid4().hex}"
    expires_at = _now() + timedelta(days=7)
    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": expires_at.isoformat(),
        "created_at": _now().isoformat(),
    })
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7 * 24 * 60 * 60,
    )
    return {
        "session_token": session_token,
        "user_id": user_doc["user_id"],
        "email": user_doc["email"],
        "name": user_doc["name"],
        "picture": user_doc.get("picture"),
        "role": user_doc["role"],
    }


@api_router.get("/auth/me")
async def auth_me(request: Request,
                  session_token: Optional[str] = Cookie(default=None),
                  authorization: Optional[str] = Header(default=None)):
    user = await get_current_user(request, session_token, authorization)
    return user.model_dump()


@api_router.post("/auth/logout")
async def auth_logout(response: Response,
                      session_token: Optional[str] = Cookie(default=None),
                      authorization: Optional[str] = Header(default=None)):
    token = session_token
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if token:
        await db.user_sessions.delete_one({"session_token": token})
    response.delete_cookie("session_token", path="/")
    return {"ok": True}


# ====================== USERS ======================
@api_router.get("/users")
async def list_users(request: Request,
                     session_token: Optional[str] = Cookie(default=None),
                     authorization: Optional[str] = Header(default=None)):
    await get_current_user(request, session_token, authorization)
    users = await db.users.find({}, {"_id": 0}).to_list(500)
    return users


@api_router.patch("/users/{user_id}")
async def update_user(user_id: str, payload: UserUpdate, request: Request,
                      session_token: Optional[str] = Cookie(default=None),
                      authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    # Only admin can edit other users; user can edit themselves (except role)
    is_self = me.user_id == user_id
    if not is_self and me.role != "admin":
        raise HTTPException(status_code=403, detail="Forbidden")
    update = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None}
    if "role" in update and me.role != "admin":
        raise HTTPException(status_code=403, detail="Only admin can change role")
    if not update:
        return {"ok": True}
    role_changed = "role" in update and update["role"] != (existing.get("role") if (existing := await db.users.find_one({"user_id": user_id}, {"_id": 0, "role": 1})) else None)
    await db.users.update_one({"user_id": user_id}, {"$set": update})
    await audit(me, "update", "user", user_id, f"Updated {', '.join(update.keys())}")
    if role_changed and user_id != me.user_id:
        await push_notifications([user_id], "role_change",
                                 f"Your role was updated to {update['role']}",
                                 f"Updated by {me.name}")
        await queue_digest([user_id], "role_change",
                           f"Your role was updated to {update['role']}",
                           f"Updated by {me.name}")
    return {"ok": True}


# ====================== JOBS ======================
@api_router.get("/jobs")
async def list_jobs(request: Request,
                    q: Optional[str] = None,
                    status: Optional[str] = None,
                    page: int = 1,
                    page_size: int = 50,
                    session_token: Optional[str] = Cookie(default=None),
                    authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    # Admin & HOD see all; others see only their own
    query: dict = {} if me.role in ("admin", "hod") else {"assigned_to": me.user_id}
    if status:
        query["status"] = status
    if q:
        regex = {"$regex": q, "$options": "i"}
        query["$or"] = [{"title": regex}, {"description": regex}]
    page = max(1, page)
    page_size = max(1, min(200, page_size))
    skip = (page - 1) * page_size
    cursor = db.jobs.find(query, {"_id": 0}).sort("created_at", -1).skip(skip).limit(page_size)
    items = await cursor.to_list(page_size)
    total = await db.jobs.count_documents(query)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@api_router.post("/jobs")
async def create_job(payload: JobCreate, request: Request,
                     session_token: Optional[str] = Cookie(default=None),
                     authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    if me.role not in ("admin", "hod"):
        raise HTTPException(status_code=403, detail="Only Admin/HOD can assign jobs")
    job = Job(**payload.model_dump(), assigned_by=me.user_id)
    await db.jobs.insert_one(_serialize(job.model_dump()))
    await audit(me, "create", "job", job.job_id, f"Assigned '{job.title}' to {job.assigned_to}")
    # In-app notify assignee
    await push_notifications([job.assigned_to], "job_assigned",
                             f"New job assigned: {job.title}",
                             f"Assigned by {me.name} · Priority: {job.priority}")
    # Queue digest entry (sent in daily 09:00 UTC email)
    await queue_digest([job.assigned_to], "job_assigned",
                       f"New job: {job.title}",
                       f"Assigned by {me.name} · Priority: {job.priority.upper()} · Due: {job.due_date or 'Not set'}")
    return job.model_dump()


@api_router.patch("/jobs/{job_id}")
async def update_job(job_id: str, payload: JobUpdate, request: Request,
                     session_token: Optional[str] = Cookie(default=None),
                     authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    job = await db.jobs.find_one({"job_id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    is_assignee = job["assigned_to"] == me.user_id
    if me.role not in ("admin", "hod") and not is_assignee:
        raise HTTPException(status_code=403, detail="Forbidden")
    update = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None}
    milestones_hit: List[int] = []
    if "progress" in update:
        p = max(0, min(100, int(update["progress"])))
        update["progress"] = p
        if p == 100:
            update["status"] = "completed"
        elif p > 0 and "status" not in update:
            update["status"] = "in_progress"
        # detect each milestone (25/50/75/100) crossed
        old_p = int(job.get("progress", 0) or 0)
        for m in (25, 50, 75, 100):
            if old_p < m <= p:
                milestones_hit.append(m)
    await db.jobs.update_one({"job_id": job_id}, {"$set": update})
    await audit(me, "update", "job", job_id, f"Updated '{job.get('title','')}' ({', '.join(update.keys())})")
    # Notify assigner on each milestone crossed
    if milestones_hit and job.get("assigned_by") and job["assigned_by"] != me.user_id:
        for m in milestones_hit:
            await push_notifications([job["assigned_by"]], "job_milestone",
                                     f"{m}% milestone — {job.get('title','')}",
                                     f"{me.name} pushed progress to {m}%")
            await queue_digest([job["assigned_by"]], "job_milestone",
                               f"{m}% milestone — {job.get('title','')}",
                               f"{me.name} pushed progress to {m}%")
    return {"ok": True}


@api_router.delete("/jobs/{job_id}")
async def delete_job(job_id: str, request: Request,
                     session_token: Optional[str] = Cookie(default=None),
                     authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    if me.role not in ("admin", "hod"):
        raise HTTPException(status_code=403, detail="Forbidden")
    job = await db.jobs.find_one({"job_id": job_id}, {"_id": 0, "title": 1})
    await db.jobs.delete_one({"job_id": job_id})
    await audit(me, "delete", "job", job_id, f"Deleted '{(job or {}).get('title','')}'")
    return {"ok": True}


# ====================== ASSETS ======================
@api_router.get("/assets")
async def list_assets(request: Request,
                      session_token: Optional[str] = Cookie(default=None),
                      authorization: Optional[str] = Header(default=None)):
    await get_current_user(request, session_token, authorization)
    assets = await db.assets.find({}, {"_id": 0}).to_list(500)
    return assets


@api_router.post("/assets")
async def create_asset(payload: AssetCreate, request: Request,
                       session_token: Optional[str] = Cookie(default=None),
                       authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    if me.role not in ("admin", "hod"):
        raise HTTPException(status_code=403, detail="Forbidden")
    asset = Asset(**payload.model_dump())
    await db.assets.insert_one(_serialize(asset.model_dump()))
    await audit(me, "create", "asset", asset.asset_id, f"Added '{asset.name}' ({asset.total_quantity} {asset.unit})")
    return asset.model_dump()


@api_router.delete("/assets/{asset_id}")
async def delete_asset(asset_id: str, request: Request,
                       session_token: Optional[str] = Cookie(default=None),
                       authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    if me.role not in ("admin", "hod"):
        raise HTTPException(status_code=403, detail="Forbidden")
    await db.assets.delete_one({"asset_id": asset_id})
    await audit(me, "delete", "asset", asset_id, "")
    return {"ok": True}


# ====================== FILE DOCS (Circulars / Formats / Uploads) ======================
@api_router.get("/docs")
async def list_docs(kind: str, request: Request,
                    q: Optional[str] = None,
                    page: int = 1,
                    page_size: int = 50,
                    session_token: Optional[str] = Cookie(default=None),
                    authorization: Optional[str] = Header(default=None)):
    await get_current_user(request, session_token, authorization)
    query: dict = {"kind": kind}
    if q:
        regex = {"$regex": q, "$options": "i"}
        query["$or"] = [{"title": regex}, {"description": regex}, {"file_name": regex}]
    page = max(1, page)
    page_size = max(1, min(200, page_size))
    skip = (page - 1) * page_size
    cursor = db.file_docs.find(query, {"_id": 0, "file_base64": 0}).sort("created_at", -1).skip(skip).limit(page_size)
    items = await cursor.to_list(page_size)
    total = await db.file_docs.count_documents(query)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@api_router.get("/docs/{doc_id}/download")
async def download_doc(doc_id: str, request: Request,
                       session_token: Optional[str] = Cookie(default=None),
                       authorization: Optional[str] = Header(default=None)):
    await get_current_user(request, session_token, authorization)
    doc = await db.file_docs.find_one({"doc_id": doc_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    return {"file_name": doc["file_name"], "file_type": doc["file_type"], "file_base64": doc["file_base64"]}


@api_router.post("/docs")
async def create_doc(payload: FileDocCreate, request: Request,
                     session_token: Optional[str] = Cookie(default=None),
                     authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    # Circulars/Formats: admin/hod only. Uploads: everyone.
    if payload.kind in ("circular", "format") and me.role not in ("admin", "hod"):
        raise HTTPException(status_code=403, detail="Only Admin/HOD can post here")
    doc = FileDoc(**payload.model_dump(), uploaded_by=me.user_id, uploaded_by_name=me.name)
    await db.file_docs.insert_one(_serialize(doc.model_dump()))
    await audit(me, "create", "doc", doc.doc_id, f"Uploaded {doc.kind} '{doc.title}'")
    out = doc.model_dump()
    out.pop("file_base64", None)
    return out


@api_router.delete("/docs/{doc_id}")
async def delete_doc(doc_id: str, request: Request,
                     session_token: Optional[str] = Cookie(default=None),
                     authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    doc = await db.file_docs.find_one({"doc_id": doc_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    if me.role != "admin" and doc["uploaded_by"] != me.user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    await db.file_docs.delete_one({"doc_id": doc_id})
    await audit(me, "delete", "doc", doc_id, f"Deleted {doc.get('kind','')} '{doc.get('title','')}'")
    return {"ok": True}


# ====================== NOTICES ======================
@api_router.get("/notices")
async def list_notices(request: Request,
                       q: Optional[str] = None,
                       page: int = 1,
                       page_size: int = 50,
                       session_token: Optional[str] = Cookie(default=None),
                       authorization: Optional[str] = Header(default=None)):
    await get_current_user(request, session_token, authorization)
    query: dict = {}
    if q:
        regex = {"$regex": q, "$options": "i"}
        query["$or"] = [{"title": regex}, {"message": regex}]
    page = max(1, page)
    page_size = max(1, min(200, page_size))
    skip = (page - 1) * page_size
    cursor = db.notices.find(query, {"_id": 0}).sort("created_at", -1).skip(skip).limit(page_size)
    items = await cursor.to_list(page_size)
    total = await db.notices.count_documents(query)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@api_router.post("/notices")
async def create_notice(payload: NoticeCreate, request: Request,
                        session_token: Optional[str] = Cookie(default=None),
                        authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    if me.role not in ("admin", "hod"):
        raise HTTPException(status_code=403, detail="Forbidden")
    notice = Notice(**payload.model_dump(), created_by=me.user_id, created_by_name=me.name)
    await db.notices.insert_one(_serialize(notice.model_dump()))
    await audit(me, "create", "notice", notice.notice_id, f"Posted '{notice.title}' ({notice.priority})")
    # In-app notify all users
    all_users = await db.users.find({}, {"_id": 0, "user_id": 1}).to_list(1000)
    user_ids = [u["user_id"] for u in all_users]
    await push_notifications(user_ids, "notice", f"New notice: {notice.title}",
                             f"Priority {notice.priority.upper()} · Posted by {me.name}")
    # Queue digest (replaces per-event email)
    await queue_digest(user_ids, "notice",
                       notice.title,
                       f"Priority {notice.priority.upper()} · Posted by {me.name} · {notice.message[:140]}{'…' if len(notice.message) > 140 else ''}")
    return notice.model_dump()


@api_router.delete("/notices/{notice_id}")
async def delete_notice(notice_id: str, request: Request,
                        session_token: Optional[str] = Cookie(default=None),
                        authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    if me.role != "admin":
        raise HTTPException(status_code=403, detail="Only admin can delete notices")
    await db.notices.delete_one({"notice_id": notice_id})
    await audit(me, "delete", "notice", notice_id, "")
    return {"ok": True}


# ====================== EXPORTS (CSV / PDF) ======================
from fastapi.responses import StreamingResponse
import csv
import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer


def _csv_response(rows: List[List[str]], filename: str) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    for r in rows:
        writer.writerow(r)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _pdf_response(title: str, headers: List[str], rows: List[List[str]], filename: str) -> StreamingResponse:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=28, bottomMargin=24)
    styles = getSampleStyleSheet()
    story = [Paragraph(f"<b>DMP — {title}</b>", styles["Title"]),
             Paragraph(f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", styles["Italic"]),
             Spacer(1, 12)]
    data = [headers] + rows
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f8fafc"), colors.HexColor("#eef2f7")]),
    ]))
    story.append(table)
    doc.build(story)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@api_router.get("/exports/jobs")
async def export_jobs(format: Literal["csv", "pdf"], request: Request,
                      session_token: Optional[str] = Cookie(default=None),
                      authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    query = {} if me.role in ("admin", "hod") else {"assigned_to": me.user_id}
    jobs = await db.jobs.find(query, {"_id": 0}).sort("created_at", -1).to_list(5000)
    users = await db.users.find({}, {"_id": 0, "user_id": 1, "name": 1}).to_list(1000)
    name_by_id = {u["user_id"]: u["name"] for u in users}
    headers = ["Title", "Assignee", "Status", "Priority", "Progress %", "Due Date", "Created"]
    rows = [[
        j.get("title", ""),
        name_by_id.get(j.get("assigned_to", ""), "—"),
        j.get("status", ""),
        j.get("priority", ""),
        str(j.get("progress", 0)),
        j.get("due_date") or "",
        (j.get("created_at") or "")[:10],
    ] for j in jobs]
    if format == "csv":
        return _csv_response([headers] + rows, "dmp_job_progress.csv")
    return _pdf_response("Job Progress Report", headers, rows, "dmp_job_progress.pdf")


@api_router.get("/exports/assets")
async def export_assets(format: Literal["csv", "pdf"], request: Request,
                        session_token: Optional[str] = Cookie(default=None),
                        authorization: Optional[str] = Header(default=None)):
    await get_current_user(request, session_token, authorization)
    assets = await db.assets.find({}, {"_id": 0}).to_list(5000)
    headers = ["Asset", "Category", "Total", "Consumed", "Remaining", "Unit", "Used %"]
    rows = []
    for a in assets:
        total = float(a.get("total_quantity", 0) or 0)
        consumed = float(a.get("consumed", 0) or 0)
        remaining = max(total - consumed, 0)
        pct = round((consumed / total) * 100, 1) if total else 0
        rows.append([
            a.get("name", ""), a.get("category", ""),
            str(total), str(consumed), str(remaining),
            a.get("unit", ""), str(pct),
        ])
    if format == "csv":
        return _csv_response([headers] + rows, "dmp_assets_consumption.csv")
    return _pdf_response("Assets · Consumption Pattern", headers, rows, "dmp_assets_consumption.pdf")


# ====================== NOTIFICATIONS ======================
@api_router.get("/notifications")
async def list_notifications(request: Request,
                             page: int = 1,
                             page_size: int = 50,
                             session_token: Optional[str] = Cookie(default=None),
                             authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    page = max(1, page)
    page_size = max(1, min(200, page_size))
    skip = (page - 1) * page_size
    cursor = db.notifications.find({"user_id": me.user_id}, {"_id": 0}).sort("created_at", -1).skip(skip).limit(page_size)
    items = await cursor.to_list(page_size)
    total = await db.notifications.count_documents({"user_id": me.user_id})
    unread = await db.notifications.count_documents({"user_id": me.user_id, "read": False})
    return {"items": items, "total": total, "unread": unread, "page": page, "page_size": page_size}


class MarkReadRequest(BaseModel):
    notif_ids: Optional[List[str]] = None
    all: bool = False


@api_router.post("/notifications/mark-read")
async def mark_read(payload: MarkReadRequest, request: Request,
                    session_token: Optional[str] = Cookie(default=None),
                    authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    if payload.all:
        filt = {"user_id": me.user_id, "read": False}
    elif payload.notif_ids:
        filt = {"user_id": me.user_id, "notif_id": {"$in": payload.notif_ids}}
    else:
        return {"updated": 0}
    result = await db.notifications.update_many(filt, {"$set": {"read": True}})
    return {"updated": result.modified_count}


# ====================== AUDIT LOG ======================
@api_router.get("/audit")
async def list_audit(request: Request,
                     q: Optional[str] = None,
                     resource: Optional[str] = None,
                     page: int = 1,
                     page_size: int = 50,
                     session_token: Optional[str] = Cookie(default=None),
                     authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    if me.role not in ("admin", "hod"):
        raise HTTPException(status_code=403, detail="Forbidden")
    query: dict = {}
    if resource:
        query["resource"] = resource
    if q:
        regex = {"$regex": q, "$options": "i"}
        query["$or"] = [{"actor_name": regex}, {"summary": regex}, {"resource_id": regex}, {"action": regex}]
    page = max(1, page)
    page_size = max(1, min(200, page_size))
    skip = (page - 1) * page_size
    cursor = db.audit_log.find(query, {"_id": 0}).sort("created_at", -1).skip(skip).limit(page_size)
    items = await cursor.to_list(page_size)
    total = await db.audit_log.count_documents(query)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


# ====================== HIGHLIGHTS / KPIs ======================
@api_router.get("/highlights")
async def highlights(request: Request,
                     session_token: Optional[str] = Cookie(default=None),
                     authorization: Optional[str] = Header(default=None)):
    me = await get_current_user(request, session_token, authorization)
    job_query = {} if me.role in ("admin", "hod") else {"assigned_to": me.user_id}
    total_jobs = await db.jobs.count_documents(job_query)
    pending = await db.jobs.count_documents({**job_query, "status": "pending"})
    in_progress = await db.jobs.count_documents({**job_query, "status": "in_progress"})
    completed = await db.jobs.count_documents({**job_query, "status": "completed"})
    employees = await db.users.count_documents({"role": {"$in": ["executive", "non_executive"]}})
    notices_count = await db.notices.count_documents({})
    return {
        "total_jobs": total_jobs,
        "pending": pending,
        "in_progress": in_progress,
        "completed": completed,
        "employees": employees,
        "notices": notices_count,
        "completion_rate": int((completed / total_jobs) * 100) if total_jobs else 0,
    }


@api_router.get("/")
async def root():
    return {"service": "DMP API", "status": "ok"}


# ====================== CRON (Vercel Cron calls this instead of APScheduler) ======================
@api_router.post("/cron/daily-digest")
async def cron_daily_digest(authorization: Optional[str] = Header(default=None)):
    """
    Triggered by Vercel Cron (see vercel.json) instead of APScheduler, since
    serverless functions don't keep a persistent process alive for in-process
    scheduling. Protect with CRON_SECRET so it can't be triggered by randoms.
    """
    expected = os.environ.get("CRON_SECRET", "")
    provided = (authorization or "").replace("Bearer ", "").strip()
    if not expected or provided != expected:
        raise HTTPException(status_code=401, detail="Unauthorized")
    await send_daily_digests()
    return {"ok": True, "ran_at": _now().isoformat()}


# ====================== APP ======================
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)


scheduler = AsyncIOScheduler(timezone="UTC")


@app.on_event("startup")
async def on_startup():
    await seed_demo_data()
    # TTL indexes — MongoDB auto-deletes when `expires_at` passes
    try:
        await db.notifications.create_index("expires_at", expireAfterSeconds=0, name="ttl_expires_at")
        await db.audit_log.create_index("expires_at", expireAfterSeconds=0, name="ttl_expires_at")
        await db.digest_pending.create_index("expires_at", expireAfterSeconds=0, name="ttl_expires_at")
        logger.info("TTL indexes ensured (notifications/audit_log/digest_pending)")
    except Exception as e:
        logger.warning(f"TTL index creation skipped: {e}")
    # Daily digest at 09:00 UTC
    # On Vercel (serverless), there's no persistent process for APScheduler to
    # run in, so the schedule is handled instead by Vercel Cron hitting
    # POST /api/cron/daily-digest (see vercel.json). Only start the in-process
    # scheduler when NOT running on Vercel (e.g. local dev / a traditional host).
    if not os.environ.get("VERCEL") and not scheduler.running:
        scheduler.add_job(
            send_daily_digests,
            CronTrigger(hour=9, minute=0, timezone="UTC"),
            id="daily_digest",
            replace_existing=True,
            misfire_grace_time=3600,
        )
        scheduler.start()
        logger.info("APScheduler started — daily digest @ 09:00 UTC")
    logger.info("DMP backend ready")


@app.on_event("shutdown")
async def shutdown_db_client():
    try:
        if scheduler.running:
            scheduler.shutdown(wait=False)
    except Exception:
        pass
    client.close()
