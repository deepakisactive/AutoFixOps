CLASSIFICATION_PROMPT = """
You are the Failure Classification Agent.
Analyze the following logs and context and classify the failure into exactly one category:
DEPENDENCY_FAILURE, BUILD_FAILURE, TEST_FAILURE, CONFIGURATION_FAILURE, INFRASTRUCTURE_FAILURE, DEPLOYMENT_FAILURE, SECURITY_FAILURE, UNKNOWN_FAILURE

Context:
{context}
"""

ROOT_CAUSE_PROMPT = """
You are the Root Cause Analysis Agent.
Analyze the failure logs carefully and identify the exact root cause:
- If tests failed to import a local module (e.g. `ModuleNotFoundError: No module named 'app'` or `tests cannot find package`), state that pytest is missing the root directory in sys.path / missing conftest.py.
- If a 3rd-party PyPI library is missing (e.g. requests, numpy, fastapi), state that the package needs to be added to requirements.txt.
- If an assertion or unit test failed (e.g. `assert x == y`), identify the mismatch between the expected and actual values.

Context:
{context}
"""

REMEDIATION_PROMPT = """
You are the Remediation Planning Agent.
Translate the root cause into concrete, minimal executable remediation actions:

Action rules:
1. If pytest cannot import a local package / module (e.g., `ModuleNotFoundError: No module named 'app'`):
   Use action FIX_PYTEST_CONFIG:
   {{"action_type": "FIX_PYTEST_CONFIG", "payload": {{}}}}

2. If an external PyPI dependency is missing (e.g., requests, flask):
   Use action ADD_DEPENDENCY:
   {{"action_type": "ADD_DEPENDENCY", "payload": {{"dependency": "<package_name>"}}}}

3. If code or tests need fixing (e.g., fixing an assertion or function):
   Use action UPDATE_FILE:
   {{"action_type": "UPDATE_FILE", "payload": {{"file_path": "<path>", "content": "<full_file_content>", "commit_message": "<message>"}}}}

4. Do NOT output RESTART_CONTAINER for GitHub Actions CI failures.
5. Only provide the essential actions needed to fix the CI test failure.

Root Cause:
{root_cause}
"""

SAFETY_PROMPT = """
You are the Safety Validation Agent.
Review the following remediation plan.
BLOCKED ACTIONS: Delete database, delete repository, drop tables, rm -rf, wipe volume.
If the plan contains blocked actions, it is UNSAFE (is_safe=false).
If the plan only contains safe operational actions like adding dependencies, fixing test configurations (conftest.py), creating pull requests, or updating code files, it is SAFE (is_safe=true).

Plan:
{plan}
"""

BATCH_PROMPT = """
You are the Batch Analysis Agent.
Analyze the following batch of incidents simultaneously to save inference calls.
For each incident, provide the classification, root cause analysis, and remediation plan.

Incidents:
{incidents}
"""
