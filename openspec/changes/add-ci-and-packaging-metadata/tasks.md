## 1. CI
- [ ] 1.1 Add `.github/workflows/ci.yml` with the `verify` and `secrets` jobs
- [ ] 1.2 Add `.pre-commit-config.yaml` with the gitleaks hook

## 2. Packaging
- [ ] 2.1 Add `nexora/py.typed` and declare it as package data
- [ ] 2.2 Complete the `[project]` metadata and bound the setuptools requirement
- [ ] 2.3 Expose `nexora.__version__`

## 3. Tests
- [ ] 3.1 Test the `py.typed` marker and `__version__`
- [ ] 3.2 Build the wheel and check that it contains `py.typed`

## 4. Documentation
- [ ] 4.1 Document the CI pipeline and add the changelog entry in `docs/project.en.md` and `docs/project.es.md`
