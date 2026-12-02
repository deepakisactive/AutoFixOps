"""Tests for execution service."""
import pytest
from unittest.mock import patch, MagicMock
from backend.services.execution_service import ExecutionService, SAFE_ACTIONS, BLOCKED_ACTIONS


class TestExecutionService:
    """Test execution service safety and action logic."""

    @pytest.fixture
    def exec_svc(self):
        return ExecutionService()

    def test_blocked_action_raises_permission_error(self, exec_svc):
        for action in BLOCKED_ACTIONS:
            with pytest.raises(PermissionError, match="explicitly blocked"):
                exec_svc.execute_action(action, {})

    def test_unknown_action_returns_false(self, exec_svc):
        assert exec_svc.execute_action("UNKNOWN_ACTION", {}) is False

    def test_safe_actions_set(self):
        assert "ADD_DEPENDENCY" in SAFE_ACTIONS
        assert "CREATE_PULL_REQUEST" in SAFE_ACTIONS
        assert "FIX_PYTEST_CONFIG" in SAFE_ACTIONS
        assert "UPDATE_FILE" in SAFE_ACTIONS
        assert "RESTART_CONTAINER" in SAFE_ACTIONS

    def test_blocked_actions_set(self):
        assert "DELETE_DATABASE" in BLOCKED_ACTIONS
        assert "DELETE_REPOSITORY" in BLOCKED_ACTIONS
        assert "DROP_TABLES" in BLOCKED_ACTIONS
        assert "RM_RF" in BLOCKED_ACTIONS

    def test_add_dependency_no_dependency_param(self, exec_svc):
        result = exec_svc._execute_add_dependency({})
        assert result is False

    @patch("backend.services.github.github_service")
    def test_add_dependency_success(self, mock_gh, exec_svc):
        mock_repo = MagicMock()
        mock_file = MagicMock()
        mock_file.decoded_content = b"pytest>=8.0\n"
        mock_repo.get_contents.return_value = mock_file
        mock_gh.get_repo.return_value = mock_repo
        mock_gh.create_pull_request.return_value = "https://github.com/owner/repo/pull/1"

        result = exec_svc._execute_add_dependency({"dependency": "requests", "repository": "owner/repo"})
        assert result is True
        mock_gh.update_file_content.assert_called_once()

    @patch("backend.services.github.github_service")
    def test_fix_pytest_config_success(self, mock_gh, exec_svc):
        mock_gh.create_pull_request.return_value = "https://github.com/owner/repo/pull/2"
        result = exec_svc._execute_fix_pytest_config({"repository": "owner/repo"})
        assert result is True
        assert mock_gh.update_file_content.call_count >= 1

    @patch("backend.services.github.github_service")
    def test_update_file_success(self, mock_gh, exec_svc):
        mock_gh.create_pull_request.return_value = "https://github.com/owner/repo/pull/3"
        result = exec_svc._execute_update_file({
            "file_path": "app/main.py",
            "content": "print('hello')",
            "repository": "owner/repo"
        })
        assert result is True
        mock_gh.update_file_content.assert_called_once()

    def test_update_file_no_path(self, exec_svc):
        result = exec_svc._execute_update_file({})
        assert result is False

    @patch("subprocess.run")
    def test_restart_container_success(self, mock_run, exec_svc):
        mock_run.return_value = MagicMock(returncode=0)
        result = exec_svc._execute_restart_container({"container_name": "api-1"})
        assert result is True
        mock_run.assert_called_once_with(["docker", "restart", "api-1"], capture_output=True)

    @patch("subprocess.run")
    def test_restart_container_no_name(self, mock_run, exec_svc):
        result = exec_svc._execute_restart_container({})
        assert result is False
        mock_run.assert_not_called()
