"""Unit tests covering Option B security, guardrails, analytics, and validation improvements."""
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
import pytest

from backend.core.security import decrypt_secret, encrypt_secret
from backend.services.execution_service import ExecutionService


class TestSecretEncryption:
    def test_encrypt_decrypt_roundtrip_and_idempotency(self):
        raw = "github_pat_example_secret_123"
        enc = encrypt_secret(raw)
        assert enc is not None and enc != raw
        assert enc.startswith("enc:v1:")
        # Idempotent
        assert encrypt_secret(enc) == enc
        assert decrypt_secret(enc) == raw

    def test_decrypt_plaintext_legacy_fallback(self):
        assert decrypt_secret("plain_legacy_token") == "plain_legacy_token"
        assert decrypt_secret(None) is None
        assert encrypt_secret("") == ""


class TestExecutionGuardrails:
    @pytest.fixture
    def exec_svc(self):
        return ExecutionService()

    @patch("backend.services.github.github_service")
    def test_blocks_test_file_modification(self, mock_gh, exec_svc):
        ok = exec_svc._execute_update_file({
            "file_path": "tests/test_app.py",
            "content": "def test_ok(): assert True\n",
            "repository": "owner/repo",
        })
        assert ok is False
        mock_gh.update_file_content.assert_not_called()

    @patch("backend.services.github.github_service")
    def test_blocks_path_traversal(self, mock_gh, exec_svc):
        ok = exec_svc._execute_update_file({
            "file_path": "../secret.py",
            "content": "x = 1\n",
            "repository": "owner/repo",
        })
        assert ok is False
        mock_gh.update_file_content.assert_not_called()

    @patch("backend.services.github.github_service")
    def test_blocks_invalid_python_syntax(self, mock_gh, exec_svc):
        ok = exec_svc._execute_update_file({
            "file_path": "app/main.py",
            "content": "def broken(:\n    return 1\n",
            "repository": "owner/repo",
        })
        assert ok is False
        mock_gh.update_file_content.assert_not_called()

    @patch("backend.services.github.github_service")
    def test_valid_update_file_captures_pr_url(self, mock_gh, exec_svc):
        mock_repo = MagicMock()
        mock_file = MagicMock()
        mock_file.decoded_content = b"def add(a, b):\n    return a - b\n"
        mock_repo.get_contents.return_value = mock_file
        mock_gh.get_repo.return_value = mock_repo
        mock_gh.create_pull_request.return_value = "https://github.com/owner/repo/pull/42"
        payload = {
            "file_path": "app/main.py",
            "content": "def add(a, b):\n    return a + b\n",
            "repository": "owner/repo",
        }
        ok = exec_svc._execute_update_file(payload)
        assert ok is True
        assert payload["pr_url"] == "https://github.com/owner/repo/pull/42"
        assert "diff" in payload
        assert "-    return a - b" in payload["diff"]
        assert "+    return a + b" in payload["diff"]


