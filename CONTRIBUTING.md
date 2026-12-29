# Contributing

## How a change gets into `main`

A change can go into `main` only through a pull request. A rule of the repository blocks direct pushes, force pushes and the deletion of `main`. The rule applies also to the maintainers.

1. Make a branch or a fork. Make the change and add its tests.
2. Open a pull request into `main`. Complete the checklist of the pull request.
3. GitHub Actions runs the CI workflow on the pull request: `ruff check src tests examples`, `pytest -q` on Python 3.10, 3.11, 3.12 and 3.13, and a sign-off of the example strategy.
4. The last job, `CI passed`, is green only when all the other jobs pass. The pull request can merge only when `CI passed` is green.
5. If `main` has new commits, select `Update branch`. The tests then run again on the updated branch.
6. Merge the pull request. Or select `Enable auto-merge`: GitHub merges the pull request when `CI passed` is green.

## Rules for each change

1. Fork, then run `pip install -e ".[dev]"`.
2. Add a test for any new behaviour. `pytest -q` and `ruff check src tests examples` must pass.
3. New checks must come with a test that shows they **catch** a problem (a control test with a known error, or a deliberately broken strategy), and a test that shows they stay quiet on clean input.
4. Never add code copied from GPL or LGPL projects. Ideas are welcome; code must be original or carry a compatible licence.
5. Use only synthetic or freely licensed market data in tests and examples.
6. Do not break the private stock tests. The unit test `tests/test_stock_test_contract.py` checks that the package keeps each name, argument, option, attribute, field and text that they use (the list is `tests/stock_test_contract.json`). If you must change such an item, change the stock tests too, run `python stock_tests/make_contract.py`, and commit the new contract in the same pull request (README section 7.21).
7. Maintainers: before a release, also run the stock tests on real data. They are in a separate private repository, cloned into the folder `stock_tests/` (README section 7.21). Never commit the folder `stock_tests/` to this repository.
