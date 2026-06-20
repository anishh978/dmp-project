"""DMP backend API tests - auth, jobs, assets, docs, notices, users, highlights."""
import os
import base64
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://login-hub-134.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


def _login(role: str) -> dict:
    r = requests.post(f"{API}/auth/demo-login", json={"role": role}, timeout=20)
    assert r.status_code == 200, f"demo-login {role} failed: {r.status_code} {r.text}"
    data = r.json()
    assert "session_token" in data and data["role"] == role
    return data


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


def H(token: str):
    return {"Authorization": f"Bearer {token}"}


# ------------------------ AUTH ------------------------
class TestAuth:
    def test_demo_login_all_roles(self):
        mapping = {"admin": "admin@dmp.local", "hod": "hod@dmp.local",
                   "executive": "executive@dmp.local", "non_executive": "employee@dmp.local"}
        for role, email in mapping.items():
            d = _login(role)
            assert d["email"] == email
            assert d["role"] == role

    def test_demo_login_invalid_role(self):
        r = requests.post(f"{API}/auth/demo-login", json={"role": "ceo"}, timeout=20)
        assert r.status_code in (400, 422)

    def test_auth_me_admin(self, admin):
        r = requests.get(f"{API}/auth/me", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        assert r.json()["role"] == "admin"
        assert r.json()["email"] == "admin@dmp.local"

    def test_auth_me_no_token(self):
        r = requests.get(f"{API}/auth/me", timeout=20)
        assert r.status_code == 401

    def test_logout_invalidates_session(self):
        d = _login("executive")
        token = d["session_token"]
        r = requests.post(f"{API}/auth/logout", headers=H(token), timeout=20)
        assert r.status_code == 200
        r2 = requests.get(f"{API}/auth/me", headers=H(token), timeout=20)
        assert r2.status_code == 401


# ------------------------ HIGHLIGHTS ------------------------
class TestHighlights:
    def test_admin_highlights(self, admin):
        r = requests.get(f"{API}/highlights", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        for k in ["total_jobs", "pending", "in_progress", "completed", "employees", "completion_rate"]:
            assert k in d
        assert d["total_jobs"] >= 6
        assert d["employees"] >= 2  # executive + non_executive seeded

    def test_highlights_requires_auth(self):
        r = requests.get(f"{API}/highlights", timeout=20)
        assert r.status_code == 401


# ------------------------ JOBS ------------------------
class TestJobs:
    def test_admin_sees_all_jobs(self, admin):
        r = requests.get(f"{API}/jobs", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        assert len(r.json()) >= 6

    def test_executive_sees_own_jobs_only(self, executive):
        r = requests.get(f"{API}/jobs", headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 200
        for j in r.json():
            assert j["assigned_to"] == "demo_exec"

    def test_executive_cannot_create_job(self, executive):
        payload = {"title": "TEST_ illegal", "assigned_to": "demo_exec", "priority": "low"}
        r = requests.post(f"{API}/jobs", json=payload, headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 403

    def test_admin_create_update_progress_completes(self, admin):
        payload = {"title": "TEST_AutoJob", "description": "auto", "assigned_to": "demo_exec", "priority": "high"}
        r = requests.post(f"{API}/jobs", json=payload, headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        job = r.json()
        job_id = job["job_id"]
        # Update progress to 50
        r2 = requests.patch(f"{API}/jobs/{job_id}", json={"progress": 50},
                            headers=H(admin["session_token"]), timeout=20)
        assert r2.status_code == 200
        # Update progress to 100 -> status completed
        r3 = requests.patch(f"{API}/jobs/{job_id}", json={"progress": 100},
                            headers=H(admin["session_token"]), timeout=20)
        assert r3.status_code == 200
        # Verify persistence
        all_jobs = requests.get(f"{API}/jobs", headers=H(admin["session_token"]), timeout=20).json()
        found = [j for j in all_jobs if j["job_id"] == job_id]
        assert found and found[0]["progress"] == 100 and found[0]["status"] == "completed"
        # Cleanup
        requests.delete(f"{API}/jobs/{job_id}", headers=H(admin["session_token"]), timeout=20)

    def test_assignee_can_update_own_progress(self, hod, executive):
        # HOD creates a job assigned to executive
        payload = {"title": "TEST_ExecOwn", "assigned_to": "demo_exec", "priority": "low"}
        cr = requests.post(f"{API}/jobs", json=payload, headers=H(hod["session_token"]), timeout=20)
        job_id = cr.json()["job_id"]
        up = requests.patch(f"{API}/jobs/{job_id}", json={"progress": 25},
                            headers=H(executive["session_token"]), timeout=20)
        assert up.status_code == 200
        # Cleanup
        requests.delete(f"{API}/jobs/{job_id}", headers=H(hod["session_token"]), timeout=20)

    def test_non_assignee_cannot_update(self, hod, non_exec):
        payload = {"title": "TEST_ExecOnly", "assigned_to": "demo_exec", "priority": "low"}
        cr = requests.post(f"{API}/jobs", json=payload, headers=H(hod["session_token"]), timeout=20)
        job_id = cr.json()["job_id"]
        r = requests.patch(f"{API}/jobs/{job_id}", json={"progress": 10},
                           headers=H(non_exec["session_token"]), timeout=20)
        assert r.status_code == 403
        requests.delete(f"{API}/jobs/{job_id}", headers=H(hod["session_token"]), timeout=20)

    def test_executive_cannot_delete(self, hod, executive):
        payload = {"title": "TEST_DelGuard", "assigned_to": "demo_exec", "priority": "low"}
        cr = requests.post(f"{API}/jobs", json=payload, headers=H(hod["session_token"]), timeout=20)
        job_id = cr.json()["job_id"]
        r = requests.delete(f"{API}/jobs/{job_id}", headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 403
        # Cleanup
        requests.delete(f"{API}/jobs/{job_id}", headers=H(hod["session_token"]), timeout=20)


# ------------------------ ASSETS ------------------------
class TestAssets:
    def test_all_can_read(self, executive):
        r = requests.get(f"{API}/assets", headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 200
        assert len(r.json()) >= 6

    def test_non_exec_cannot_create(self, non_exec):
        r = requests.post(f"{API}/assets",
                          json={"name": "TEST_x", "total_quantity": 10, "consumed": 0, "unit": "u"},
                          headers=H(non_exec["session_token"]), timeout=20)
        assert r.status_code == 403

    def test_admin_can_create_and_delete(self, admin):
        r = requests.post(f"{API}/assets",
                          json={"name": "TEST_Asset", "category": "QA", "total_quantity": 100, "consumed": 10, "unit": "kg"},
                          headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        aid = r.json()["asset_id"]
        d = requests.delete(f"{API}/assets/{aid}", headers=H(admin["session_token"]), timeout=20)
        assert d.status_code == 200


# ------------------------ DOCS ------------------------
class TestDocs:
    SAMPLE_B64 = base64.b64encode(b"hello world test pdf").decode()

    def test_non_exec_cannot_post_circular(self, non_exec):
        r = requests.post(f"{API}/docs",
                          json={"kind": "circular", "title": "TEST_C", "file_base64": self.SAMPLE_B64,
                                "file_name": "c.txt", "file_type": "text/plain"},
                          headers=H(non_exec["session_token"]), timeout=20)
        assert r.status_code == 403

    def test_hod_can_post_circular(self, hod):
        r = requests.post(f"{API}/docs",
                          json={"kind": "circular", "title": "TEST_HODCirc", "file_base64": self.SAMPLE_B64,
                                "file_name": "c.txt", "file_type": "text/plain"},
                          headers=H(hod["session_token"]), timeout=20)
        assert r.status_code == 200
        doc_id = r.json()["doc_id"]
        # Download returns base64
        dl = requests.get(f"{API}/docs/{doc_id}/download", headers=H(hod["session_token"]), timeout=20)
        assert dl.status_code == 200
        d = dl.json()
        assert d["file_base64"] == self.SAMPLE_B64
        assert d["file_name"] == "c.txt"
        # Cleanup
        requests.delete(f"{API}/docs/{doc_id}", headers=H(hod["session_token"]), timeout=20)

    def test_anyone_can_post_upload(self, non_exec):
        r = requests.post(f"{API}/docs",
                          json={"kind": "upload", "title": "TEST_NEUp", "file_base64": self.SAMPLE_B64,
                                "file_name": "u.txt", "file_type": "text/plain"},
                          headers=H(non_exec["session_token"]), timeout=20)
        assert r.status_code == 200


# ------------------------ NOTICES ------------------------
class TestNotices:
    def test_anyone_can_get(self, executive):
        r = requests.get(f"{API}/notices", headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 200
        assert len(r.json()) >= 3

    def test_exec_cannot_post(self, executive):
        r = requests.post(f"{API}/notices", json={"title": "TEST_N", "message": "m"},
                          headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 403

    def test_admin_can_post(self, admin):
        r = requests.post(f"{API}/notices",
                          json={"title": "TEST_AdminNotice", "message": "msg", "priority": "high"},
                          headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        nid = r.json()["notice_id"]
        d = requests.delete(f"{API}/notices/{nid}", headers=H(admin["session_token"]), timeout=20)
        assert d.status_code == 200

    def test_hod_cannot_delete(self, hod, admin):
        cr = requests.post(f"{API}/notices",
                           json={"title": "TEST_HODNotice", "message": "x"},
                           headers=H(hod["session_token"]), timeout=20)
        nid = cr.json()["notice_id"]
        r = requests.delete(f"{API}/notices/{nid}", headers=H(hod["session_token"]), timeout=20)
        assert r.status_code == 403
        # Cleanup
        requests.delete(f"{API}/notices/{nid}", headers=H(admin["session_token"]), timeout=20)


# ------------------------ USERS ------------------------
class TestUsers:
    def test_list_users_has_4_demo(self, admin):
        r = requests.get(f"{API}/users", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        users = r.json()
        roles = {u["role"] for u in users if u["user_id"].startswith("demo_")}
        assert {"admin", "hod", "executive", "non_executive"}.issubset(roles)

    def test_admin_can_change_role(self, admin):
        # Change executive temp to non_executive then revert
        r = requests.patch(f"{API}/users/demo_exec", json={"role": "non_executive"},
                           headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        # revert
        r2 = requests.patch(f"{API}/users/demo_exec", json={"role": "executive"},
                            headers=H(admin["session_token"]), timeout=20)
        assert r2.status_code == 200

    def test_non_admin_cannot_change_role(self, hod):
        r = requests.patch(f"{API}/users/demo_exec", json={"role": "non_executive"},
                           headers=H(hod["session_token"]), timeout=20)
        assert r.status_code == 403


# ------------------------ PHASE 2: PROFILE EDIT ------------------------
class TestProfileEdit:
    def test_self_can_update_own_name(self, executive, admin):
        # Save current name
        me = requests.get(f"{API}/auth/me", headers=H(executive["session_token"]), timeout=20).json()
        original = me["name"]
        new_name = "TEST_NewExecName"
        r = requests.patch(f"{API}/users/demo_exec", json={"name": new_name},
                           headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 200, r.text
        # verify persisted
        users = requests.get(f"{API}/users", headers=H(admin["session_token"]), timeout=20).json()
        fetched = [u for u in users if u["user_id"] == "demo_exec"][0]
        assert fetched["name"] == new_name
        # Revert
        requests.patch(f"{API}/users/demo_exec", json={"name": original},
                       headers=H(admin["session_token"]), timeout=20)

    def test_non_admin_cannot_edit_other(self, executive):
        r = requests.patch(f"{API}/users/demo_emp", json={"name": "TEST_Hack"},
                           headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 403

    def test_non_admin_cannot_set_role_on_self(self, executive):
        r = requests.patch(f"{API}/users/demo_exec", json={"role": "admin"},
                           headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 403


# ------------------ PHASE 2: NO RESEND KEY DOES NOT BREAK CREATE ------------------
class TestNoResendKeyFlow:
    def test_create_job_works_without_resend(self, admin):
        payload = {"title": "TEST_NoResendJob", "description": "no email cfg",
                   "assigned_to": "demo_exec", "priority": "medium"}
        r = requests.post(f"{API}/jobs", json=payload, headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200, r.text
        job_id = r.json()["job_id"]
        # Confirm in list
        jobs = requests.get(f"{API}/jobs", headers=H(admin["session_token"]), timeout=20).json()
        assert any(j["job_id"] == job_id for j in jobs)
        requests.delete(f"{API}/jobs/{job_id}", headers=H(admin["session_token"]), timeout=20)

    def test_create_notice_works_without_resend(self, admin):
        r = requests.post(f"{API}/notices",
                          json={"title": "TEST_NoResendNotice", "message": "ok", "priority": "low"},
                          headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200, r.text
        nid = r.json()["notice_id"]
        notices = requests.get(f"{API}/notices", headers=H(admin["session_token"]), timeout=20).json()
        assert any(n["notice_id"] == nid for n in notices)
        requests.delete(f"{API}/notices/{nid}", headers=H(admin["session_token"]), timeout=20)