class TestOptionBEndpoints:
    @pytest.mark.asyncio
    async def test_incidents_sorted_desc_and_analytics_summary(self, client):
        with patch("backend.services.incident_service.github_service"):
            r1 = client.post(
                "/api/v1/incidents/",
                json={"repository": "deepakisactive/Test-AutoFixOps", "branch": "main", "pipeline_id": "1001"},
            )
            r2 = client.post(
                "/api/v1/incidents/",
                json={"repository": "deepakisactive/Test-AutoFixOps", "branch": "main", "pipeline_id": "1002"},
            )
        assert r1.status_code == 201 and r2.status_code == 201
        id1, id2 = r1.json()["id"], r2.json()["id"]

        listed = client.get("/api/v1/incidents/").json()
        ids = [i["id"] for i in listed]
        assert ids.index(id2) < ids.index(id1)

        summary = client.get(
            "/api/v1/incidents/analytics/summary",
            params={"repository": "deepakisactive/Test-AutoFixOps"},
        )
        assert summary.status_code == 200
        s = summary.json()
        assert s["total"] >= 2
        assert "avg_resolution_seconds" in s
        assert "failure_categories" in s
        assert isinstance(s["recent_runs"], list)
        assert "id" in s["recent_runs"][0]
        assert "branch" in s["recent_runs"][0]
        assert "root_cause" in s["recent_runs"][0]
        assert "pr_url" in s["recent_runs"][0]

        det = client.get(f"/api/v1/incidents/{id2}/details")
        assert det.status_code == 200
        d = det.json()
        assert "evidence_logs" in d
        assert "pr_url" in d
        assert isinstance(d["diffs"], list)
        assert isinstance(d["duration_seconds"], int)

    @pytest.mark.asyncio
    async def test_external_repo_guard_on_create_incident(self, client):
        with patch("backend.api.v1.incidents.settings") as mock_settings:
            mock_settings.GITHUB_REPO = "deepakisactive/Test-AutoFixOps"
            resp = client.post(
                "/api/v1/incidents/",
                json={"repository": "random/other-repo", "branch": "main", "pipeline_id": "999"},
            )
            assert resp.status_code == 400
            assert "connected first" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_repo_verify_endpoint(self, client):
        mock_repo = MagicMock()
        mock_repo.permissions.push = True
        mock_repo.get_branch.return_value = MagicMock()
        mock_resp = MagicMock(status_code=200)

        with patch("backend.api.v1.repos.github_service") as mock_gh, \
             patch("backend.api.v1.repos.httpx.get", return_value=mock_resp):
            mock_gh.get_repo.return_value = mock_repo
            ok = client.post(
                "/api/v1/repos/verify",
                json={
                    "repository": "alice/demo",
                    "default_branch": "main",
                    "github_token": "ghp_tok",
                    "gemini_api_key": "AIza_key",
                },
            )
            assert ok.status_code == 200
            assert ok.json()["push_access"] is True
            assert ok.json()["gemini_valid"] is True

        # Reject invalid Gemini key
        bad_resp = MagicMock(status_code=401)
        with patch("backend.api.v1.repos.github_service") as mock_gh, \
             patch("backend.api.v1.repos.httpx.get", return_value=bad_resp):
            mock_gh.get_repo.return_value = mock_repo
            bad = client.post(
                "/api/v1/repos/verify",
                json={
                    "repository": "alice/demo",
                    "default_branch": "main",
                    "github_token": "ghp_tok",
                    "gemini_api_key": "bad_key",
                },
            )
            assert bad.status_code == 400
            assert "Gemini" in bad.json()["detail"]

    @pytest.mark.asyncio
    async def test_validate_node_fast_fails_on_zero_diff(self):
        from backend.workflows.graph import validate_node
        from backend.agents.schemas import ExecutionResult
        from backend.workflows.state import IncidentState

        state = IncidentState(
            incident_id="test-zero",
            evidence="",
            classification=None,
            root_cause=None,
            remediation_plan=None,
            safety_validation=None,
            execution_result=ExecutionResult(success=True, logs="ok"),
            validation_result=None,
            learning_result=None,
            retry_count=0,
            status="EXECUTING",
            branch="autofixops/fix-zero",
            base_branch="main",
            repository="owner/repo",
        )
        with patch("backend.services.github.github_service.has_branch_diff", return_value=False):
            res = await validate_node(state)
        assert res["validation_result"].is_resolved is False
        assert "No new commits" in res["validation_result"].details

    @pytest.mark.asyncio
    async def test_guardrail_sandbox_endpoint_all_cases(self, client):
        # 1. Valid Python update
        ok = client.post(
            "/api/v1/incidents/guardrails/check",
            json={"action_type": "UPDATE_FILE", "file_path": "app/main.py", "content": "x = 1 + 2\n"},
        )
        assert ok.status_code == 200
        assert ok.json()["allowed"] is True

        # 2. Test-file protection
        tst = client.post(
            "/api/v1/incidents/guardrails/check",
            json={"action_type": "UPDATE_FILE", "file_path": "tests/test_app.py", "content": "assert True\n"},
        )
        assert tst.status_code == 200
        assert tst.json()["allowed"] is False
        assert tst.json()["blocked_by"] == "TEST_FILE_PROTECTION"

        # 3. Broken Python AST syntax
        ast_bad = client.post(
            "/api/v1/incidents/guardrails/check",
            json={"action_type": "UPDATE_FILE", "file_path": "app/main.py", "content": "print(1;\n"},
        )
        assert ast_bad.status_code == 200
        assert ast_bad.json()["allowed"] is False
        assert ast_bad.json()["blocked_by"] == "AST_SYNTAX_ERROR"
        assert ast_bad.json()["line"] == 1

        # 4. Path traversal
        trav = client.post(
            "/api/v1/incidents/guardrails/check",
            json={"action_type": "UPDATE_FILE", "file_path": "../.env", "content": "KEY=1\n"},
        )
        assert trav.status_code == 200
        assert trav.json()["allowed"] is False
        assert trav.json()["blocked_by"] == "PATH_TRAVERSAL"

        # 5. Blocked action
        blk = client.post(
            "/api/v1/incidents/guardrails/check",
            json={"action_type": "DELETE_DATABASE", "file_path": "", "content": ""},
        )
        assert blk.status_code == 200
        assert blk.json()["allowed"] is False
        assert blk.json()["blocked_by"] == "BLOCKED_ACTION"

    @pytest.mark.asyncio
    async def test_learning_patterns_endpoint(self, client):
        resp = client.get("/api/v1/incidents/learning/patterns")
        assert resp.status_code == 200
        data = resp.json()
        assert "count" in data
        assert isinstance(data["patterns"], list)

    @pytest.mark.asyncio
    async def test_learning_service_save_and_increment(self, db_session):
        from backend.services.learning import LearningService
        from backend.models.learning_pattern import LearningPattern
        from sqlalchemy import select
        from contextlib import asynccontextmanager

        svc = LearningService()

        @asynccontextmanager
        async def _fake_session():
            yield db_session

        with patch("backend.services.learning.async_session_factory", _fake_session):
            p1 = await svc.save_pattern("syntax_error_test", "Missing paren", "UPDATE_FILE")
            assert p1 is not None and p1.occurrences == 1
            p2 = await svc.save_pattern("syntax_error_test", "Missing paren", "UPDATE_FILE")
            assert p2 is not None and p2.occurrences == 2

        res = await db_session.execute(
            select(LearningPattern).where(LearningPattern.failure_signature == "syntax_error_test")
        )
        row = res.scalar_one_or_none()
        assert row is not None and row.occurrences == 2
