# Contributing

1. Fork, then run `pip install -e ".[dev]"`.
2. Add a test for any new behaviour. `pytest -q` and `ruff check src tests examples` must pass.
3. New checks must come with a test that shows they **catch** a problem (a control test with a known error, or a deliberately broken strategy), and a test that shows they stay quiet on clean input.
4. Never add code copied from GPL or LGPL projects. Ideas are welcome; code must be original or carry a compatible licence.
5. Use only synthetic or freely licensed market data in tests and examples.
