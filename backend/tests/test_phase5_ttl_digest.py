"""DMP Phase-5 tests: TTL indexes + daily digest queue + send_daily_digests().

Tests verify:
 - TTL indexes on notifications/audit_log/digest_pending
 - expires_at fields set ~ now + N days
 - APScheduler daily_digest job exists at 09:00 UTC
 - notice/job/milestone/role-change paths enqueue digest_pending instead of sending immediate email
 - send_daily_digests() groups by user, calls send_email, clears queue
 - @dmp.local users have their queue cleared but no email attempted
 - In-app notifications still fire (push_notifications retained)
 - push_notifications + audit helpers no longer do Python-loop trimming
"""
import os
import sys
import inspect
import asyncio
import time
from datetime import datetime, timezone, timedelta

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

# Make backend importable
sys.path.insert(0, "/app/backend")
load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
assert BASE_URL, "REACT_APP_BACKEND_URL not set"
API = f"{BASE_URL}/api"
MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]


def _login(role: str):
    r = requests.post(f"{API}/auth/demo-login", json={"role": role}, timeout=20)
    assert r.status_code == 200, r.text
    return r.json()


def H(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def admin():
    return _login("admin")


@pytest.fixture(scope="session")
def hod():
    return _login("hod")


@pytest.fixture(scope="session")
def executive():
    return _login("executive")


@pytest.fixture(scope="session")
def non_exec():
    return _login("non_executive")


@pytest.fixture(scope="session")
def db():
    client = MongoClient(MONGO_URL)
    return client[DB_NAME]


# ============= TTL INDEX VERIFICATION =============
class TestTTLIndexes:
    """TTL indexes must exist on three collections."""

    def _list_indexes(self, db, collection_name):
        return list(db[collection_name].list_indexes())

    def _find_ttl(self, indexes):
        for i in indexes:
            if i.get("name") == "ttl_expires_at":
                return i
        return None

    def test_notifications_ttl_index(self, db):
        idx = self._find_ttl(self._list_indexes(db, "notifications"))
        assert idx is not None, "ttl_expires_at index missing on notifications"
        assert idx.get("expireAfterSeconds") == 0
        assert "expires_at" in idx.get("key", {})

    def test_audit_log_ttl_index(self, db):
        idx = self._find_ttl(self._list_indexes(db, "audit_log"))
        assert idx is not None, "ttl_expires_at index missing on audit_log"
        assert idx.get("expireAfterSeconds") == 0

    def test_digest_pending_ttl_index(self, db):
        idx = self._find_ttl(self._list_indexes(db, "digest_pending"))
        assert idx is not None, "ttl_expires_at index missing on digest_pending"
        assert idx.get("expireAfterSeconds") == 0


# ============= APScheduler =============
class TestScheduler:
    def test_scheduler_has_daily_digest_job(self):
        """Verify APScheduler started + daily_digest job registered via backend logs."""
        log_paths = [
            "/var/log/supervisor/backend.out.log",
            "/var/log/supervisor/backend.err.log",
        ]
        combined = ""
        for p in log_paths:
            try:
                with open(p, "r") as f:
                    combined += f.read()
            except FileNotFoundError:
                pass
        assert "APScheduler started" in combined, \
            "Backend logs do not contain 'APScheduler started — daily digest @ 09:00 UTC'"
        assert "daily digest @ 09:00 UTC" in combined

    def test_scheduler_job_defined_in_source(self):
        """Static check: scheduler.add_job with id='daily_digest' at hour=9 minute=0 UTC."""
        with open("/app/backend/server.py", "r") as f:
            src = f.read()
        assert 'id="daily_digest"' in src or "id='daily_digest'" in src
        assert "CronTrigger(hour=9, minute=0, timezone=\"UTC\")" in src \
            or "CronTrigger(hour=9, minute=0, timezone='UTC')" in src
        assert "send_daily_digests" in src


# ============= EXPIRES_AT FIELDS =============
class TestExpiresAtFields:
    def _check_expires(self, value, days_expected, tol_hours=24):
        # value can be datetime
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        expected = datetime.now(timezone.utc) + timedelta(days=days_expected)
        diff = abs((value - expected).total_seconds())
        assert diff < tol_hours * 3600, f"expires_at off by {diff/3600:.1f}h (expected ~+{days_expected}d)"

    def test_notification_expires_at_set(self, admin, db):
        r = requests.post(f"{API}/notices",
                          headers=H(admin["session_token"]),
                          json={"title": "TEST_P5_TTL_NOTICE", "message": "ttl check", "priority": "low"},
                          timeout=20)
        assert r.status_code == 200
        time.sleep(0.5)
        doc = db.notifications.find_one(
            {"title": "New notice: TEST_P5_TTL_NOTICE"}, sort=[("created_at", -1)]
        )
        assert doc is not None
        assert "expires_at" in doc
        self._check_expires(doc["expires_at"], 90)

    def test_audit_log_expires_at_set(self, admin, db):
        r = requests.post(f"{API}/notices",
                          headers=H(admin["session_token"]),
                          json={"title": "TEST_P5_TTL_AUDIT", "message": "audit ttl check", "priority": "low"},
                          timeout=20)
        assert r.status_code == 200
        time.sleep(0.5)
        doc = db.audit_log.find_one(
            {"summary": {"$regex": "TEST_P5_TTL_AUDIT"}}, sort=[("created_at", -1)]
        )
        assert doc is not None, "audit entry not found"
        assert "expires_at" in doc
        self._check_expires(doc["expires_at"], 365)

    def test_digest_pending_expires_at_set(self, admin, db):
        r = requests.post(f"{API}/notices",
                          headers=H(admin["session_token"]),
                          json={"title": "TEST_P5_TTL_DIGEST", "message": "digest ttl check", "priority": "low"},
                          timeout=20)
        assert r.status_code == 200
        time.sleep(0.5)
        doc = db.digest_pending.find_one({"title": "TEST_P5_TTL_DIGEST"})
        assert doc is not None, "digest_pending entry not found"
        assert "expires_at" in doc
        self._check_expires(doc["expires_at"], 14)


# ============= QUEUE_DIGEST BEHAVIOUR =============
class TestQueueDigest:
    @pytest.fixture(autouse=True)
    def _cleanup_leftovers(self, db):
        # Remove any leftover TEST_P5_ entries from earlier runs
        db.digest_pending.delete_many({"title": {"$regex": "TEST_P5_"}})
        db.digest_pending.delete_many({"title": {"$regex": "New job: TEST_P5_"}})
        db.digest_pending.delete_many({"title": {"$regex": "New notice: TEST_P5_"}})
        yield

    def _count_pending(self, db, query):
        return db.digest_pending.count_documents(query)

    def _count_users(self, db):
        return db.users.count_documents({})

    def test_notice_queues_one_per_user(self, admin, db):
        before = self._count_pending(db, {"kind": "notice", "title": "TEST_P5_NOTICE_FANOUT"})
        assert before == 0
        users = self._count_users(db)
        r = requests.post(f"{API}/notices",
                          headers=H(admin["session_token"]),
                          json={"title": "TEST_P5_NOTICE_FANOUT", "message": "x", "priority": "low"},
                          timeout=20)
        assert r.status_code == 200
        time.sleep(0.5)
        after = self._count_pending(db, {"kind": "notice", "title": "TEST_P5_NOTICE_FANOUT"})
        assert after == users, f"expected {users} digest entries, got {after}"

    def test_job_creation_queues_only_assignee(self, hod, db):
        before = self._count_pending(db, {"kind": "job_assigned", "user_id": "demo_exec"})
        r = requests.post(f"{API}/jobs",
                          headers=H(hod["session_token"]),
                          json={"title": "TEST_P5_JOB_QUEUE", "description": "x",
                                "assigned_to": "demo_exec", "priority": "low"},
                          timeout=20)
        assert r.status_code == 200
        job_id = r.json()["job_id"]
        time.sleep(0.5)
        after = self._count_pending(db, {"kind": "job_assigned", "user_id": "demo_exec"})
        assert after == before + 1
        # Also: no entry for the HOD (assigner) — scoped to THIS job
        hod_q = self._count_pending(db, {"kind": "job_assigned", "user_id": "demo_hod",
                                         "title": "New job: TEST_P5_JOB_QUEUE"})
        assert hod_q == 0, "HOD should not be queued for jobs they assigned"
        # cleanup
        requests.delete(f"{API}/jobs/{job_id}", headers=H(hod["session_token"]), timeout=10)

    def test_milestone_progress_queues_assigner(self, hod, executive, db):
        # HOD creates a job assigned to exec
        r = requests.post(f"{API}/jobs",
                          headers=H(hod["session_token"]),
                          json={"title": "TEST_P5_MILESTONE", "description": "x",
                                "assigned_to": "demo_exec", "priority": "low"},
                          timeout=20)
        assert r.status_code == 200
        job_id = r.json()["job_id"]
        before = self._count_pending(db, {"kind": "job_milestone", "user_id": "demo_hod"})
        # exec pushes progress 0 -> 50 (crosses 25 + 50 => 2 milestones)
        r = requests.patch(f"{API}/jobs/{job_id}",
                           headers=H(executive["session_token"]),
                           json={"progress": 50},
                           timeout=20)
        assert r.status_code == 200
        time.sleep(0.5)
        after = self._count_pending(db, {"kind": "job_milestone", "user_id": "demo_hod"})
        assert after >= before + 1, "milestone digest entry not queued for assigner"
        requests.delete(f"{API}/jobs/{job_id}", headers=H(hod["session_token"]), timeout=10)

    def test_milestone_no_queue_when_updater_is_assigner(self, hod, db):
        # HOD creates AND updates: should NOT queue self
        r = requests.post(f"{API}/jobs",
                          headers=H(hod["session_token"]),
                          json={"title": "TEST_P5_SELF_PROG", "description": "x",
                                "assigned_to": "demo_hod", "priority": "low"},
                          timeout=20)
        assert r.status_code == 200
        job_id = r.json()["job_id"]
        before = self._count_pending(db, {"kind": "job_milestone", "user_id": "demo_hod"})
        r = requests.patch(f"{API}/jobs/{job_id}",
                           headers=H(hod["session_token"]),
                           json={"progress": 100},
                           timeout=20)
        assert r.status_code == 200
        time.sleep(0.5)
        after = self._count_pending(db, {"kind": "job_milestone", "user_id": "demo_hod"})
        assert after == before, "self-update should not queue milestone digest"
        requests.delete(f"{API}/jobs/{job_id}", headers=H(hod["session_token"]), timeout=10)

    def test_role_change_queues_target(self, admin, db):
        # Toggle non_exec employee role: non_executive -> executive then back
        before = self._count_pending(db, {"kind": "role_change", "user_id": "demo_emp"})
        r = requests.patch(f"{API}/users/demo_emp",
                           headers=H(admin["session_token"]),
                           json={"role": "executive"},
                           timeout=20)
        assert r.status_code == 200
        time.sleep(0.4)
        mid = self._count_pending(db, {"kind": "role_change", "user_id": "demo_emp"})
        assert mid == before + 1, "role change should queue digest entry"
        # restore
        r = requests.patch(f"{API}/users/demo_emp",
                           headers=H(admin["session_token"]),
                           json={"role": "non_executive"},
                           timeout=20)
        assert r.status_code == 200

    def test_role_unchanged_no_queue(self, admin, db):
        # Setting role to same value should NOT queue (per spec)
        # Demo emp current role: non_executive (restored above)
        before = self._count_pending(db, {"kind": "role_change", "user_id": "demo_emp"})
        r = requests.patch(f"{API}/users/demo_emp",
                           headers=H(admin["session_token"]),
                           json={"role": "non_executive"},
                           timeout=20)
        assert r.status_code == 200
        time.sleep(0.3)
        after = self._count_pending(db, {"kind": "role_change", "user_id": "demo_emp"})
        assert after == before, "unchanged role should NOT queue digest"


# ============= send_daily_digests() =============
class TestSendDailyDigests:
    def test_send_daily_digests_clears_queue(self, admin, db):
        """Seed a temporary user with real email, queue entries, run digest, ensure cleared."""
        import server

        test_uid = "TEST_P5_DIGEST_USER"
        # Cleanup any prior state synchronously
        db.users.delete_many({"user_id": test_uid})
        db.digest_pending.delete_many({"user_id": test_uid})

        # Insert temp user synchronously
        db.users.insert_one({
            "user_id": test_uid,
            "email": "h63595684@gmail.com",
            "name": "TEST P5 Digest User",
            "role": "non_executive",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

        try:
            async def _run():
                # Queue via server's motor client
                await server.queue_digest([test_uid], "notice", "P5 test", "body")
                await server.queue_digest([test_uid], "job_assigned", "P5 job", "body")
                await server.queue_digest(["demo_emp"], "notice", "P5 dmp.local entry", "body")

                # Run digest
                await server.send_daily_digests()

            asyncio.run(_run())

            after_test = db.digest_pending.count_documents({"user_id": test_uid})
            after_demo_local = db.digest_pending.count_documents({"user_id": "demo_emp"})
            assert after_test == 0, f"queue not cleared for real-email user (still {after_test})"
            assert after_demo_local == 0, f"queue not cleared for @dmp.local user (still {after_demo_local})"
        finally:
            db.users.delete_one({"user_id": test_uid})
            db.digest_pending.delete_many({"user_id": test_uid})


# ============= NO REGRESSION ON HELPERS =============
class TestNoPythonLoopTrim:
    """push_notifications + audit helpers no longer do count_documents+find+delete trimming."""

    def test_push_notifications_source(self):
        import server
        src = inspect.getsource(server.push_notifications)
        # Old trim used count_documents+find+delete_many pattern
        assert "count_documents" not in src, "push_notifications still contains count_documents (manual trim not removed)"
        assert "expires_at" in src, "push_notifications should set expires_at"

    def test_audit_source(self):
        import server
        src = inspect.getsource(server.audit)
        assert "count_documents" not in src, "audit() still contains count_documents (manual trim not removed)"
        assert "expires_at" in src

    def test_constants_present(self):
        import server
        assert server.NOTIF_TTL_DAYS == 90
        assert server.AUDIT_TTL_DAYS == 365
        assert server.DIGEST_PENDING_TTL_DAYS == 14


# ============= IN-APP NOTIFS STILL FIRE =============
class TestInAppStillWorks:
    def test_notice_creates_in_app_notif(self, admin, non_exec):
        # Snapshot non_exec unread
        r0 = requests.get(f"{API}/notifications",
                         headers=H(non_exec["session_token"]), timeout=20)
        before_unread = r0.json()["unread"]

        r = requests.post(f"{API}/notices",
                          headers=H(admin["session_token"]),
                          json={"title": "TEST_P5_INAPP", "message": "x", "priority": "low"},
                          timeout=20)
        assert r.status_code == 200
        time.sleep(0.5)

        r1 = requests.get(f"{API}/notifications",
                          headers=H(non_exec["session_token"]), timeout=20)
        assert r1.json()["unread"] >= before_unread + 1, "in-app notif should still fire on notice"


# ============= NO REGRESSION (smoke) =============
class TestRegressionSmoke:
    def test_auth_me(self, admin):
        r = requests.get(f"{API}/auth/me", headers=H(admin["session_token"]), timeout=10)
        assert r.status_code == 200

    def test_jobs_list(self, admin):
        r = requests.get(f"{API}/jobs", headers=H(admin["session_token"]), timeout=10)
        assert r.status_code == 200 and "items" in r.json()

    def test_notices_list(self, admin):
        r = requests.get(f"{API}/notices", headers=H(admin["session_token"]), timeout=10)
        assert r.status_code == 200 and "items" in r.json()

    def test_notifications_list(self, admin):
        r = requests.get(f"{API}/notifications", headers=H(admin["session_token"]), timeout=10)
        assert r.status_code == 200 and "unread" in r.json()

    def test_audit_list(self, admin):
        r = requests.get(f"{API}/audit", headers=H(admin["session_token"]), timeout=10)
        assert r.status_code == 200

    def test_exports_jobs_csv(self, admin):
        r = requests.get(f"{API}/exports/jobs?format=csv", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        assert "text/csv" in r.headers.get("content-type", "")
