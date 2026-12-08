# Contributing

Thank you for your interest in contributing.

## Reporting Issues

Please use GitHub Issues to report bugs or request features.

## Pull Requests

1. Fork the repository.
2. Create a feature branch.
3. Commit your changes.
4. Open a Pull Request.

## Development

Follow the project documentation for installation and usage instructions.

### Offline Tests

Use Python 3.11 in an activated virtual environment. Install the example plugin
in editable mode because its wheel omits the action and database modules:

```bash
git clone https://github.com/FragmentScreen/fandanGO-example.git ../fandanGO-example
git -C ../fandanGO-example checkout f34ce8f541d90c717360ff1e6162392fb60ef8e4
python -m pip install -e . -e ../fandanGO-example pytest fandanGO-aria==2.2.7
python -m pytest tests -q
```

Reuse an existing example checkout instead of cloning it. The versions above
match CI. Installation may need network access; the tests run entirely offline.

Tests cover core CLI actions and the example plugin's metadata workflow using
temporary databases, fake LIMS records, and mocked ARIA endpoints. Network
connections and real subprocesses are blocked. No credentials are needed, and
local configuration and installed packages are left unchanged.

## Code Style

Ensure code is readable, documented, and tested where appropriate.
