"""DMP Phase-4 tests: in-app notifications + audit log."""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://login-hub-134.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


def _login(role: str):
    r = requests.post(f"{API}/auth/demo-login", json={"role": role}, timeout=20)
    assert r.status_code == 200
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


# ------------------------- NOTIFICATIONS -------------------------
class TestNotificationsShape:
    def test_list_paginated_shape(self, admin):
        r = requests.get(f"{API}/notifications", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        for k in ("items", "total", "unread", "page", "page_size"):
            assert k in d, f"Missing {k}"
        assert isinstance(d["items"], list)
        assert isinstance(d["unread"], int)

    def test_scoped_to_current_user(self, admin, executive):
        a = requests.get(f"{API}/notifications", headers=H(admin["session_token"]), timeout=20).json()
        e = requests.get(f"{API}/notifications", headers=H(executive["session_token"]), timeout=20).json()
        for n in a["items"]:
            assert n["user_id"] == "demo_admin"
        for n in e["items"]:
            assert n["user_id"] == "demo_exec"


class TestMarkRead:
    def test_mark_all_zeros_unread(self, non_exec, admin):
        # Generate a notif for non_exec by creating a job assigned to them
        payload = {"title": "TEST_NotifMarkAll", "assigned_to": "demo_emp", "priority": "low"}
        cr = requests.post(f"{API}/jobs", json=payload, headers=H(admin["session_token"]), timeout=20)
        job_id = cr.json()["job_id"]
        try:
            time.sleep(0.5)
            before = requests.get(f"{API}/notifications", headers=H(non_exec["session_token"]), timeout=20).json()
            assert before["unread"] >= 1
            mr = requests.post(f"{API}/notifications/mark-read", json={"all": True},
                               headers=H(non_exec["session_token"]), timeout=20)
            assert mr.status_code == 200
            after = requests.get(f"{API}/notifications", headers=H(non_exec["session_token"]), timeout=20).json()
            assert after["unread"] == 0
        finally:
            requests.delete(f"{API}/jobs/{job_id}", headers=H(admin["session_token"]), timeout=20)

    def test_mark_specific_ids(self, executive, admin):
        payload = {"title": "TEST_NotifMarkOne", "assigned_to": "demo_exec", "priority": "low"}
        cr = requests.post(f"{API}/jobs", json=payload, headers=H(admin["session_token"]), timeout=20)
        job_id = cr.json()["job_id"]
        try:
            time.sleep(0.5)
            # Mark all first to reset
            requests.post(f"{API}/notifications/mark-read", json={"all": True},
                          headers=H(executive["session_token"]), timeout=20)
            # Create another notif
            payload2 = {"title": "TEST_NotifMarkOne2", "assigned_to": "demo_exec", "priority": "low"}
            cr2 = requests.post(f"{API}/jobs", json=payload2, headers=H(admin["session_token"]), timeout=20)
            jid2 = cr2.json()["job_id"]
            time.sleep(0.5)
            try:
                nl = requests.get(f"{API}/notifications", headers=H(executive["session_token"]), timeout=20).json()
                unread_items = [n for n in nl["items"] if not n["read"]]
                assert unread_items, "Should have at least 1 unread notif"
                target = unread_items[0]["notif_id"]
                unread_before = nl["unread"]
                mr = requests.post(f"{API}/notifications/mark-read", json={"notif_ids": [target]},
                                   headers=H(executive["session_token"]), timeout=20)
                assert mr.status_code == 200
                assert mr.json()["updated"] == 1
                after = requests.get(f"{API}/notifications", headers=H(executive["session_token"]), timeout=20).json()
                assert after["unread"] == unread_before - 1
            finally:
                requests.delete(f"{API}/jobs/{jid2}", headers=H(admin["session_token"]), timeout=20)
        finally:
            requests.delete(f"{API}/jobs/{job_id}", headers=H(admin["session_token"]), timeout=20)


class TestNotificationTriggers:
    def test_notice_creates_notif_for_every_user(self, admin, hod, executive, non_exec):
        # snapshot totals
        users = [admin, hod, executive, non_exec]
        before = []
        for u in users:
            d = requests.get(f"{API}/notifications", headers=H(u["session_token"]), timeout=20).json()
            before.append(d["total"])
        cr = requests.post(f"{API}/notices",
                           json={"title": "TEST_NoticeBroadcast", "message": "phase4", "priority": "low"},
                           headers=H(admin["session_token"]), timeout=20)
        assert cr.status_code == 200
        nid = cr.json()["notice_id"]
        try:
            time.sleep(0.5)
            for u, b in zip(users, before):
                d = requests.get(f"{API}/notifications", headers=H(u["session_token"]), timeout=20).json()
                assert d["total"] == b + 1, f"{u['role']} expected +1 notif"
                latest = d["items"][0]
                assert latest["type"] == "notice"
                assert "TEST_NoticeBroadcast" in latest["title"]
        finally:
            requests.delete(f"{API}/notices/{nid}", headers=H(admin["session_token"]), timeout=20)

    def test_job_creates_notif_for_assignee_only(self, admin, hod, non_exec):
        before_emp = requests.get(f"{API}/notifications", headers=H(non_exec["session_token"]), timeout=20).json()["total"]
        before_hod = requests.get(f"{API}/notifications", headers=H(hod["session_token"]), timeout=20).json()["total"]
        cr = requests.post(f"{API}/jobs",
                           json={"title": "TEST_JobAssignedNotif", "assigned_to": "demo_emp", "priority": "low"},
                           headers=H(admin["session_token"]), timeout=20)
        assert cr.status_code == 200
        jid = cr.json()["job_id"]
        try:
            time.sleep(0.5)
            after_emp = requests.get(f"{API}/notifications", headers=H(non_exec["session_token"]), timeout=20).json()
            after_hod = requests.get(f"{API}/notifications", headers=H(hod["session_token"]), timeout=20).json()
            assert after_emp["total"] == before_emp + 1
            assert after_emp["items"][0]["type"] == "job_assigned"
            assert after_hod["total"] == before_hod  # HOD should NOT receive
        finally:
            requests.delete(f"{API}/jobs/{jid}", headers=H(admin["session_token"]), timeout=20)

    def test_milestone_notif_to_assigner_not_self(self, admin, executive):
        # Admin assigns to demo_exec → admin is assigner
        cr = requests.post(f"{API}/jobs",
                           json={"title": "TEST_Milestone", "assigned_to": "demo_exec", "priority": "low"},
                           headers=H(admin["session_token"]), timeout=20)
        jid = cr.json()["job_id"]
        try:
            before_admin = requests.get(f"{API}/notifications", headers=H(admin["session_token"]), timeout=20).json()["total"]
            # Executive updates progress to 25 → should notify admin
            r = requests.patch(f"{API}/jobs/{jid}", json={"progress": 25},
                               headers=H(executive["session_token"]), timeout=20)
            assert r.status_code == 200
            time.sleep(0.5)
            after = requests.get(f"{API}/notifications", headers=H(admin["session_token"]), timeout=20).json()
            assert after["total"] == before_admin + 1
            assert after["items"][0]["type"] == "job_milestone"
            assert "25" in after["items"][0]["title"]

            # Now admin self-updates progress to 50 → should NOT create a new notif for admin
            before2 = after["total"]
            r2 = requests.patch(f"{API}/jobs/{jid}", json={"progress": 50},
                                headers=H(admin["session_token"]), timeout=20)
            assert r2.status_code == 200
            time.sleep(0.3)
            after2 = requests.get(f"{API}/notifications", headers=H(admin["session_token"]), timeout=20).json()
            assert after2["total"] == before2, "Self-update should not create notif"
        finally:
            requests.delete(f"{API}/jobs/{jid}", headers=H(admin["session_token"]), timeout=20)

    def test_role_change_notifies_target_not_self(self, admin):
        # Phase-5 update: role_change notif only fires when role ACTUALLY changes.
        # So toggle the role (non_executive → executive → non_executive).
        before = requests.get(f"{API}/notifications", headers=H(_login("non_executive")["session_token"]), timeout=20).json()["total"]
        r = requests.patch(f"{API}/users/demo_emp", json={"role": "executive"},
                           headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        time.sleep(0.3)
        after_emp = requests.get(f"{API}/notifications", headers=H(_login("non_executive")["session_token"]), timeout=20).json()
        assert after_emp["total"] == before + 1
        assert after_emp["items"][0]["type"] == "role_change"
        # Restore role
        requests.patch(f"{API}/users/demo_emp", json={"role": "non_executive"},
                       headers=H(admin["session_token"]), timeout=20)

        # Self-edit: admin updates own name → no role_change notif on self
        before_admin = requests.get(f"{API}/notifications", headers=H(admin["session_token"]), timeout=20).json()["total"]
        r2 = requests.patch(f"{API}/users/demo_admin", json={"name": "Aarav Mehta (Admin)"},
                            headers=H(admin["session_token"]), timeout=20)
        assert r2.status_code == 200
        after_admin = requests.get(f"{API}/notifications", headers=H(admin["session_token"]), timeout=20).json()
        assert after_admin["total"] == before_admin


# ------------------------- AUDIT -------------------------
class TestAudit:
    def test_admin_access(self, admin):
        r = requests.get(f"{API}/audit", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        for k in ("items", "total", "page", "page_size"):
            assert k in d

    def test_hod_access(self, hod):
        r = requests.get(f"{API}/audit", headers=H(hod["session_token"]), timeout=20)
        assert r.status_code == 200

    def test_executive_forbidden(self, executive):
        r = requests.get(f"{API}/audit", headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 403

    def test_non_exec_forbidden(self, non_exec):
        r = requests.get(f"{API}/audit", headers=H(non_exec["session_token"]), timeout=20)
        assert r.status_code == 403

    def test_no_auth(self):
        r = requests.get(f"{API}/audit", timeout=20)
        assert r.status_code == 401

    def test_audit_records_job_create(self, admin):
        cr = requests.post(f"{API}/jobs",
                           json={"title": "TEST_AuditJob", "assigned_to": "demo_exec", "priority": "low"},
                           headers=H(admin["session_token"]), timeout=20)
        jid = cr.json()["job_id"]
        try:
            time.sleep(0.3)
            r = requests.get(f"{API}/audit?q={jid}", headers=H(admin["session_token"]), timeout=20)
            assert r.status_code == 200
            items = r.json()["items"]
            assert any(it["resource_id"] == jid and it["action"] == "create" and it["resource"] == "job"
                       for it in items)
            entry = next(it for it in items if it["resource_id"] == jid)
            for k in ("actor_id", "actor_name", "actor_role", "action", "resource", "summary", "created_at"):
                assert k in entry and entry[k] is not None
            assert entry["actor_id"] == "demo_admin"
        finally:
            requests.delete(f"{API}/jobs/{jid}", headers=H(admin["session_token"]), timeout=20)

    def test_audit_records_notice_create_and_delete(self, admin):
        cr = requests.post(f"{API}/notices",
                           json={"title": "TEST_AuditNotice", "message": "x", "priority": "low"},
                           headers=H(admin["session_token"]), timeout=20)
        nid = cr.json()["notice_id"]
        requests.delete(f"{API}/notices/{nid}", headers=H(admin["session_token"]), timeout=20)
        time.sleep(0.3)
        r = requests.get(f"{API}/audit?q={nid}", headers=H(admin["session_token"]), timeout=20)
        items = r.json()["items"]
        actions = {it["action"] for it in items if it["resource_id"] == nid}
        assert "create" in actions and "delete" in actions

    def test_audit_resource_filter(self, admin):
        # Snapshot total without filter and total with filter; assert they differ when non-job entries exist
        total_all = requests.get(f"{API}/audit", headers=H(admin["session_token"]), timeout=20).json()["total"]
        total_jobs = requests.get(f"{API}/audit?resource=job", headers=H(admin["session_token"]), timeout=20).json()["total"]
        assert total_jobs <= total_all
        # all returned must be resource=job
        items = requests.get(f"{API}/audit?resource=job&page_size=50",
                             headers=H(admin["session_token"]), timeout=20).json()["items"]
        for it in items:
            assert it["resource"] == "job"

    def test_audit_q_filter_case_insensitive(self, admin):
        # Create a job with a unique title; search audit by that string (case-insensitive)
        unique = "AUDITQZZUNIQ"
        cr = requests.post(f"{API}/jobs",
                           json={"title": f"TEST_{unique}", "assigned_to": "demo_exec", "priority": "low"},
                           headers=H(admin["session_token"]), timeout=20)
        jid = cr.json()["job_id"]
        try:
            time.sleep(0.3)
            r = requests.get(f"{API}/audit?q={unique.lower()}",
                             headers=H(admin["session_token"]), timeout=20)
            assert r.status_code == 200
            items = r.json()["items"]
            assert any(jid in (it.get("resource_id", "") + " " + it.get("summary", "")) for it in items)
        finally:
            requests.delete(f"{API}/jobs/{jid}", headers=H(admin["session_token"]), timeout=20)


# ------------------------- REGRESSION SMOKE -------------------------
class TestRegression:
    def test_highlights_still_works(self, admin):
        r = requests.get(f"{API}/highlights", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        assert "total_jobs" in r.json()

    def test_jobs_paginated_shape(self, admin):
        r = requests.get(f"{API}/jobs", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert "items" in d and "total" in d

    def test_export_jobs_csv(self, admin):
        r = requests.get(f"{API}/exports/jobs?format=csv", headers=H(admin["session_token"]), timeout=30)
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("text/csv")
