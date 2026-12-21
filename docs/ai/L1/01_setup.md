# Setup and tests

Use a supported interpreter from `pyproject.toml` and Poetry.
```sh
poetry install
poetry run pytest tests/custom/test_v3_preview.py tests/custom/test_session_retrieval.py
poetry run pytest
poetry run mypy .
```
Check `agora_agent.__file__` when reusing an environment. An installed package may share the same version string as the release branch. Use `PYTHONPATH=src` to test the checkout.
