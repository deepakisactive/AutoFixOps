"""Tests for GitHub webhooks, signature verification, deduplication, and Run ID auto-detection."""
import hmac
import hashlib
import json
import pytest
from unittest.mock import patch, MagicMock


class TestGitHubWebhooks:
    """Verify full DB-backed GitHub webhook & auto-sync workflows."""

    @pytest.mark.asyncio
    async def test_webhook_ping_event(self, client):
        with patch("backend.api.v1.webhooks.settings") as mock_settings:
            mock_settings.GITHUB_WEBHOOK_SECRET = None
            response = client.post(
                "/api/v1/webhooks/github",
                json={"zen": "Keep it logically awesome."},
                headers={"X-GitHub-Event": "ping"},
            )
        assert response.status_code == 202
        assert response.json()["status"] == "ok"
        assert response.json()["message"] == "pong"

    @pytest.mark.asyncio
    async def test_webhook_valid_and_invalid_signature(self, client):
        payload = {"action": "completed", "workflow_run": {"conclusion": "success"}}
        body = json.dumps(payload).encode("utf-8")
        secret = "super-secret-webhook-key"
        sig = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

        with patch("backend.api.v1.webhooks.settings") as mock_settings:
            mock_settings.GITHUB_WEBHOOK_SECRET = secret
            bad_resp = client.post(
                "/api/v1/webhooks/github",
                content=body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=deadbeef"},
            )
            assert bad_resp.status_code == 403

            ok_resp = client.post(
                "/api/v1/webhooks/github",
                content=body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig},
            )
            assert ok_resp.status_code == 202
            assert ok_resp.json()["status"] == "ignored"

    @pytest.mark.asyncio
    async def test_webhook_failure_creates_db_incident_and_deduplicates(self, client):
        payload = {
            "action": "completed",
            "repository": {"full_name": "deepakisactive/Test-AutoFixOps"},
            "workflow_run": {
                "id": 987654321,
                "name": "CI",
                "head_branch": "main",
                "conclusion": "failure",
                "html_url": "https://github.com/deepakisactive/Test-AutoFixOps/actions/runs/987654321",
            },
        }
        with patch("backend.api.v1.webhooks.settings") as mock_settings, \
             patch("backend.services.incident_service.github_service") as mock_gh:
            mock_settings.GITHUB_WEBHOOK_SECRET = None
            mock_settings.GITHUB_REPO = "deepakisactive/Test-AutoFixOps"
            mock_gh.get_workflow_logs.return_value = "ERROR: ModuleNotFoundError: No module named 'app'"

            resp1 = client.post("/api/v1/webhooks/github", json=payload)
            assert resp1.status_code == 202
            data1 = resp1.json()
            assert data1["status"] == "accepted"
            assert data1["pipeline_id"] == "987654321"
            assert data1["repository"] == "deepakisactive/Test-AutoFixOps"
            assert data1["branch"] == "main"

            # Verify the incident actually exists in PostgreSQL/SQLite via GET /incidents/{id}
            inc_resp = client.get(f"/api/v1/incidents/{data1['incident_id']}")
            assert inc_resp.status_code == 200
            assert inc_resp.json()["pipeline_id"] == "987654321"

            # Second identical webhook delivery should deduplicate cleanly
            resp2 = client.post("/api/v1/webhooks/github", json=payload)
            assert resp2.status_code == 202
            data2 = resp2.json()
            assert data2["status"] == "duplicate"
            assert data2["incident_id"] == data1["incident_id"]

    @pytest.mark.asyncio
    async def test_webhook_ignores_autofixops_remediation_branch(self, client):
        payload = {
            "action": "completed",
            "repository": {"full_name": "deepakisactive/Test-AutoFixOps"},
            "workflow_run": {
                "id": 111222333,
                "name": "CI",
                "head_branch": "autofixops/fix-12345678",
                "conclusion": "failure",
            },
        }
        with patch("backend.api.v1.webhooks.settings") as mock_settings:
            mock_settings.GITHUB_WEBHOOK_SECRET = None
            resp = client.post("/api/v1/webhooks/github", json=payload)
        assert resp.status_code == 202
        assert resp.json()["status"] == "ignored"
        assert "remediation branch" in resp.json()["message"]

    @pytest.mark.asyncio
    async def test_sync_latest_failed_run_auto_creates_incident(self, client):
        with patch("backend.api.v1.webhooks.github_service") as mock_wh_gh, \
             patch("backend.services.incident_service.github_service") as mock_inc_gh:
            mock_wh_gh.get_failed_workflow_runs.return_value = [
                {
                    "id": 555666777,
                    "name": "CI",
                    "head_branch": "main",
                    "conclusion": "failure",
                    "html_url": "https://github.com/deepakisactive/Test-AutoFixOps/actions/runs/555666777",
                }
            ]
            mock_inc_gh.get_workflow_logs.return_value = "FAILED tests/test_app.py"

            resp = client.post(
                "/api/v1/webhooks/github/sync",
                params={"repository": "deepakisactive/Test-AutoFixOps", "branch": "main"},
            )
            assert resp.status_code == 202
            data = resp.json()
            assert data["status"] == "accepted"
            assert data["pipeline_id"] == "555666777"

            # Syncing again should report already_tracked instead of duplicating
            resp_again = client.post(
                "/api/v1/webhooks/github/sync",
                params={"repository": "deepakisactive/Test-AutoFixOps", "branch": "main"},
            )
            assert resp_again.status_code == 202
            assert resp_again.json()["status"] == "already_tracked"

    @pytest.mark.asyncio
    async def test_create_incident_without_pipeline_id_auto_detects(self, client):
        with patch("backend.services.incident_service.github_service") as mock_gh:
            mock_gh.get_latest_failed_run.return_value = {"id": 444555666, "head_branch": "main"}
            mock_gh.get_workflow_logs.return_value = "ERROR: assert 200 == 250"

            resp = client.post(
                "/api/v1/incidents/",
                json={"repository": "deepakisactive/Test-AutoFixOps", "branch": "main"},
            )
            assert resp.status_code == 201
            assert resp.json()["pipeline_id"] == "444555666"

    @pytest.mark.asyncio
    async def test_list_failed_github_runs_endpoint(self, client):
        with patch("backend.api.v1.incidents.github_service") as mock_gh:
            mock_gh.get_failed_workflow_runs.return_value = [
                {"id": 101, "name": "CI", "head_branch": "main", "conclusion": "failure"}
            ]
            resp = client.get(
                "/api/v1/incidents/github/runs",
                params={"repository": "deepakisactive/Test-AutoFixOps", "branch": "main"},
            )
            assert resp.status_code == 200
            assert len(resp.json()["runs"]) == 1
            assert resp.json()["runs"][0]["id"] == 101

    @pytest.mark.asyncio
    async def test_multi_repo_onboarding_and_per_repo_webhook_secret(self, client):
        # Missing gemini_api_key must be rejected (422) so visitors don't burn host key
        no_key_resp = client.post(
            "/api/v1/repos/",
            json={
                "repository": "alice/demo-app",
                "default_branch": "main",
                "github_token": "ghp_alice_secret_token",
            },
        )
        assert no_key_resp.status_code == 422

        # Connect a third-party user's repository with their own Gemini key
        create_resp = client.post(
            "/api/v1/repos/",
            json={
                "repository": "alice/demo-app",
                "default_branch": "main",
                "github_token": "ghp_alice_secret_token",
                "gemini_api_key": "alice_gemini_api_key",
                "webhook_secret": "alice_wh_secret",
            },
        )
        assert create_resp.status_code == 201
        repo_data = create_resp.json()
        assert repo_data["repository"] == "alice/demo-app"
        assert repo_data["webhook_secret"] == "alice_wh_secret"
        assert repo_data["has_github_token"] is True
        assert repo_data["has_gemini_api_key"] is True

        # List endpoint must mask raw secrets
        list_resp = client.get("/api/v1/repos/")
        assert list_resp.status_code == 200
        items = list_resp.json()
        assert any(r["repository"] == "alice/demo-app" for r in items)
        assert "github_token" not in items[0]
        assert "webhook_secret" not in items[0]

        # Webhook for alice/demo-app must verify against alice_wh_secret
        payload = {
            "action": "completed",
            "repository": {"full_name": "alice/demo-app"},
            "workflow_run": {"id": 777888, "name": "CI", "head_branch": "main", "conclusion": "failure"},
        }
        body = json.dumps(payload).encode("utf-8")
        sig = "sha256=" + hmac.new(b"alice_wh_secret", body, hashlib.sha256).hexdigest()

        with patch("backend.services.incident_service.github_service") as mock_gh:
            mock_gh.get_workflow_logs.return_value = "ERROR: failed"
            wh_resp = client.post(
                "/api/v1/webhooks/github",
                content=body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig},
            )
            assert wh_resp.status_code == 202
            assert wh_resp.json()["repository"] == "alice/demo-app"
            mock_gh.get_workflow_logs.assert_called_once_with(
                "alice/demo-app", 777888, token="ghp_alice_secret_token"
            )

        # Disconnect repo cleanly
        del_resp = client.delete(f"/api/v1/repos/{repo_data['id']}")
        assert del_resp.status_code == 204

    @pytest.mark.asyncio
    async def test_incident_details_and_external_sync_guard(self, client):
        # Create an incident and verify /details returns analyses, actions, validations, and fix_branch
        resp = client.post(
            "/api/v1/incidents/",
            json={
                "repository": "deepakisactive/Test-AutoFixOps",
                "branch": "main",
                "pipeline_id": "333222111",
            },
        )
        assert resp.status_code == 201
        inc_id = resp.json()["id"]

        details = client.get(f"/api/v1/incidents/{inc_id}/details")
        assert details.status_code == 200
        d = details.json()
        assert d["incident"]["id"] == inc_id
        assert d["fix_branch"] == f"autofixops/fix-{inc_id[:8]}"
        assert isinstance(d["analyses"], list)
        assert isinstance(d["actions"], list)
        assert isinstance(d["validations"], list)

        # Unregistered external repo sync must be blocked when GITHUB_REPO is set
        with patch("backend.api.v1.webhooks.settings") as mock_settings:
            mock_settings.GITHUB_REPO = "deepakisactive/Test-AutoFixOps"
            blocked = client.post(
                "/api/v1/webhooks/github/sync",
                params={"repository": "stranger/unregistered-repo", "branch": "main"},
            )
            assert blocked.status_code == 400
            assert "connected first" in blocked.json()["detail"]
