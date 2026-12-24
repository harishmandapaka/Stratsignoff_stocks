"""Tests of the CI workflow: the check "CI passed" that the rule for main requires.

The rule for main lets a pull request merge only when the job "CI passed" is green. These tests make
sure that the job exists, that it waits for all the other jobs, that it runs also when one of them fails,
and that it passes only when each of them passes.
"""
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WORKFLOW = os.path.join(HERE, "..", ".github", "workflows", "ci.yml")
TEMPLATE = os.path.join(HERE, "..", ".github", "pull_request_template.md")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def jobs(text):
    """Map each job id to its block of text (the lines under `jobs:` with two spaces of indent)."""
    body = text.split("\njobs:\n", 1)[1]
    out, name = {}, None
    for line in body.splitlines():
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if m:
            name = m.group(1)
            out[name] = []
        elif name:
            out[name].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


class TestCiWorkflow(unittest.TestCase):
    def setUp(self):
        self.text = read(WORKFLOW)
        self.jobs = jobs(self.text)

    def test_runs_on_pull_requests_and_on_pushes_to_main(self):
        self.assertIn("\n  pull_request:", self.text)
        self.assertRegex(self.text, r"\n  push:\n    branches: \[main\]")

    def test_gate_job_has_the_required_name(self):
        self.assertIn("ci-passed", self.jobs)
        self.assertIn("name: CI passed", self.jobs["ci-passed"])

    def test_gate_job_waits_for_every_other_job(self):
        gate = self.jobs["ci-passed"]
        needs = re.search(r"needs: \[([^\]]*)\]", gate)
        self.assertIsNotNone(needs)
        waited = {n.strip() for n in needs.group(1).split(",")}
        self.assertEqual(waited, set(self.jobs) - {"ci-passed"})

    def test_gate_job_runs_also_when_a_job_fails(self):
        self.assertIn("if: always()", self.jobs["ci-passed"])

    def test_gate_job_passes_only_when_each_job_passes(self):
        gate = self.jobs["ci-passed"]
        for job in set(self.jobs) - {"ci-passed"}:
            self.assertIn(f'test "${{{{ needs.{job}.result }}}}" = "success"', gate)

    def test_pull_request_template_names_the_required_check(self):
        self.assertIn("`CI passed` must be green", read(TEMPLATE))


if __name__ == "__main__":
    unittest.main()
