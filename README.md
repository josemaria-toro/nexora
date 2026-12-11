# nexora

`nexora` is a Python development framework and a core piece of the agentic development platform **agentix**. It provides a set of components that standardize and speed up the development of new Python-based products.

## Getting started

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

## Documentation

- [English version](docs/project.en.md)
- [Spanish version](docs/project.es.md)

## Branches

| Branch | Purpose |
|---|---|
| `develop` | Default branch. Development: it holds the latest integrated changes and is where new work starts and is merged. |
| `main` | Production: it holds the published releases, each one tagged `v<major>.<minor>.<revision>`. It only receives `release/*` and `hotfix/*` branches. |

Work is done in short-lived branches (`feature/*`, `bug/*`, `chore/*`) created from `develop`; urgent production fixes use `hotfix/*`, created from `main`. See the [branching guide](.harness/guides/branching/english.md).

## Contributing

The project is developed with [OpenSpec](https://github.com/Fission-AI/OpenSpec) following the guides in [`.harness/guides/`](.harness/guides/); see [`CLAUDE.md`](CLAUDE.md). Issues are created with the forms in [`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/). To report a security vulnerability, see [`SECURITY.md`](SECURITY.md).

## License

See [`LICENSE`](LICENSE).
