"""Temporary check of the rule for main: this test fails on purpose.

The pull request that adds this file must not be able to merge. Close it without merging.
"""


def test_rule_for_main_blocks_a_failing_test():
    assert 1 + 1 == 3, "fails on purpose: the rule for main must block this pull request"
