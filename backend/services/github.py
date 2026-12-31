import re
import time
from github import Github, Auth
from github.Repository import Repository
from backend.core.config import settings
import logging

logger = logging.getLogger(__name__)

_PR_DIFF_CACHE: dict[tuple[str, str], tuple[float, tuple[str | None, list[dict]]]] = {}
_PR_DIFF_TTL = 300.0


class GitHubService:
    def __init__(self):
        if settings.GITHUB_TOKEN:
            auth = Auth.Token(settings.GITHUB_TOKEN)
            self.client = Github(auth=auth)
        else:
            self.client = None

    def _get_client(self, token: str | None = None) -> Github:
        if token:
            return Github(auth=Auth.Token(token))
        if not self.client:
            raise ValueError("GitHub Token not configured")
        return self.client

    def get_repo(self, repo_name: str, token: str | None = None) -> Repository:
        return self._get_client(token).get_repo(repo_name)

    def get_failed_workflow_runs(
        self,
        repo_name: str,
        branch: str | None = None,
        limit: int = 10,
        token: str | None = None,
    ) -> list[dict]:
        """Return recent failed GitHub Actions workflow runs (excluding autofixops branches)."""
        repo = self.get_repo(repo_name, token=token)
        kwargs = {"branch": branch} if branch else {}
        runs = repo.get_workflow_runs(**kwargs)
        failed: list[dict] = []
        for r in runs[: max(limit * 3, 20)]:
            head_branch = getattr(r, "head_branch", "") or ""
            if head_branch.startswith("autofixops/"):
                continue
            if (getattr(r, "conclusion", "") or "").lower() == "failure":
                created_at = getattr(r, "created_at", None)
                failed.append(
                    {
                        "id": r.id,
                        "name": getattr(r, "name", "CI"),
                        "head_branch": head_branch,
                        "head_sha": getattr(r, "head_sha", ""),
                        "status": getattr(r, "status", ""),
                        "conclusion": getattr(r, "conclusion", ""),
                        "html_url": getattr(r, "html_url", ""),
                        "created_at": created_at.isoformat() if created_at else "",
                    }
                )
                if len(failed) >= limit:
                    break
        return failed

    def get_latest_failed_run(
        self, repo_name: str, branch: str | None = None, token: str | None = None
    ) -> dict | None:
        """Return the most recent failed GitHub Actions run for repo/branch, if any."""
        runs = self.get_failed_workflow_runs(repo_name, branch=branch, limit=1, token=token)
        return runs[0] if runs else None

    def get_workflow_logs(
        self, repo_name: str, run_id: int, token: str | None = None
    ) -> str:
        repo = self.get_repo(repo_name, token=token)
        effective_token = token or settings.GITHUB_TOKEN
        try:
            run = repo.get_workflow_run(run_id)
            logs_url = run.logs_url or ""
            if effective_token and logs_url.startswith("http"):
                try:
                    import urllib.request
                    import io
                    import zipfile

                    req = urllib.request.Request(
                        f"https://api.github.com/repos/{repo_name}/actions/runs/{run_id}/logs",
                        headers={
                            "Authorization": f"Bearer {effective_token}",
                            "Accept": "application/vnd.github+json",
                        },
                    )
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        with zipfile.ZipFile(io.BytesIO(resp.read())) as z:
                            all_text = []
                            for name in z.namelist():
                                content = z.read(name).decode("utf-8", errors="ignore")
                                low = content.lower()
                                if any(tok in low for tok in ("error", "fail", "assert", "traceback", "exception")):
                                    all_lines = content.splitlines()
                                    tail = all_lines[-80:]
                                    all_text.append(f"--- {name} ---\n" + "\n".join(tail))
                            if all_text:
                                return "\n".join(all_text)[-8000:]
                except Exception:
                    pass
            return logs_url or f"Run {run_id} logs unavailable"
        except Exception as e:
            return f"Failed to fetch logs for run {run_id}: {str(e)}"

    def get_recent_commits(
        self, repo_name: str, branch: str = "main", limit: int = 10, token: str | None = None
    ):
        repo = self.get_repo(repo_name, token=token)
        commits = repo.get_commits(sha=branch)
        return [{"sha": c.sha, "message": c.commit.message} for c in commits[:limit]]

    def get_repo_source_context(
        self,
        repo_name: str,
        branch: str = "main",
        token: str | None = None,
        max_files: int = 12,
        max_total_chars: int = 12000,
    ) -> str:
        """Fetch source and test file contents from a branch so the LLM can diagnose & patch real code."""
        try:
            repo = self.get_repo(repo_name, token=token)
            try:
                tree = repo.get_git_tree(branch, recursive=True)
                blobs = [
                    item for item in tree.tree
                    if item.type == "blob"
                    and not any(skip in item.path for skip in ("__pycache__", ".git/", ".venv/", "node_modules/"))
                    and item.path.endswith((".py", "requirements.txt", "pyproject.toml", "pytest.ini", "setup.cfg"))
                ]
            except Exception:
                return ""

            snippets: list[str] = []
            total = 0
            for item in blobs[:max_files]:
                try:
                    f = repo.get_contents(item.path, ref=branch)
                    if isinstance(f, list):
                        f = f[0]
                    content = f.decoded_content.decode("utf-8", errors="ignore")[:3500]
                    block = f"=== FILE: {item.path} ===\n{content}"
                    if total + len(block) > max_total_chars:
                        break
                    snippets.append(block)
                    total += len(block)
                except Exception:
                    continue
            return "\n\n".join(snippets)
        except Exception as e:
            logger.debug("Could not fetch repo source context for %s@%s: %s", repo_name, branch, e)
            return ""

    def create_branch(
        self, repo_name: str, base_branch: str, new_branch: str, token: str | None = None
    ) -> str:
        repo = self.get_repo(repo_name, token=token)
        base_ref = repo.get_git_ref(f"heads/{base_branch}")
        try:
            repo.create_git_ref(ref=f"refs/heads/{new_branch}", sha=base_ref.object.sha)
            logger.info(
                f"Created fresh branch {new_branch} from {base_branch} (sha: {base_ref.object.sha[:8]}) in {repo_name}"
            )
        except Exception as e:
            logger.info(f"Branch {new_branch} already exists or reference could not be created: {e}")
        return new_branch

    def update_file_content(
        self,
        repo_name: str,
        file_path: str,
        content: str,
        commit_message: str,
        branch: str,
        base_branch: str = "main",
        token: str | None = None,
    ) -> str | None:
        repo = self.get_repo(repo_name, token=token)
        try:
            repo.get_branch(branch)
        except Exception:
            self.create_branch(repo_name, base_branch, branch, token=token)

        try:
            contents = repo.get_contents(file_path, ref=branch)
            if type(contents) is list:
                contents = contents[0]
            existing_content = contents.decoded_content.decode("utf-8")
            if existing_content.strip() == content.strip():
                logger.info(f"File {file_path} on {branch} already has identical content, skipping redundant commit")
                return contents.sha
            res = repo.update_file(contents.path, commit_message, content, contents.sha, branch=branch)
            commit_sha = (
                res["commit"].sha
                if isinstance(res, dict) and "commit" in res
                else getattr(getattr(res, "commit", None), "sha", None)
            )
            logger.info(f"Updated {file_path} on branch {branch} (commit {commit_sha[:8] if commit_sha else '?'})")
            return commit_sha
        except Exception:
            res = repo.create_file(file_path, commit_message, content, branch=branch)
            commit_sha = (
                res["commit"].sha
                if isinstance(res, dict) and "commit" in res
                else getattr(getattr(res, "commit", None), "sha", None)
            )
            logger.info(f"Created {file_path} on branch {branch} (commit {commit_sha[:8] if commit_sha else '?'})")
            return commit_sha

    def create_pull_request(
        self,
        repo_name: str,
        title: str,
        body: str,
        head: str,
        base: str = "main",
        token: str | None = None,
    ) -> str:
        repo = self.get_repo(repo_name, token=token)
        owner = repo.owner.login
        try:
            for pr in repo.get_pulls(state="open", base=base):
                if pr.head.ref == head or pr.head.label == f"{owner}:{head}":
                    pr.edit(title=title, body=body)
                    logger.info(f"Updated existing open PR #{pr.number} for branch {head}: {pr.html_url}")
                    return pr.html_url
        except Exception as e:
            logger.debug(f"Error checking existing PRs: {e}")

        pr = repo.create_pull(title=title, body=body, head=head, base=base)
        logger.info(f"Created fresh PR #{pr.number} ({head} -> {base}): {pr.html_url}")
        return pr.html_url

    def has_branch_diff(
        self,
        repo_name: str,
        base_branch: str,
        head_branch: str,
        token: str | None = None,
    ) -> bool:
        """Return True if head_branch is ahead of base_branch; True on API error to avoid false negatives."""
        try:
            repo = self.get_repo(repo_name, token=token)
            comparison = repo.compare(base_branch, head_branch)
            ahead_by = getattr(comparison, "ahead_by", None)
            if isinstance(ahead_by, int):
                return ahead_by > 0
            return True
        except Exception as e:
            logger.debug("Could not compare %s...%s in %s: %s", base_branch, head_branch, repo_name, e)
            return True

    def get_pr_info_and_diffs(
        self,
        repo_name: str,
        pr_url: str | None = None,
        head_branch: str | None = None,
        token: str | None = None,
    ) -> tuple[str | None, list[dict]]:
        """Fetch PR URL and unified file diffs with a 300s in-memory TTL cache."""
        if not token and not self.client:
            return pr_url, []
        cache_key = (repo_name, pr_url or head_branch or "")
        if not cache_key[1]:
            return pr_url, []
        cached = _PR_DIFF_CACHE.get(cache_key)
        if cached and (time.monotonic() - cached[0]) < _PR_DIFF_TTL:
            return cached[1]

        try:
            repo = self.get_repo(repo_name, token=token)
            pr = None
            if pr_url:
                m = re.search(r"/pull/(\d+)", pr_url)
                if m:
                    pr = repo.get_pull(int(m.group(1)))
            if pr is None and head_branch:
                owner = repo.owner.login
                pulls = repo.get_pulls(state="all", head=f"{owner}:{head_branch}")
                for candidate in pulls[:3]:
                    pr = candidate
                    break
            if pr is None:
                return pr_url, []

            found_url = getattr(pr, "html_url", None) or pr_url
            diffs = [
                {"filename": f.filename, "patch": f.patch}
                for f in pr.get_files()
                if getattr(f, "patch", None)
            ]
            result = (found_url, diffs)
            _PR_DIFF_CACHE[cache_key] = (time.monotonic(), result)
            return result
        except Exception as e:
            logger.debug("Could not fetch PR diffs for %s (%s): %s", repo_name, pr_url or head_branch, e)
            return pr_url, []


github_service = GitHubService()
