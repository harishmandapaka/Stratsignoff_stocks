## Change

<!-- What does this pull request change? Why? -->

## Checklist

- [ ] Each new behaviour has a test. The test fails without the change.
- [ ] Each new check has two tests. One test shows that the check finds an error. The other test shows that it gives no failure on correct input.
- [ ] `pytest -q` and `ruff check src tests examples` pass on my computer.
- [ ] The README and `CHANGELOG.md` show each change that users can see.
- [ ] This pull request has no market data of real stocks and no files from `stock_tests/`.
- [ ] The contract test of the private stock tests passes. If I changed an item of `tests/stock_test_contract.json`, I changed the stock tests too and wrote the contract again.

The check `CI passed` must be green before this pull request can merge into `main`.
