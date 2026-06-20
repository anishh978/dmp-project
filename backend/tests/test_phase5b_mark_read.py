"""DMP Phase-5b: explicit tests for the refactored mark-read endpoint.

Validates that the single update_many call & early-return branch behave
correctly under all three input shapes:
  (a) empty body  -> {"updated": 0}, no DB write
  (b) {all: true} -> marks all unread for the user
  (c) {notif_ids: [...]} -> marks only those ids
"""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get(
    "REACT_APP_BACKEND_URL",
    "https://login-hub-134.preview.emergentagent.com",
).rstrip("/")
API = f"{BASE_URL}/api"


def _login(role: str):
    r = requests.post(f"{API}/auth/demo-login", json={"role": role}, timeout=20)
    assert r.status_code == 200, r.text
    return r.json()


def H(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def admin():
    return _login("admin")


@pytest.fixture(scope="module")
def emp():
    return _login("non_executive")


@pytest.fixture(scope="module")
def execu():
    return _login("executive")


class TestMarkReadEmptyBody:
    """Empty body should hit the new early-return branch."""

    def test_empty_body_returns_updated_zero(self, admin):
        r = requests.post(
            f"{API}/notifications/mark-read", json={},
            headers=H(admin["session_token"]), timeout=20,
        )
        assert r.status_code == 200, r.text
        assert r.json() == {"updated": 0}

    def test_empty_body_does_not_mark_anything(self, admin, emp):
        # Generate an unread notif for emp by creating a job
        cr = requests.post(
            f"{API}/jobs",
            json={"title": "TEST_P5B_EmptyBody", "assigned_to": "demo_emp", "priority": "low"},
            headers=H(admin["session_token"]), timeout=20,
        )
        jid = cr.json()["job_id"]
        try:
            time.sleep(0.5)
            before = requests.get(
                f"{API}/notifications",
                headers=H(emp["session_token"]), timeout=20,
            ).json()
            assert before["unread"] >= 1

            # Call mark-read with empty body
            r = requests.post(
                f"{API}/notifications/mark-read", json={},
                headers=H(emp["session_token"]), timeout=20,
            )
            assert r.status_code == 200
            assert r.json() == {"updated": 0}

            after = requests.get(
                f"{API}/notifications",
                headers=H(emp["session_token"]), timeout=20,
            ).json()
            # unread count must be unchanged
            assert after["unread"] == before["unread"], (
                f"Empty-body should not touch DB: before={before['unread']} after={after['unread']}"
            )
        finally:
            requests.delete(f"{API}/jobs/{jid}", headers=H(admin["session_token"]), timeout=20)


class TestMarkReadAll:
    def test_mark_all_returns_count_and_zeroes_unread(self, admin, emp):
        # Reset, then generate 3 notifs for emp
        requests.post(
            f"{API}/notifications/mark-read", json={"all": True},
            headers=H(emp["session_token"]), timeout=20,
        )
        job_ids = []
        for i in range(3):
            cr = requests.post(
                f"{API}/jobs",
                json={"title": f"TEST_P5B_All_{i}", "assigned_to": "demo_emp", "priority": "low"},
                headers=H(admin["session_token"]), timeout=20,
            )
            job_ids.append(cr.json()["job_id"])
        try:
            time.sleep(0.6)
            before = requests.get(
                f"{API}/notifications",
                headers=H(emp["session_token"]), timeout=20,
            ).json()
            assert before["unread"] >= 3

            r = requests.post(
                f"{API}/notifications/mark-read", json={"all": True},
                headers=H(emp["session_token"]), timeout=20,
            )
            assert r.status_code == 200
            n_updated = r.json()["updated"]
            assert n_updated == before["unread"], (
                f"updated should equal previous unread: {n_updated} vs {before['unread']}"
            )

            after = requests.get(
                f"{API}/notifications",
                headers=H(emp["session_token"]), timeout=20,
            ).json()
            assert after["unread"] == 0
        finally:
            for jid in job_ids:
                requests.delete(f"{API}/jobs/{jid}", headers=H(admin["session_token"]), timeout=20)


class TestMarkReadSpecificIds:
    def test_mark_specific_ids_only_targets_those(self, admin, execu):
        # Reset
        requests.post(
            f"{API}/notifications/mark-read", json={"all": True},
            headers=H(execu["session_token"]), timeout=20,
        )
        # Create 3 jobs assigned to executive
        job_ids = []
        for i in range(3):
            cr = requests.post(
                f"{API}/jobs",
                json={"title": f"TEST_P5B_Ids_{i}", "assigned_to": "demo_exec", "priority": "low"},
                headers=H(admin["session_token"]), timeout=20,
            )
            job_ids.append(cr.json()["job_id"])
        try:
            time.sleep(0.6)
            nl = requests.get(
                f"{API}/notifications",
                headers=H(execu["session_token"]), timeout=20,
            ).json()
            unread = [n for n in nl["items"] if not n["read"]]
            assert len(unread) >= 3
            # Pick 2 to mark
            target_ids = [unread[0]["notif_id"], unread[1]["notif_id"]]

            r = requests.post(
                f"{API}/notifications/mark-read", json={"notif_ids": target_ids},
                headers=H(execu["session_token"]), timeout=20,
            )
            assert r.status_code == 200
            assert r.json()["updated"] == 2

            # Verify the third one is still unread
            after = requests.get(
                f"{API}/notifications",
                headers=H(execu["session_token"]), timeout=20,
            ).json()
            still_unread_ids = {n["notif_id"] for n in after["items"] if not n["read"]}
            assert unread[2]["notif_id"] in still_unread_ids
            for tid in target_ids:
                assert tid not in still_unread_ids, f"{tid} should be marked read"
        finally:
            for jid in job_ids:
                requests.delete(f"{API}/jobs/{jid}", headers=H(admin["session_token"]), timeout=20)

    def test_mark_specific_ids_empty_list_returns_zero(self, execu):
        # notif_ids=[] is falsy -> early-return branch
        r = requests.post(
            f"{API}/notifications/mark-read", json={"notif_ids": []},
            headers=H(execu["session_token"]), timeout=20,
        )
        assert r.status_code == 200
        assert r.json() == {"updated": 0}

    def test_mark_specific_ids_other_user_id_no_effect(self, execu, emp, admin):
        # If exec passes a notif_id that belongs to emp, user_id filter must prevent the update.
        # Create a notif for emp
        cr = requests.post(
            f"{API}/jobs",
            json={"title": "TEST_P5B_CrossUser", "assigned_to": "demo_emp", "priority": "low"},
            headers=H(admin["session_token"]), timeout=20,
        )
        jid = cr.json()["job_id"]
        try:
            time.sleep(0.5)
            emp_list = requests.get(
                f"{API}/notifications",
                headers=H(emp["session_token"]), timeout=20,
            ).json()
            emp_unread = [n for n in emp_list["items"] if not n["read"]]
            assert emp_unread, "Need at least one unread emp notif"
            target = emp_unread[0]["notif_id"]
            emp_unread_count = emp_list["unread"]

            # Executive tries to mark emp's notif
            r = requests.post(
                f"{API}/notifications/mark-read", json={"notif_ids": [target]},
                headers=H(execu["session_token"]), timeout=20,
            )
            assert r.status_code == 200
            assert r.json()["updated"] == 0, "Cross-user mark-read must be a no-op"

            # emp's unread count unchanged
            emp_after = requests.get(
                f"{API}/notifications",
                headers=H(emp["session_token"]), timeout=20,
            ).json()
            assert emp_after["unread"] == emp_unread_count
        finally:
            requests.delete(f"{API}/jobs/{jid}", headers=H(admin["session_token"]), timeout=20)
