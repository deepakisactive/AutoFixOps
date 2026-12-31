import ast
import difflib
import logging
import subprocess
from backend.core.config import settings

logger = logging.getLogger(__name__)

SAFE_ACTIONS = {
    "ADD_DEPENDENCY",
    "CREATE_PULL_REQUEST",
    "FIX_PYTEST_CONFIG",
    "UPDATE_FILE",
    "RESTART_CONTAINER",
}

BLOCKED_ACTIONS = {
    "DELETE_DATABASE",
    "DELETE_REPOSITORY",
    "DROP_TABLES",
    "RM_RF",
}

class ExecutionService:
    def validate_action_policy(
        self,
        action_type: str,
        file_path: str | None = None,
        content: str | None = None,
    ) -> dict:
        """Deterministically validate an action against policy, path, test-file, and Python AST guardrails."""
        checks: list[dict] = []

        if action_type in BLOCKED_ACTIONS:
            checks.append({"name": "Policy Allowlist", "passed": False, "detail": f"Blocked action '{action_type}'"})
            return {
                "allowed": False,
                "blocked_by": "BLOCKED_ACTION",
                "reason": f"Action '{action_type}' is explicitly blocked by safety policy.",
                "checks": checks,
            }

        if action_type not in SAFE_ACTIONS:
            checks.append({"name": "Policy Allowlist", "passed": False, "detail": f"Unknown action '{action_type}'"})
            return {
                "allowed": False,
                "blocked_by": "UNKNOWN_ACTION",
                "reason": f"Action '{action_type}' is not in the allowed action set.",
                "checks": checks,
            }

        checks.append({"name": "Policy Allowlist", "passed": True, "detail": f"'{action_type}' is allowed"})

        if action_type != "UPDATE_FILE":
            return {
                "allowed": True,
                "normalized_path": file_path,
                "reason": f"Action '{action_type}' passed policy validation.",
                "checks": checks,
            }

        raw_path = (file_path or "").strip().replace("\\", "/")
        if not raw_path:
            checks.append({"name": "Target Path", "passed": False, "detail": "Empty file path"})
            return {
                "allowed": False,
                "blocked_by": "EMPTY_PATH",
                "reason": "Target file path cannot be empty.",
                "checks": checks,
            }

        if ".." in raw_path.split("/"):
            checks.append({"name": "Path Traversal Guard", "passed": False, "detail": f"Unsafe path '{file_path}'"})
            return {
                "allowed": False,
                "blocked_by": "PATH_TRAVERSAL",
                "reason": f"Blocked unsafe path traversal in '{file_path}'.",
                "checks": checks,
            }

        norm_path = raw_path
        while norm_path.startswith("./"):
            norm_path = norm_path[2:]
        norm_path = norm_path.lstrip("/")
        if not norm_path:
            checks.append({"name": "Path Traversal Guard", "passed": False, "detail": "Path resolves empty"})
            return {
                "allowed": False,
                "blocked_by": "EMPTY_PATH",
                "reason": f"Target file path '{file_path}' is empty after normalization.",
                "checks": checks,
            }
        checks.append({"name": "Path Traversal Guard", "passed": True, "detail": f"Normalized to '{norm_path}'"})

        low_path = norm_path.lower()
        if (
            low_path.startswith("tests/")
            or low_path.startswith("test_")
            or "/test_" in low_path
            or low_path.endswith("_test.py")
        ):
            checks.append({"name": "Test-File Protection", "passed": False, "detail": f"Blocked edit to '{norm_path}'"})
            return {
                "allowed": False,
                "blocked_by": "TEST_FILE_PROTECTION",
                "normalized_path": norm_path,
                "reason": f"Blocked modification to test file '{norm_path}' to prevent test-masking.",
                "checks": checks,
            }
        checks.append({"name": "Test-File Protection", "passed": True, "detail": "Source/config file (not a test)"})

        if low_path.endswith(".py"):
            try:
                ast.parse(content or "", filename=norm_path)
            except SyntaxError as se:
                checks.append({
                    "name": "Python AST Syntax",
                    "passed": False,
                    "detail": f"Line {se.lineno}: {se.msg}",
                })
                return {
                    "allowed": False,
                    "blocked_by": "AST_SYNTAX_ERROR",
                    "normalized_path": norm_path,
                    "line": se.lineno,
                    "offset": se.offset,
                    "reason": f"Python syntax error on line {se.lineno}: {se.msg}",
                    "checks": checks,
                }
            checks.append({"name": "Python AST Syntax", "passed": True, "detail": "Valid Python AST"})
        else:
            checks.append({"name": "Python AST Syntax", "passed": True, "detail": "Non-Python file (skipped)"})

        return {
            "allowed": True,
            "normalized_path": norm_path,
            "reason": "All policy and Python AST syntax checks passed.",
            "checks": checks,
        }

    def execute_action(self, action_type: str, payload: dict) -> bool:
        if action_type in BLOCKED_ACTIONS:
            logger.error(f"Policy Violation: Attempted to execute blocked action {action_type}")
            raise PermissionError(f"Action {action_type} is explicitly blocked by policy.")
            
        if action_type not in SAFE_ACTIONS:
            logger.warning(f"Unknown action {action_type} requested.")
            return False
            
        logger.info(f"Executing allowed action: {action_type} with payload {payload}")
        
        if action_type == "ADD_DEPENDENCY":
            return self._execute_add_dependency(payload)
        elif action_type == "CREATE_PULL_REQUEST":
            return self._execute_create_pr(payload)
        elif action_type == "FIX_PYTEST_CONFIG":
            return self._execute_fix_pytest_config(payload)
        elif action_type == "UPDATE_FILE":
            return self._execute_update_file(payload)
        elif action_type == "RESTART_CONTAINER":
            return self._execute_restart_container(payload)
        return False

    def _get_branch(self, payload: dict) -> tuple[str, str, str]:
        incident_id = payload.get("incident_id", "")
        branch = payload.get("branch") or (f"autofixops/fix-{incident_id[:8]}" if incident_id else "autofixops-fix")
        base_branch = payload.get("base_branch", "main")
        repo_name = payload.get("repository", settings.GITHUB_REPO)
        return branch, base_branch, repo_name

    def _execute_add_dependency(self, payload: dict) -> bool:
        dependency = payload.get("dependency") or payload.get("dependency_name")
        branch, base_branch, repo_name = self._get_branch(payload)
        incident_id = payload.get("incident_id", "")
        token = payload.get("github_token")

        if not dependency:
            logger.warning("ADD_DEPENDENCY: no dependency specified in payload")
            return False
        from backend.services.github import github_service
        try:
            dep_clean = dependency.strip().lower()
            if dep_clean in ("app", "main", "tests", "src", "backend"):
                logger.info(f"ADD_DEPENDENCY: '{dependency}' is a local module. Applying FIX_PYTEST_CONFIG instead.")
                return self._execute_fix_pytest_config(payload)

            # Ensure branch exists from base_branch
            github_service.create_branch(repo_name, base_branch, branch, token=token)

            try:
                existing = github_service.get_repo(repo_name, token=token).get_contents("requirements.txt", ref=branch)
                if isinstance(existing, list):
                    existing = existing[0]
                current_content = existing.decoded_content.decode("utf-8")
            except Exception:
                current_content = "pytest>=8.0.0\n"

            lines = [l.strip() for l in current_content.splitlines() if l.strip()]
            if not any("pytest" in l.lower() for l in lines):
                lines.insert(0, "pytest>=8.0.0")

            if dependency.strip() not in lines:
                lines.append(dependency.strip())

            new_content = "\n".join(lines) + "\n"
            github_service.update_file_content(
                repo_name, "requirements.txt", new_content,
                f"[AutoFixOps] Add {dependency} dependency", branch, base_branch, token=token
            )
            logger.info(f"ADD_DEPENDENCY: updated {repo_name}/requirements.txt on branch {branch}")

            try:
                title = f"[AutoFixOps] Add {dependency} dependency"
                if incident_id:
                    title += f" (Incident {incident_id[:8]})"
                body = (
                    f"Automated remediation by AutoFixOps.\n\n"
                    f"- Added `{dependency}` to `requirements.txt`.\n"
                    f"- Source branch: `{branch}`\n"
                    f"- Target branch: `{base_branch}`\n"
                )
                pr_url = github_service.create_pull_request(
                    repo_name=repo_name,
                    title=title,
                    body=body,
                    head=branch,
                    base=base_branch,
                    token=token,
                )
                if isinstance(pr_url, str) and pr_url.startswith("http"):
                    payload["pr_url"] = pr_url
            except Exception as pe:
                logger.debug(f"ADD_DEPENDENCY: PR creation note: {pe}")

            return True
        except Exception as e:
            logger.error(f"ADD_DEPENDENCY: failed — {e}", exc_info=True)
            return False

    def _execute_fix_pytest_config(self, payload: dict) -> bool:
        """Create conftest.py in the repo root to fix pytest sys.path issues (ModuleNotFoundError)."""
        branch, base_branch, repo_name = self._get_branch(payload)
        incident_id = payload.get("incident_id", "")
        token = payload.get("github_token")
        from backend.services.github import github_service
        try:
            # Ensure branch exists from base_branch
            github_service.create_branch(repo_name, base_branch, branch, token=token)

            conftest_content = (
                "# conftest.py — auto-generated by AutoFixOps\n"
                "# Adds the repo root to sys.path so local packages are importable.\n"
                "import sys, os\n"
                "sys.path.insert(0, os.path.dirname(__file__))\n"
            )
            github_service.update_file_content(
                repo_name, "conftest.py", conftest_content,
                "[AutoFixOps] Add conftest.py to fix pytest import path", branch, base_branch, token=token
            )
            logger.info(f"FIX_PYTEST_CONFIG: created conftest.py in {repo_name} on branch {branch}")

            # Also ensure requirements.txt on branch has pytest
            try:
                existing = github_service.get_repo(repo_name, token=token).get_contents("requirements.txt", ref=branch)
                if isinstance(existing, list):
                    existing = existing[0]
                req_content = existing.decoded_content.decode("utf-8")
                if "pytest" not in req_content.lower():
                    github_service.update_file_content(
                        repo_name, "requirements.txt", "pytest>=8.0.0\n",
                        "[AutoFixOps] Ensure pytest is in requirements.txt", branch, base_branch, token=token
                    )
            except Exception:
                pass

            try:
                title = f"[AutoFixOps] Fix pytest import path"
                if incident_id:
                    title += f" (Incident {incident_id[:8]})"
                body = (
                    "AutoFixOps detected `ModuleNotFoundError` in CI.\n\n"
                    "Added `conftest.py` to the repo root so pytest can import local modules without sys.path issues.\n"
                    f"- Source branch: `{branch}`\n"
                    f"- Target branch: `{base_branch}`\n"
                )
                pr_url = github_service.create_pull_request(
                    repo_name=repo_name,
                    title=title,
                    body=body,
                    head=branch,
                    base=base_branch,
                    token=token,
                )
                if isinstance(pr_url, str) and pr_url.startswith("http"):
                    payload["pr_url"] = pr_url
                logger.info(f"FIX_PYTEST_CONFIG: created/found PR for branch {branch}")
            except Exception as pe:
                logger.debug(f"FIX_PYTEST_CONFIG: PR creation note: {pe}")

            return True
        except Exception as e:
            logger.error(f"FIX_PYTEST_CONFIG: failed — {e}", exc_info=True)
            return False

    def _execute_update_file(self, payload: dict) -> bool:
        """Update or create a safe, syntax-validated file in the target repository on the remediation branch."""
        branch, base_branch, repo_name = self._get_branch(payload)
        incident_id = payload.get("incident_id", "")
        token = payload.get("github_token")
        file_path = payload.get("file_path") or payload.get("path")
        content = payload.get("content", "")
        if not file_path:
            logger.warning("UPDATE_FILE: no file_path specified in payload")
            return False

        # Validate path, test-file protection, and Python AST syntax via shared guardrail checker
        verdict = self.validate_action_policy("UPDATE_FILE", file_path=file_path, content=content)
        if not verdict["allowed"]:
            logger.warning("UPDATE_FILE: %s (%s)", verdict["reason"], verdict.get("blocked_by"))
            return False
        norm_path = verdict["normalized_path"]

        commit_message = payload.get("commit_message") or payload.get("message", f"[AutoFixOps] Update {norm_path}")
        from backend.services.github import github_service
        try:
            github_service.create_branch(repo_name, base_branch, branch, token=token)

            if norm_path == "requirements.txt" and "pytest" not in content.lower():
                content = "pytest>=8.0.0\n" + content

            # Capture unified diff before updating the file (best-effort)
            try:
                repo = github_service.get_repo(repo_name, token=token)
                old_content = None
                for ref in (branch, base_branch):
                    try:
                        existing = repo.get_contents(norm_path, ref=ref)
                        if isinstance(existing, list):
                            existing = existing[0]
                        old_content = existing.decoded_content.decode("utf-8", errors="ignore")
                        break
                    except Exception:
                        continue
                if isinstance(old_content, str):
                    diff_lines = list(
                        difflib.unified_diff(
                            old_content.splitlines(),
                            content.splitlines(),
                            fromfile=f"a/{norm_path}",
                            tofile=f"b/{norm_path}",
                            lineterm="",
                        )
                    )
                    if diff_lines:
                        payload["diff"] = "\n".join(diff_lines)[:4000]
            except Exception:
                pass

            github_service.update_file_content(repo_name, norm_path, content, commit_message, branch, base_branch, token=token)
            logger.info(f"UPDATE_FILE: updated {norm_path} in {repo_name} on branch {branch}")

            try:
                title = f"[AutoFixOps] Update {norm_path}"
                if incident_id:
                    title += f" (Incident {incident_id[:8]})"
                body = (
                    f"AutoFixOps automated file update: {commit_message}\n\n"
                    f"- Modified file: `{norm_path}`\n"
                    f"- Source branch: `{branch}`\n"
                    f"- Target branch: `{base_branch}`\n"
                )
                pr_url = github_service.create_pull_request(
                    repo_name=repo_name,
                    title=title,
                    body=body,
                    head=branch,
                    base=base_branch,
                    token=token,
                )
                if isinstance(pr_url, str) and pr_url.startswith("http"):
                    payload["pr_url"] = pr_url
            except Exception as pe:
                logger.debug(f"UPDATE_FILE: PR creation note: {pe}")

            return True
        except Exception as e:
            logger.error(f"UPDATE_FILE: failed — {e}", exc_info=True)
            return False

    def _execute_create_pr(self, payload: dict) -> bool:
        from backend.services.github import github_service
        branch, base_branch, repo_name = self._get_branch(payload)
        token = payload.get("github_token")
        try:
            url = github_service.create_pull_request(
                repo_name=repo_name,
                title=payload.get("title", f"[AutoFixOps] Automated Remediation ({branch})"),
                body=payload.get("body", "AutoFixOps automated fix"),
                head=branch,
                base=base_branch,
                token=token,
            )
            if isinstance(url, str) and url.startswith("http"):
                payload["pr_url"] = url
            logger.info(f"CREATE_PULL_REQUEST: PR ready at {url}")
            return True
        except Exception as e:
            logger.error(f"CREATE_PULL_REQUEST: failed — {e}")
            return False
        
    def _execute_restart_container(self, payload: dict) -> bool:
        container_name = payload.get("container_name") or payload.get("service") or payload.get("pod_name")
        if not container_name:
            return False
        if container_name in ("your_container_name", "container_name", "<container_name>"):
            logger.info("RESTART_CONTAINER: placeholder container name provided, skipping container restart")
            return True
        try:
            res = subprocess.run(["docker", "restart", container_name], capture_output=True)
            return res.returncode == 0
        except FileNotFoundError:
            logger.warning("RESTART_CONTAINER: docker CLI not available inside container environment, skipped")
            return True
        except Exception as e:
            logger.error(f"RESTART_CONTAINER: failed — {e}")
            return False

execution_service = ExecutionService()
