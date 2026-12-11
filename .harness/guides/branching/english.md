# Development branching guide

This guide defines how branches are organised, how changes are integrated, how versions are managed, and how commit and PR messages are written.

> [Spanish version](spanish.md)

## 1. Overview

| Branch | Type | Created from | Merged into | Environment | Lifetime |
|---|---|---|---|---|---|
| `main` | Permanent | — | — | Production | Permanent |
| `develop` | Permanent | — | `main` (via `release/*`) | Development | Permanent |
| `feature/*` | Temporary | `develop` | `develop` | — | Short |
| `bug/*` | Temporary | `develop` | `develop` | — | Short |
| `chore/*` | Temporary | `develop` | `develop` | — | Short |
| `release/*` | Temporary | `develop` | `main` **and** `develop` | — | Short |
| `hotfix/*` | Temporary | `main` | `main` **and** `develop` | — | Very short |

Golden rules:

1. `main` **always** reflects what is deployed in production.
2. `develop` **always** reflects what is deployed in the development environment.
3. `main` only accepts changes from a `release/*` branch (created from `develop`) or from a `hotfix/*` branch. `develop` is never merged directly into `main`.
4. Nobody commits directly to `main` or `develop`: everything comes in through a merge (or a PR when a remote is available).
5. **Before every merge into `develop` or `main`, the branch being merged must be synchronised with the current state of the target branch** (see [section 5.4](#54-pre-merge-synchronisation)).
6. Every temporary branch is **deleted** as soon as it has been merged.
7. Every merge into `main` produces a tag `v<major>.<minor>.<revision>`.
8. Commits and PRs follow *Conventional Commits*.
9. By convention, **everything written to the repository and the remote is in English**: branch names, commit messages, PR titles and descriptions, tag messages, etc. (see [section 6.1](#61-language)).

## 2. Flow diagram

```mermaid
gitGraph
    commit id: "init" tag: "v1.0.0"
    branch develop
    checkout develop
    commit id: "chore: setup"
    branch feature/login
    checkout feature/login
    commit id: "feat: login"
    commit id: "test: login"
    checkout develop
    merge feature/login
    branch bug/validation
    checkout bug/validation
    commit id: "fix: validation"
    checkout develop
    merge bug/validation
    branch release/1-1-0
    checkout release/1-1-0
    commit id: "docs: changelog v1.1.0"
    checkout main
    merge release/1-1-0 tag: "v1.1.0"
    checkout develop
    merge release/1-1-0
    checkout main
    branch hotfix/payment
    checkout hotfix/payment
    commit id: "fix: payment"
    commit id: "docs: changelog v1.1.1"
    checkout main
    merge hotfix/payment tag: "v1.1.1"
    checkout develop
    merge hotfix/payment
```

## 3. Permanent branches

### `main`
- Holds the code running in production.
- Only receives merges from `release/*` or `hotfix/*`. Never directly from `develop`.
- Every merge is tagged (see [section 7](#7-versioning-and-tags)).
- It is recommended to protect it on the remote: no direct pushes, PR required, and PR source restricted to `release/*` or `hotfix/*`.

### `develop`
- Holds the code deployed in the development environment.
- Receives merges from `feature/*`, `bug/*`, `chore/*`, `release/*` and `hotfix/*`.
- It must always be in a deployable state: code that breaks the build or the tests is not merged.
- It is also recommended to protect it: no direct pushes and PR required.

## 4. Temporary branches

### Naming

```
<type>/<description-in-kebab-case>
<type>/<ticket>-<description-in-kebab-case>   # if a task tracker is used
```

The description is written **in English** (see [section 6.1](#61-language)). Examples: `feature/login-with-oauth`, `bug/PROJ-123-email-validation-error`, `chore/update-dependencies`, `release/1-2-0`, `hotfix/payment-failure`.

In `release/*` branches the description is the version to be published, with hyphens instead of dots (`release/1-2-0` for `v1.2.0`), because branch names only allow lowercase ASCII, digits and hyphens.

### Types

| Branch | Purpose | Created from | Merged into | Usual commit type |
|---|---|---|---|---|
| `feature/*` | New functionality | `develop` | `develop` | `feat` |
| `bug/*` | Fix for bugs found in development | `develop` | `develop` | `fix` |
| `chore/*` | Maintenance: dependencies, configuration, refactors, documentation, CI… | `develop` | `develop` | `chore`, `refactor`, `docs`, `build`, `ci`… |
| `release/*` | Preparing a version for production: version bump, changelog and documentation | `develop` | `main` and `develop` | `docs`, `chore` |
| `hotfix/*` | Urgent fix for a production bug | `main` | `main` and `develop` | `fix` |

Recommendations:

- Keep branches small and short-lived: the longer they live, the harder they are to merge.
- One branch, one purpose.
- While a branch is open, regularly bring in changes from its base branch (`git merge develop`) to resolve conflicts early. In `release/*` and `hotfix/*`, `develop` is not brought in until after they have been merged into `main` (see [section 5.4](#54-pre-merge-synchronisation)).
- Synchronising the branch with its target right before the merge is **mandatory** (see [section 5.4](#54-pre-merge-synchronisation)).

## 5. Workflow

### 5.1 `feature`, `bug` and `chore` (into `develop`)

```bash
# 1. Create the branch from an up-to-date develop
git switch develop
git pull                                  # only if there is a remote
git switch -c feature/login-with-oauth

# 2. Work and commit (Conventional Commits)
git commit -m "feat(auth): add OAuth login"

# 3. Synchronise with develop (MANDATORY before the merge, see 5.4)
git fetch                                 # only if there is a remote
git merge develop                         # (with a remote: git merge origin/develop)
#     Resolve conflicts, run the tests and check that everything still works

# 4a. With a remote: push and open a PR into develop
git push -u origin feature/login-with-oauth
#     (PR title in Conventional Commit format)

# 4b. Without a remote: local merge
git switch develop
git merge --no-ff feature/login-with-oauth

# 5. Delete the temporary branch
git branch -d feature/login-with-oauth
git push origin --delete feature/login-with-oauth   # only if there is a remote
```

> `--no-ff` is recommended so that a merge commit is always kept and the history shows which changes belonged to each branch. With a remote, configure the PR to use "Create a merge commit" and enable automatic branch deletion on merge.

### 5.2 `release` (from `develop` to `main`)

`develop` is not merged directly into `main`: the move to production is always done through a temporary `release/*` branch, created from `develop`. On this branch the version, the changelog, the documentation, etc. are updated.

Only done when `develop` has been validated and is ready for production. The release branch contains what was in `develop` when it was created: anything merged into `develop` afterwards will go into the next release.

```bash
# 1. Create the release branch from an up-to-date develop
git switch develop
git pull                                  # only if there is a remote
git switch -c release/1-2-0               # version v1.2.0 (see section 7)

# 2. Update the version, changelog, documentation, etc.
git commit -m "docs(changelog): add v1.2.0 entry"

# 3. Synchronise with main (MANDATORY before the merge, see 5.4)
git fetch                                 # only if there is a remote
git merge main                            # (with a remote: git merge origin/main)
#     Normally answers "Already up to date": earlier hotfixes and releases are already in develop.

# 4a. With a remote: push and open a PR release/1-2-0 → main
git push -u origin release/1-2-0
#     (PR title: chore(release): v1.2.0)

# 4b. Without a remote: local merge
git switch main
git merge --no-ff release/1-2-0 -m "chore(release): v1.2.0"

# 5. Tag the merge on main
git tag -a v1.2.0 -m "Release v1.2.0"

# 6. Synchronise with develop, AFTER merging into main (see 5.4)
git switch release/1-2-0
git merge develop                         # (with a remote: git merge origin/develop)
#     Resolve conflicts here and validate

# 7. Also merge into develop
git switch develop
git merge --no-ff release/1-2-0

# 8. Delete the temporary branch
git branch -d release/1-2-0

# 9. Publish (only if there is a remote)
git push origin main develop --follow-tags
git push origin --delete release/1-2-0
```

With a remote, **two PRs** are opened from `release/*`: one into `main` and one into `develop`. The branch is only deleted once both have been merged.

> ⚠️ **Order matters:** just as with a hotfix, `develop` may have received unreleased work after the release branch was created. That is why the branch is synchronised with `main` **before** being merged into `main`, and with `develop` **only afterwards**; doing it the other way round would carry that work into production inside the release.

`develop` is **not deleted** (it is permanent).

### 5.3 `hotfix` (into `main` and `develop`)

```bash
# 1. Create the branch from main
git switch main
git pull                                  # only if there is a remote
git switch -c hotfix/payment-failure

# 2. Fix and commit
git commit -m "fix(payments): prevent duplicate charge"

# 3. Update the version, changelog, documentation, etc. on the branch itself
git commit -m "docs(changelog): add v1.2.1 entry"

# 4. Synchronise with main (MANDATORY before the merge, see 5.4)
git fetch                                 # only if there is a remote
git merge main                            # (with a remote: git merge origin/main)

# 5. Merge into main and tag (bumps the revision)
git switch main
git merge --no-ff hotfix/payment-failure
git tag -a v1.2.1 -m "Hotfix v1.2.1"

# 6. Synchronise with develop, AFTER merging into main (see 5.4)
git switch hotfix/payment-failure
git merge develop                         # (with a remote: git merge origin/develop)
#     Resolve conflicts here and validate

# 7. Also merge into develop
git switch develop
git merge --no-ff hotfix/payment-failure

# 8. Delete the temporary branch
git branch -d hotfix/payment-failure

# 9. Publish (only if there is a remote)
git push origin main develop --follow-tags
git push origin --delete hotfix/payment-failure
```

With a remote, **two PRs** are opened from `hotfix/*`: one into `main` and one into `develop`. The branch is only deleted once both have been merged.

> ⚠️ **Order matters:** `develop` contains unreleased work. That is why the hotfix is synchronised with `main` **before** being merged into `main`, and with `develop` **only afterwards**; doing it the other way round would carry unreleased `develop` code into production inside the hotfix. With a remote, the second PR (into `develop`) is prepared once the first one has been merged.

### 5.4 Pre-merge synchronisation

**Before every merge into `develop` or `main`, the branch being merged must contain everything that already exists in the target branch.** This way conflicts are resolved and validated on the working branch, not on a permanent branch, and code is never merged after being tested against an outdated base.

| Merge | What is synchronised | How |
|---|---|---|
| `feature/*`, `bug/*`, `chore/*` → `develop` | The temporary branch with `develop` | `git merge develop` on the temporary branch |
| `release/*` → `main` | The release branch with `main` | `git merge main` on the release branch (normally a no-op, since earlier hotfixes and releases are already in `develop`) |
| `release/*` → `develop` | The release branch with `develop`, **after** merging it into `main` | `git merge develop` on the release branch |
| `hotfix/*` → `main` | The hotfix with `main` | `git merge main` on the hotfix |
| `hotfix/*` → `develop` | The hotfix with `develop`, **after** merging it into `main` | `git merge develop` on the hotfix |

Procedure:

1. Update references: `git fetch` (with a remote, synchronise against `origin/<branch>`).
2. Bring the target branch into the working branch with `git merge <target>`.
3. Resolve any conflicts and complete the merge.
4. Rebuild and run the tests again.
5. Only then perform the merge (or request/accept the PR).

How to check that the branch is synchronised (it must return no commits):

```bash
git log <working-branch>..<target> --oneline    # e.g. git log HEAD..origin/develop --oneline
```

If the target branch receives new commits while the PR is open, the branch must be **synchronised again** before merging.

With a remote, this rule is enforced in the protection settings of `main` and `develop` by enabling *"Require branches to be up to date before merging"* (or equivalent) together with required PRs and passing checks.

## 6. Conventional Commits

### Format

```
<type>[(optional scope)][!]: <description>

[optional body]

[optional footer(s)]
```

- Description **in English**, in the imperative mood (*add*, *fix*, *remove*…), lowercase, no trailing period, ~72 characters at most.
- A breaking change is marked with `!` after the type/scope and/or with the footer `BREAKING CHANGE: <explanation>`.
- Task references go in the footer: `Refs: PROJ-123`, `Closes #45`.

### Allowed types

| Type | Purpose | Version impact |
|---|---|---|
| `feat` | New functionality | minor |
| `fix` | Bug fix | revision (patch) |
| `perf` | Performance improvement | revision (patch) |
| `refactor` | Code change that does not alter behaviour | — |
| `docs` | Documentation | — |
| `style` | Formatting (whitespace, commas…), no logic changes | — |
| `test` | Add or fix tests | — |
| `build` | Build system or dependencies | — |
| `ci` | Continuous integration configuration | — |
| `chore` | Other maintenance tasks | — |
| `revert` | Reverts a previous commit | depends on the case |

Any type with `!` or `BREAKING CHANGE` implies a **major** bump.

### Examples

```
feat(auth): add OAuth login
fix(payments): prevent duplicate charge on retry
chore: update development dependencies
refactor(api)!: rename /users endpoint to /accounts

BREAKING CHANGE: the /users endpoint no longer exists, use /accounts.
```

### Pull Requests (if there is a remote)

- **Title**: in English and in Conventional Commit format (`feat(auth): add OAuth login`). It becomes the merge commit message.
- **Description**: in English; what changes and why, how to test it, and task references.
- PRs from a `release/*` branch (into `main` and into `develop`) use `chore(release): v<x.y.z>`; hotfix PRs use `fix(<scope>): <description>`.

### 6.1 Language

By convention, all text that becomes part of the repository history or the remote is written **in English**:

| Element | Example |
|---|---|
| Branch names | `feature/login-with-oauth` |
| Commit messages (description, body and footer) | `feat(auth): add OAuth login` |
| Commit scopes | `fix(payments): …` |
| PR titles and descriptions | `fix(payments): prevent duplicate charge` |
| Merge messages | `chore(release): v1.2.0` |
| Tag messages | `Release v1.2.0` |
| PR review comments | *Please add a test for the retry case* |

Notes:

- Conventional Commits **types** (`feat`, `fix`…) and keywords (`BREAKING CHANGE`, `Refs`, `Closes`) are already English and are not translated.
- Branch names use only lowercase ASCII characters, digits and hyphens: no accents, `ñ` or spaces.

### 6.2 Authorship and git identity

**Authorship and attribution**

- All authorship and attribution is given to the **identified user**, the person responsible for the change: author and committer of the commits, author of annotated tags and author of pull requests.
- **Nothing is attributed to AI agents** (assistants, code-generation bots, etc.): neither as author or committer, nor as co-author (`Co-Authored-By:`), nor through footers or signatures such as "Generated with…" in commit messages, PR descriptions or tag messages.
- An AI agent may prepare the changes, but the commits are made with the user's identity, and the user is the one who answers for them.

**Local git identity**

- The identity (`user.name` and `user.email`) is configured **at the local level of the workspace** (the repository), never at the global level. The **global identity** (`~/.gitconfig`) and the system one **are not used**, even if they exist.
- Before the first commit, it is checked that the identity comes from the local configuration and, if it is not defined, it is configured with the user's details (they are asked for if not known; they are not invented or taken from the global configuration).
- The global git configuration is not modified.

```bash
git config --local user.name "<name>"
git config --local user.email "<email>"

git config --show-origin --get user.name     # the origin must be the repository's .git/config
git config --show-origin --get user.email    # the origin must be the repository's .git/config
```

## 7. Versioning and tags

[SemVer](https://semver.org/) is followed: `v<major>.<minor>.<revision>`.

| Component | When it is bumped | Example |
|---|---|---|
| `major` | Changes incompatible with previous versions (`!` / `BREAKING CHANGE`) | `v1.4.2` → `v2.0.0` |
| `minor` | New backwards-compatible functionality (`feat`) | `v1.4.2` → `v1.5.0` |
| `revision` | Backwards-compatible fixes (`fix`, `perf`) and hotfixes | `v1.4.2` → `v1.4.3` |

Rules:

- **One tag is created for every merge into `main`**, on the merge commit.
- In a release (`release/*`), the **highest** bump among the commits included since the last tag is applied. If there are only `chore`, `docs`, `refactor`, etc., the revision is bumped.
- The version is decided when the `release/*` or `hotfix/*` branch is created and is reflected in it (changelog, documentation and the project's version files) **before** the merge into `main`.
- Bumping `major` resets `minor` and `revision` to 0; bumping `minor` resets `revision` to 0.
- A hotfix always bumps the **revision**, unless the fix breaks compatibility (very exceptional).
- Tags are **annotated** (`git tag -a`) and are **never moved or rewritten** once published.
- Show the latest version: `git describe --tags --abbrev=0`.

## 8. Branch deletion

After merging a temporary branch:

```bash
git branch -d <branch>                    # local (fails if not merged: this is a safeguard)
git push origin --delete <branch>         # remote
git fetch --prune                         # clean up stale remote references
```

`git branch -D` is not used unless the work is being discarded deliberately.

## 9. Summary of restrictions

| Action | Allowed |
|---|---|
| Commit directly to `main` or `develop` | ❌ |
| Merge into `main` from `release/*` | ✅ |
| Merge into `main` from `hotfix/*` | ✅ |
| Merge into `main` directly from `develop` | ❌ |
| Merge into `main` from `feature/*`, `bug/*`, `chore/*` | ❌ |
| Merge into `develop` from `feature/*`, `bug/*`, `chore/*`, `release/*`, `hotfix/*` | ✅ |
| Create `feature/*`, `bug/*`, `chore/*`, `release/*` from `main` | ❌ (always from `develop`) |
| Create `hotfix/*` from `develop` | ❌ (always from `main`) |
| Merge into `develop` or `main` without first synchronising the branch with the target | ❌ |
| Keep a temporary branch after its merge | ❌ |
| Merge into `main` without a tag | ❌ |
| Merge into `main` without first updating the version, changelog and documentation on the `release/*` or `hotfix/*` branch | ❌ |
| Commit or PR title outside Conventional Commits | ❌ |
| Branch names, commits, PRs or tags in a language other than English | ❌ |
| Attributing commits, PRs or tags to AI agents (author, co-author or signatures) | ❌ |
| Using the global git identity instead of a local identity of the repository | ❌ |

## 10. Quick checklist

**Before merging a temporary branch**
- [ ] It starts from the right branch (`develop`, or `main` for a hotfix).
- [ ] It is synchronised with the target branch (`develop` or `main`) immediately before the merge: `git log HEAD..<target>` returns no commits.
- [ ] Conflicts were resolved on the working branch and, after synchronising, it builds and tests pass.
- [ ] Release and hotfix: synchronised with `main` before merging into `main`, and with `develop` only afterwards.
- [ ] Commits follow Conventional Commits.
- [ ] Branch name, commits and PR (title and description) are written in English.
- [ ] Commits are attributed to the identified user, with no AI agents as author, co-author or in signatures.
- [ ] The git identity is local to the repository (`git config --show-origin` points to `.git/config`).

**When merging into `main`**
- [ ] The source is `release/*` or `hotfix/*`.
- [ ] `main` has no change missing from the source (`git log <source>..main` is empty).
- [ ] The next version has been calculated according to SemVer.
- [ ] The version, changelog and documentation are updated on the `release/*` or `hotfix/*` branch itself.
- [ ] The tag `v<major>.<minor>.<revision>` has been created.
- [ ] The `release/*` or `hotfix/*` branch has also been merged into `develop`.

**Afterwards**
- [ ] The temporary branch is deleted (local and remote).
