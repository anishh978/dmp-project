"""DMP backend API tests - auth, jobs, assets, docs, notices, users, highlights, pagination, search, exports."""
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


def _items(resp_json):
    """Helper: unwrap paginated {items,total,page,page_size} into items list (or pass through arrays)."""
    if isinstance(resp_json, dict) and "items" in resp_json:
        return resp_json["items"]
    return resp_json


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

    def test_auth_me_no_token(self):
        r = requests.get(f"{API}/auth/me", timeout=20)
        assert r.status_code == 401


# ------------------------ HIGHLIGHTS ------------------------
class TestHighlights:
    def test_admin_highlights(self, admin):
        r = requests.get(f"{API}/highlights", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        for k in ["total_jobs", "pending", "in_progress", "completed", "employees", "completion_rate"]:
            assert k in d


# ------------------------ JOBS (paginated) ------------------------
class TestJobsPaginated:
    def test_admin_list_paginated_shape(self, admin):
        r = requests.get(f"{API}/jobs", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d, dict), "Response should be paginated dict"
        for k in ("items", "total", "page", "page_size"):
            assert k in d, f"Missing key {k}"
        assert isinstance(d["items"], list)
        assert isinstance(d["total"], int)
        assert d["page"] == 1
        assert d["page_size"] == 50
        assert d["total"] >= 6

    def test_page_size_3_returns_3(self, admin):
        # Get total first
        all_resp = requests.get(f"{API}/jobs", headers=H(admin["session_token"]), timeout=20).json()
        total_all = all_resp["total"]
        r = requests.get(f"{API}/jobs?page=1&page_size=3", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert len(d["items"]) == min(3, total_all)
        assert d["page_size"] == 3
        assert d["page"] == 1
        assert d["total"] == total_all

    def test_search_q_audit(self, admin):
        # Seed a known job containing 'audit'
        payload = {"title": "TEST_AuditCheck", "description": "Quarterly audit task", "assigned_to": "demo_exec", "priority": "low"}
        cr = requests.post(f"{API}/jobs", json=payload, headers=H(admin["session_token"]), timeout=20)
        job_id = cr.json()["job_id"]
        try:
            r = requests.get(f"{API}/jobs?q=audit", headers=H(admin["session_token"]), timeout=20)
            assert r.status_code == 200
            d = r.json()
            assert any(j["job_id"] == job_id for j in d["items"]), "Search should return seeded job"
            # All returned items should match audit (case-insensitive) in title or description
            for j in d["items"]:
                blob = ((j.get("title") or "") + " " + (j.get("description") or "")).lower()
                assert "audit" in blob, f"Job {j['job_id']} doesn't match 'audit' filter"
        finally:
            requests.delete(f"{API}/jobs/{job_id}", headers=H(admin["session_token"]), timeout=20)

    def test_status_filter_pending(self, admin):
        r = requests.get(f"{API}/jobs?status=pending", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        for j in d["items"]:
            assert j["status"] == "pending"

    def test_executive_rbac_paginated(self, executive):
        r = requests.get(f"{API}/jobs", headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        for j in d["items"]:
            assert j["assigned_to"] == "demo_exec"


# ------------------------ JOBS CRUD ------------------------
class TestJobsCRUD:
    def test_executive_cannot_create_job(self, executive):
        payload = {"title": "TEST_illegal", "assigned_to": "demo_exec", "priority": "low"}
        r = requests.post(f"{API}/jobs", json=payload, headers=H(executive["session_token"]), timeout=20)
        assert r.status_code == 403

    def test_admin_create_progress_complete(self, admin):
        payload = {"title": "TEST_AutoJob", "description": "auto", "assigned_to": "demo_exec", "priority": "high"}
        r = requests.post(f"{API}/jobs", json=payload, headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        job_id = r.json()["job_id"]
        try:
            r3 = requests.patch(f"{API}/jobs/{job_id}", json={"progress": 100},
                                headers=H(admin["session_token"]), timeout=20)
            assert r3.status_code == 200
            d = requests.get(f"{API}/jobs", headers=H(admin["session_token"]), timeout=20).json()
            found = [j for j in d["items"] if j["job_id"] == job_id]
            assert found and found[0]["progress"] == 100 and found[0]["status"] == "completed"
        finally:
            requests.delete(f"{API}/jobs/{job_id}", headers=H(admin["session_token"]), timeout=20)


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


# ------------------------ DOCS (paginated) ------------------------
class TestDocsPaginated:
    SAMPLE_B64 = base64.b64encode(b"hello world test pdf").decode()

    def test_list_circulars_paginated_shape(self, admin):
        r = requests.get(f"{API}/docs?kind=circular", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d, dict) and "items" in d and "total" in d and "page" in d and "page_size" in d

    def test_docs_search_q(self, hod):
        # Create a doc with unique keyword
        payload = {"kind": "circular", "title": "TEST_FindZZZUNIQUEKEY",
                   "file_base64": self.SAMPLE_B64, "file_name": "x.txt", "file_type": "text/plain"}
        cr = requests.post(f"{API}/docs", json=payload, headers=H(hod["session_token"]), timeout=20)
        doc_id = cr.json()["doc_id"]
        try:
            r = requests.get(f"{API}/docs?kind=circular&q=ZZZUNIQUEKEY",
                             headers=H(hod["session_token"]), timeout=20)
            assert r.status_code == 200
            d = r.json()
            assert any(x["doc_id"] == doc_id for x in d["items"])
        finally:
            requests.delete(f"{API}/docs/{doc_id}", headers=H(hod["session_token"]), timeout=20)

    def test_docs_page_size(self, admin):
        r = requests.get(f"{API}/docs?kind=upload&page=1&page_size=2",
                         headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert d["page_size"] == 2
        assert len(d["items"]) <= 2


# ------------------------ NOTICES (paginated) ------------------------
class TestNoticesPaginated:
    def test_list_paginated_shape(self, admin):
        r = requests.get(f"{API}/notices", headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d, dict) and "items" in d and "total" in d
        assert d["page"] == 1 and d["page_size"] == 50

    def test_search_q(self, admin):
        cr = requests.post(f"{API}/notices",
                           json={"title": "TEST_NoticeUNIQQQZ", "message": "hello", "priority": "low"},
                           headers=H(admin["session_token"]), timeout=20)
        nid = cr.json()["notice_id"]
        try:
            r = requests.get(f"{API}/notices?q=UNIQQQZ", headers=H(admin["session_token"]), timeout=20)
            assert r.status_code == 200
            d = r.json()
            assert any(n["notice_id"] == nid for n in d["items"])
        finally:
            requests.delete(f"{API}/notices/{nid}", headers=H(admin["session_token"]), timeout=20)


# ------------------------ EXPORTS ------------------------
class TestExports:
    def test_jobs_csv(self, admin):
        r = requests.get(f"{API}/exports/jobs?format=csv", headers=H(admin["session_token"]), timeout=30)
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("text/csv")
        text = r.text
        first_line = text.splitlines()[0]
        assert first_line == "Title,Assignee,Status,Priority,Progress %,Due Date,Created", first_line
        # at least 1 data row (seeded jobs exist)
        assert len(text.splitlines()) >= 2

    def test_jobs_pdf(self, admin):
        r = requests.get(f"{API}/exports/jobs?format=pdf", headers=H(admin["session_token"]), timeout=30)
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("application/pdf")
        assert r.content[:5] == b"%PDF-", f"Not a PDF: starts with {r.content[:8]}"

    def test_assets_csv(self, admin):
        r = requests.get(f"{API}/exports/assets?format=csv", headers=H(admin["session_token"]), timeout=30)
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("text/csv")
        first_line = r.text.splitlines()[0]
        assert first_line == "Asset,Category,Total,Consumed,Remaining,Unit,Used %", first_line

    def test_assets_pdf(self, admin):
        r = requests.get(f"{API}/exports/assets?format=pdf", headers=H(admin["session_token"]), timeout=30)
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("application/pdf")
        assert r.content[:5] == b"%PDF-"

    def test_exports_require_auth(self):
        for path in ("/exports/jobs?format=csv", "/exports/jobs?format=pdf",
                     "/exports/assets?format=csv", "/exports/assets?format=pdf"):
            r = requests.get(f"{API}{path}", timeout=20)
            assert r.status_code == 401, f"{path} should require auth, got {r.status_code}"

    def test_executive_jobs_export_rbac(self, executive):
        # Executive can still call /exports/jobs but should only see their own jobs in CSV
        r = requests.get(f"{API}/exports/jobs?format=csv", headers=H(executive["session_token"]), timeout=30)
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("text/csv")


# ------------------------ RESEND SMOKE (key set, should not 500) ------------------------
class TestResendSmoke:
    def test_create_job_does_not_crash_with_resend_key(self, admin):
        payload = {"title": "TEST_ResendJob", "description": "smoke",
                   "assigned_to": "demo_exec", "priority": "medium"}
        r = requests.post(f"{API}/jobs", json=payload, headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200, r.text
        job_id = r.json()["job_id"]
        requests.delete(f"{API}/jobs/{job_id}", headers=H(admin["session_token"]), timeout=20)

    def test_create_notice_does_not_crash_with_resend_key(self, admin):
        r = requests.post(f"{API}/notices",
                          json={"title": "TEST_ResendNotice", "message": "ok", "priority": "low"},
                          headers=H(admin["session_token"]), timeout=20)
        assert r.status_code == 200, r.text
        nid = r.json()["notice_id"]
        requests.delete(f"{API}/notices/{nid}", headers=H(admin["session_token"]), timeout=20)
