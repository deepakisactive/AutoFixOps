"""Tests for the AI agent system (uses Google Gemini API service)."""
import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from backend.agents.schemas import (
    ClassificationResult,
    RootCauseResult,
    RemediationPlanResult,
    SafetyValidationResult,
    ExecutionResult,
    ValidationResult,
    LearningResult,
    ActionModel,
)


class TestAgentSystem:
    """Test the AgentSystem orchestrator with mocked Gemini service."""

    @pytest.fixture
    def agent(self):
        with patch("backend.agents.core.gemini_service") as mock_gemini:
            from backend.agents.core import AgentSystem
            system = AgentSystem()
            yield system, mock_gemini

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_classify_failure(self, agent):
        system, mock_gemini = agent
        expected = ClassificationResult(failure_category="DEPENDENCY_FAILURE")
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        result = await system.classify_failure("ModuleNotFoundError: No module named 'requests'")
        assert result.failure_category == "DEPENDENCY_FAILURE"
        mock_gemini.generate_structured_output.assert_called_once()

    @pytest.mark.asyncio
    async def test_classify_failure_build(self, agent):
        system, mock_gemini = agent
        expected = ClassificationResult(failure_category="BUILD_FAILURE")
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        result = await system.classify_failure("ERROR: Build failed — compilation error")
        assert result.failure_category == "BUILD_FAILURE"

    @pytest.mark.asyncio
    async def test_classify_failure_infrastructure(self, agent):
        system, mock_gemini = agent
        expected = ClassificationResult(failure_category="INFRASTRUCTURE_FAILURE")
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        result = await system.classify_failure("Pod OOMKilled: out of memory")
        assert result.failure_category == "INFRASTRUCTURE_FAILURE"

    # ------------------------------------------------------------------
    # Root Cause Analysis
    # ------------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_analyze_root_cause(self, agent):
        system, mock_gemini = agent
        expected = RootCauseResult(
            primary_root_cause="Missing dependency",
            contributing_factors=["No requirements.txt update"],
            confidence=91.0,
            recommended_remediation="Run pip install requests",
        )
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        result = await system.analyze_root_cause("ERROR: ModuleNotFoundError: requests")
        assert result.primary_root_cause == "Missing dependency"
        assert result.confidence == 91.0

    @pytest.mark.asyncio
    async def test_analyze_root_cause_truncates_context(self, agent):
        system, mock_gemini = agent
        expected = RootCauseResult(
            primary_root_cause="OOM",
            contributing_factors=[],
            confidence=80.0,
            recommended_remediation="Scale up",
        )
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        big_context = "\n".join([f"ERROR line {i}" for i in range(1000)])
        await system.analyze_root_cause(big_context)
        call_args = mock_gemini.generate_structured_output.call_args
        prompt = call_args[0][0]
        assert len(prompt) < 6000

    # ------------------------------------------------------------------
    # Remediation Planning
    # ------------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_plan_remediation(self, agent):
        system, mock_gemini = agent
        expected = RemediationPlanResult(
            actions=[ActionModel(action_type="ADD_DEPENDENCY", payload={"dependency": "requests"})]
        )
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        result = await system.plan_remediation("Missing dependency: requests")
        assert len(result.actions) == 1
        assert result.actions[0].action_type == "ADD_DEPENDENCY"

    @pytest.mark.asyncio
    async def test_plan_remediation_multiple_actions(self, agent):
        system, mock_gemini = agent
        expected = RemediationPlanResult(
            actions=[
                ActionModel(action_type="ADD_DEPENDENCY", payload={"dependency": "flask"}),
                ActionModel(action_type="RESTART_CONTAINER", payload={"container_name": "web-1"}),
            ]
        )
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        result = await system.plan_remediation("Missing dependency and container crash")
        assert len(result.actions) == 2

    # ------------------------------------------------------------------
    # Safety Validation
    # ------------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_validate_safety_safe_plan(self, agent):
        system, mock_gemini = agent
        expected = SafetyValidationResult(is_safe=True, reason="Plan contains only allowed actions")
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        result = await system.validate_safety('[{"action_type": "ADD_DEPENDENCY"}]')
        assert result.is_safe is True

    @pytest.mark.asyncio
    async def test_validate_safety_unsafe_plan(self, agent):
        system, mock_gemini = agent
        expected = SafetyValidationResult(is_safe=False, reason="Plan contains destructive action")
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        result = await system.validate_safety('[{"action_type": "DELETE_DATABASE"}]')
        assert result.is_safe is False
        assert "destructive" in result.reason.lower()

    # ------------------------------------------------------------------
    # Execution (no LLM)
    # ------------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_execute_plan_success(self, agent):
        system, _ = agent
        actions = [ActionModel(action_type="ADD_DEPENDENCY", payload={"dependency": "requests"})]
        with patch("backend.services.execution_service.execution_service") as mock_exec:
            mock_exec.execute_action.return_value = True
            result = await system.execute_plan(actions)
            assert result.success is True
            assert "ADD_DEPENDENCY" in result.logs

    @pytest.mark.asyncio
    async def test_execute_plan_failure(self, agent):
        system, _ = agent
        actions = [ActionModel(action_type="ADD_DEPENDENCY", payload={"dependency": "bad-pkg"})]
        with patch("backend.services.execution_service.execution_service") as mock_exec:
            mock_exec.execute_action.return_value = False
            result = await system.execute_plan(actions)
            assert result.success is False

    @pytest.mark.asyncio
    async def test_execute_plan_exception(self, agent):
        system, _ = agent
        actions = [ActionModel(action_type="RESTART_CONTAINER", payload={"container_name": "test"})]
        with patch("backend.services.execution_service.execution_service") as mock_exec:
            mock_exec.execute_action.side_effect = PermissionError("Blocked")
            result = await system.execute_plan(actions)
            assert result.success is False
            assert "Error" in result.logs

    @pytest.mark.asyncio
    async def test_execute_plan_partial_failure(self, agent):
        """If one action fails and another succeeds, overall should be failure."""
        system, _ = agent
        actions = [
            ActionModel(action_type="ADD_DEPENDENCY", payload={"dependency": "requests"}),
            ActionModel(action_type="RESTART_CONTAINER", payload={"container_name": "web"}),
        ]
        with patch("backend.services.execution_service.execution_service") as mock_exec:
            mock_exec.execute_action.side_effect = [True, False]
            result = await system.execute_plan(actions)
            assert result.success is False
            assert "ADD_DEPENDENCY" in result.logs
            assert "RESTART_CONTAINER" in result.logs

    @pytest.mark.asyncio
    async def test_execute_plan_empty_actions(self, agent):
        """Executing an empty plan should succeed."""
        system, _ = agent
        result = await system.execute_plan([])
        assert result.success is True
        assert result.logs == ""

    # ------------------------------------------------------------------
    # Validate Resolution (no LLM — checks GitHub)
    # ------------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_validate_resolution_success(self, agent):
        system, _ = agent
        mock_run = MagicMock()
        mock_run.conclusion = "success"
        mock_run.status = "completed"
        mock_run.id = 12345
        mock_run.event = "push"
        mock_run.head_branch = "main"
        mock_runs = [mock_run]
        mock_repo = MagicMock()
        mock_repo.get_workflow_runs.return_value = mock_runs

        with patch("backend.services.github.github_service") as mock_gh:
            mock_gh.get_repo.return_value = mock_repo
            with patch("backend.core.config.settings") as mock_settings:
                mock_settings.GITHUB_REPO = "owner/repo"
                result = await system.validate_resolution("incident-1")
                assert result.is_resolved is True

    @pytest.mark.asyncio
    async def test_validate_resolution_failure(self, agent):
        system, _ = agent
        mock_run = MagicMock()
        mock_run.conclusion = "failure"
        mock_run.status = "completed"
        mock_run.id = 12345
        mock_run.event = "push"
        mock_run.head_branch = "main"
        mock_runs = [mock_run]
        mock_repo = MagicMock()
        mock_repo.get_workflow_runs.return_value = mock_runs

        with patch("backend.services.github.github_service") as mock_gh:
            mock_gh.get_repo.return_value = mock_repo
            with patch("backend.core.config.settings") as mock_settings:
                mock_settings.GITHUB_REPO = "owner/repo"
                result = await system.validate_resolution("incident-1")
                assert result.is_resolved is False

    @pytest.mark.asyncio
    async def test_validate_resolution_no_runs(self, agent):
        system, _ = agent
        mock_runs = MagicMock()
        mock_runs.totalCount = 0
        mock_repo = MagicMock()
        mock_repo.get_workflow_runs.return_value = mock_runs

        with patch("backend.services.github.github_service") as mock_gh:
            mock_gh.get_repo.return_value = mock_repo
            with patch("backend.core.config.settings") as mock_settings:
                mock_settings.GITHUB_REPO = "owner/repo"
                result = await system.validate_resolution("incident-1")
                assert result.is_resolved is False
                assert "No workflow runs found" in result.details

    @pytest.mark.asyncio
    async def test_validate_resolution_exception(self, agent):
        system, _ = agent
        with patch("backend.services.github.github_service") as mock_gh:
            mock_gh.get_repo.side_effect = Exception("Connection error")
            with patch("backend.core.config.settings") as mock_settings:
                mock_settings.GITHUB_REPO = "owner/repo"
                result = await system.validate_resolution("incident-1")
                assert result.is_resolved is False
                assert "Connection error" in result.details

    # ------------------------------------------------------------------
    # Learning Extraction
    # ------------------------------------------------------------------
    @pytest.mark.asyncio
    async def test_extract_learning(self, agent):
        system, mock_gemini = agent
        expected = LearningResult(pattern_extracted=True, signature="ModuleNotFoundError-requests")
        mock_gemini.generate_structured_output = AsyncMock(return_value=expected)
        result = await system.extract_learning("Incident: ModuleNotFoundError fixed by adding requests")
        assert result.pattern_extracted is True
        assert "requests" in result.signature
