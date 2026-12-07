# Contributing to Sakura Bonsai

Thank you for helping grow **Sakura Bonsai**! Contributions — bug fixes, seasonal details, art packs, documentation improvements, and C++ engine optimizations — are warmly welcome.

## Local Development Setup

### Python Renderer & CLI

Requires **Python 3.8+** (`3.11` recommended):

```bash
git clone https://github.com/GitOmii404/sakura-bonsai.git
cd sakura-bonsai
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
pip install pytest
```

Run the unit test suite:

```bash
pytest tests/ -v
```

Test rendering locally without hitting the GitHub API:

```bash
sakura-bonsai render --user demo --contrib 900 --streak 45 --frames 64 --fps 10 --output test.gif
```

### Native C++17 Engine

Requires **CMake 3.15+** and a C++17 compiler:

```bash
cmake -B build -S cpp
cmake --build build --config Release
```

### Interactive Web Demo

```bash
python -m http.server 3000 --directory demo
```

Open `http://localhost:3000/` to test visual timing and seasonal transitions interactively.

## Pull Request Guidelines

1. Fork the repository and create a topic branch from `main`.
2. Keep changes focused and add/update tests in `tests/` for rendering or collector logic changes.
3. Ensure `pytest tests/ -v` passes before opening a pull request.
4. Keep documentation (`README.md`, `docs/getting-started.md`, `CHANGELOG.md`) in sync when changing CLI flags, `action.yml` inputs, or seasonal behavior.

## License

By contributing, you agree that your contributions will be licensed under the [GPL-3.0 License](LICENSE).
