# OpenSpec development guide

This guide defines how [OpenSpec](https://github.com/Fission-AI/OpenSpec) is used to specify, design, implement and archive the changes of an application: workflow phases, the user's approval, limits on specifications, management of open questions and debt (tracked as tickets), and git integration.

> [Spanish version](spanish.md)

## 1. Summary

Using **OpenSpec** (spec-driven development) is **recommended** for application development. When it is used, every change follows the workflow and rules of this guide.

Assumed conventions (this guide does not depend on any other, but takes them for granted):

- The repository has a `main` branch (production) and a `develop` branch (development). Changes are developed in temporary branches with the prefix `feature/`, `bug/` or `chore/` (created from `develop` and merged into `develop`) or `hotfix/` (created from `main` and merged into `main` and `develop`).
- Branch names, commits and PRs are written **in English**; commit messages follow **Conventional Commits**.
- Before a branch is merged into its target, it is **synchronised** with it.
- If a remote exists, integration is done through a pull request (PR); otherwise, with a local merge.

### Terminology

| Term | In this guide |
|---|---|
| **Specification** (*change*) | A proposed change in `openspec/changes/<change-name>/`: it contains `proposal.md`, `design.md`, `tasks.md` and the delta files. It is the unit of work of the workflow. |
| **Delta** | Each operation on a requirement within the `specs/<capability>/spec.md` files of a specification: a requirement that is **added** (`ADDED`), **modified** (`MODIFIED`), **removed** (`REMOVED`) or **renamed** (`RENAMED`). |
| **Current specification** (*spec*) | The current behaviour of the system, in `openspec/specs/<capability>/spec.md`. When a specification is archived, its deltas are merged here. |
| **Open question** | An unresolved doubt about requirements, scope or design, recorded in the `Open Questions` section of `design.md`. |
| **Technical / functional debt** | Deferred work or decisions, recorded as a **ticket** in the project's issue tracker (type *Debt*, label `debt`). It is never recorded in files of the repository. |

### Workflow phases

| # | Phase | Goal | Result |
|---|---|---|---|
| 1 | **Explore** | Understand the problem, the context and the options; settle the requirements by talking with the user | Agreed scope (no files) |
| 2 | **Design** | Draw up the specification: proposal, design, tasks and deltas | Specification accepted by the user |
| 3 | **Implement** | Carry out the tasks of the specification | Implementation accepted by the user |
| 4 | **Archive** | Merge the deltas into the current specifications and close the change | Specification archived and ready to be merged |

Golden rules:

1. There can be only **one open specification** at a time in the project.
2. A specification **cannot have more than 10 deltas**; if OpenSpec generates more, the user is warned and the user decides (section 4).
3. **Moving from one phase to the next** requires the **user's approval**.
4. **It is not possible to move on to implement or to archive with open questions**: they are resolved or moved to technical or functional debt (a ticket), which does not block the phase change.
5. At the start, the **user is asked which language** they want to be answered in (English or Spanish); specifications and designs are always written **in English**.
6. In **every exploration**, the **user is offered** the chance to explore a debt ticket or a new topic.
7. Each specification is worked on in **its own branch**, created when the exploration phase ends.
8. There are **three commits** per specification: when the proposal is accepted, when the implementation is accepted and when it is archived.
9. After archiving, the **user is asked** to merge the branch (PR if a remote exists); it is not merged on its own initiative.

```mermaid
stateDiagram-v2
    state "Explore" as Explore
    state "Design" as Design
    state "Implement" as Implement
    state "Archive" as Archive
    [*] --> Explore: language agreed
    Explore --> Design: approval and branch created
    Design --> Implement: approval, no open questions and commit 1
    Implement --> Archive: approval, no open questions and commit 2
    Implement --> Design: design changes
    Archive --> [*]: commit 3 and merge requested from the user
```

## 2. Installation and structure

- **OpenSpec 2.x** is used. Installing with npm requires Node.js 22.20 or later (`npm install -g @fission-ai/openspec@latest`); there is also a standalone installer that does not require Node.js.
- The project is initialised **once** with the Claude Code integration:

```bash
openspec init --tools claude
```

- `openspec init` creates `openspec/` and the OpenSpec *skills* for Claude Code (`.claude/skills/`). Both `openspec/` and the skills are **version-controlled**, so that the whole team works the same way.
- After updating OpenSpec, run `openspec update` and review the changes in the repository.

Structure of `openspec/`:

```
openspec/
├── config.yaml                       # OpenSpec configuration (spec-driven schema)
├── specs/                            # current specifications (source of truth)
│   └── <capability>/
│       └── spec.md
└── changes/                          # open specifications (at most one)
    ├── <change-name>/
    │   ├── proposal.md               # why and what changes
    │   ├── design.md                 # decisions, risks and open questions
    │   ├── tasks.md                  # implementation tasks
    │   └── specs/
    │       └── <capability>/
    │           └── spec.md           # deltas (ADDED / MODIFIED / REMOVED / RENAMED)
    └── archive/                      # archived specifications
        └── <YYYY-MM-DD>-<change-name>/
```

## 3. Workflow

The phases rely on the OpenSpec *skills* for Claude Code:

| Phase | OpenSpec skill | Main checks |
|---|---|---|
| Explore | `openspec-explore` | There is no open specification; topic chosen by the user (open debt ticket or new) |
| Design | `openspec-propose` (and `openspec-update-change` to revise it) | `openspec validate <change-name> --strict`, limit of 10 deltas |
| Implement | `openspec-apply-change` | Tasks completed and project verifications |
| Archive | `openspec-archive-change` | `openspec validate <change-name> --strict`, no open questions |

### 3.1 Start: language

Before starting the exploration, the **user is asked which language they want to be answered in**: English or Spanish. The whole conversation is held in that language. The artefacts (proposal, design, tasks, deltas, debt tickets, branches, commits and PRs) are written in **English**, whatever the language of the conversation.

### 3.2 Phase 1: explore

- Check that **there is no open specification** (`openspec list --changes` shows none). If there is one, it is closed first (section 4).
- **In every exploration**, before starting, the **user is asked** which topic they want to explore. The open debt tickets (label `debt`, for example `gh issue list --label debt --state open`) are presented (number, kind and title) and the user is offered the choice of one of them or of exploring **a new topic**. If there are no open debt tickets, the user is only asked about the new topic.
- Talk with the user to settle the requirements: goal, scope, users, integrations, constraints and alternatives. Analyse the code and the current specifications (`openspec/specs/`) and clarify ambiguities instead of assuming them.
- This phase **does not create or modify any project files**: pending questions and ideas are kept in the conversation until the branch exists.
- Open questions **do not block** the move to the design phase.

**Move to design** — with the **user's approval**, the exploration is considered finished and then:

1. The name of the specification (`<change-name>`, section 7) is agreed.
2. The base branch is synchronised and the specification's **branch is created** (section 7).
3. What was left pending from the exploration is recorded in the new branch (open questions in `design.md` and, if any, the debt tickets created, section 5).

### 3.3 Phase 2: design

- With `openspec-propose`, `openspec/changes/<change-name>/` is created with the proposal (`proposal.md`), the design (`design.md`), the tasks (`tasks.md`) and the **deltas** of the affected specifications. **No code is written** in this phase.
- The specification is checked:
  - `openspec validate <change-name> --strict` must pass without errors.
  - **Number of deltas**: they are counted with `openspec show <change-name> --deltas-only` (section 4). If there are more than 10, work stops and the user is warned.
- The specification is reviewed with the user; the changes they ask for are applied with `openspec-update-change` and it is validated again.
- Doubts that arise are noted in the `Open Questions` section of `design.md` (section 5).

**Move to implement** — the following is required:

1. The specification is **valid** and meets the delta limit (or the user has decided how to proceed).
2. **No open questions** (all resolved or moved to debt, section 5).
3. The **user's approval** of the proposal.

Once the proposal is accepted, **commit 1** is made (section 7) and the work moves on to implement.

### 3.4 Phase 3: implement

- With `openspec-apply-change`, the tasks in `tasks.md` are implemented in the defined order, ticking each one (`- [x]`) when it is finished. The code follows the project's development guides and the corresponding tests are written.
- If **the design changes** during the implementation (a new or different requirement, a decision that does not hold up), the work goes back to the design phase: the specification is updated, validated, the delta limit is checked again and the user's **new approval** is requested before continuing.
- New doubts are noted in `Open Questions` (section 5).
- When finished, the **project verifications** are run (formatting, lint, typing, tests and build) and it is checked that all tasks are completed. Tests are run **on Docker containers**, following the project's development guide.

**Move to archive** — the following is required:

1. All tasks completed and the project verifications passed.
2. **No open questions** (all resolved or moved to debt).
3. The **user's approval** of the implementation.

Once the implementation is accepted, **commit 2** is made (section 7) and the work moves on to archive.

### 3.5 Phase 4: archive

1. The specification is validated again (`openspec validate <change-name> --strict`).
2. With `openspec-archive-change` (equivalent to `openspec archive <change-name> --yes`) the deltas are **merged into `openspec/specs/`** and the specification is moved to `openspec/changes/archive/<YYYY-MM-DD>-<change-name>/`. `--skip-specs` and `--no-validate` are not used.
3. The result is reviewed: the current specifications reflect the implemented behaviour and `openspec list --changes` no longer shows any open specification.
4. **Commit 3** is made (section 7).
5. The **user is asked** to merge the branch into its target (section 7).

## 4. Rules for specifications

### Only one open specification

- In `openspec/changes/` (not counting `archive/`) there is **at most one** open specification in the whole project. It is checked with `openspec list --changes`.
- Before creating a new specification, the previous one must be **archived** (and its branch merged or pending merge by the user).
- An abandoned specification is closed, with the **user's approval**, by deleting its directory in `openspec/changes/` and its branch; it is not left open.
- Each specification lives in **its own branch** and each branch contains **only one specification**.

### Maximum of 10 deltas

- A specification contains **at most 10 deltas** (section 1, "Terminology"). The limit keeps changes small, reviewable and easy to merge.
- The number of deltas is checked **when OpenSpec has drawn up the specification** (design phase) and after each revision of it. They are counted with `openspec show <change-name> --deltas-only`.
- If there are **more than 10**, the **user is warned**, with the number and the list of deltas, and work does not continue until they decide among:

| Option | What happens |
|---|---|
| **Continue** | The specification is kept as it is. The exception is noted in `design.md` (`Decisions` section: number of deltas and the user's acceptance). |
| **Redefine** the specification | The scope is reduced or split. What is left out is addressed in later specifications, one by one. |
| **Move deltas to debt** | The chosen deltas are removed from the specification and recorded as functional or technical debt tickets (section 5). |

## 5. Open questions and debt

### Open questions

- Every unresolved question is recorded in the `Open Questions` section of `design.md`, with its context and the known options, **in English**.
- A question is **resolved** when the user decides: the specification is updated with the decision and the question is removed (the decision is recorded in `Decisions`).
- **It is not possible to move on to implement or to archive** with open questions. To unblock the phase change, each question is resolved or **moved to debt**.
- A question moved to debt is removed from `Open Questions` and recorded as a debt ticket (see below), whose number is noted in `Decisions`. **Debt tickets do not block** the phase change.

### Debt tickets

Debt is **not recorded in the repository**: each item of debt is a **ticket** in the project's issue tracker (in GitHub, an issue created with the *Debt* form, which applies the label `debt`). If the project has no issue tracker available, the user is warned and decides how to proceed; debt is not recorded in files as a substitute.

| Kind | What it records | Examples |
|---|---|---|
| **Functional** | **Deferred** business behaviour or decisions: requirements left out of scope, unanswered functional questions, deferred deltas | "Support partial returns", "Define the maximum cancellation period" |
| **Technical** | **Deferred** technical work: implementation shortcuts, refactorings, test gaps, performance or infrastructure improvements | "Extract the tax calculation into a domain service", "Add integration tests for adapter X" |

Rules:

- Tickets are written **in English**, with a title in Conventional Commits format (`chore: extract tax calculation into a domain service`).
- Each ticket contains:

| Field | Content |
|---|---|
| Kind | `Technical` or `Functional` |
| Description | What is deferred and why; where applicable, the original question and the known options |
| Origin | Name of the specification in which it arose (`<change-name>`) |

- The ticket **number** is its identifier (`#123`). The date and the state are provided by the tracker.
- A ticket is created **when the user agrees to move a question or delta to debt**, and its number is noted in the `Decisions` section of `design.md` (for example, "Deferred to #123").
- The open tickets are the **pending** debt: when a debt is resolved by a specification the ticket is **closed**, and when it is dismissed it is closed with a comment that explains why. Its history stays in the tracker and in the archived specification.
- When an exploration starts from a debt ticket, the proposal (`proposal.md`) cites its number and the archive commit (commit 3) closes it with a `Closes #<number>` footer. If the tracker does not close it when the branch is merged (for example, because the target is not the default branch), the user is asked to close it.
- If a **delta** is moved to debt, it is removed from the specification and described in the ticket in enough detail to be taken up again later as a new specification.

## 6. Language

| What | Language |
|---|---|
| Conversation with the user | The one chosen by the user at the start: **English** or **Spanish** |
| `proposal.md`, `design.md`, `tasks.md` and deltas | **English** |
| Debt tickets | **English** |
| Names of specifications, branches, commits and PRs | **English** |

- The language of the conversation is **always** asked at the start of a new specification; it is not taken for granted even if the user writes in one of the two languages.
- If the user changes language during the work, only the language of the answers changes, never that of the artefacts.

## 7. Branches, commits and merge

### Specification branch

- When the exploration phase ends (with the user's approval), **one branch per specification** is created, after synchronising the base branch with its remote.
- Name: `<type>/<change-name>`, where `<type>` is `feature`, `bug`, `chore` or `hotfix` depending on the nature of the change and `<change-name>` is the **name of the specification**: English, lowercase, ASCII and words separated by hyphens, starting with a verb (`add-order-cancellation`).
- Base and target branch: `develop` for `feature`, `bug` and `chore`; `main` for `hotfix` (which is also merged into `develop`).
- The directory `openspec/changes/<change-name>/` and the branch have the **same name**.

### Commits

**Three commits** are made per specification, with **Conventional Commits** and a message in English. A commit is only made when the user has given their approval:

| # | When | Content | Message (example) |
|---|---|---|---|
| 1 | The **proposal** (design phase) has been accepted by the user | The complete `openspec/changes/<change-name>/` | `docs(openspec): propose order cancellation` |
| 2 | The **implementation** has been accepted by the user | Code, tests, affected documentation, completed `tasks.md` and the adjustments to the specification if the design changed | `feat(orders): add order cancellation` |
| 3 | The specification has been **archived** | Deltas merged into `openspec/specs/`, specification moved to `openspec/changes/archive/`; the footer closes the debt tickets resolved by the specification (`Closes #123`) | `chore(openspec): archive add-order-cancellation` |

- The type of commit 2 (`feat`, `fix`, `refactor`, `chore`…) corresponds to the nature of the change. The body or footer may reference the specification (`Refs: openspec/changes/<change-name>`).
- Each commit leaves the repository in a consistent state: the specification is valid and, in commits 2 and 3, the project verifications pass.

### Merge

- After commit 3, the **user is asked** to merge the branch into its target. With a **remote**, through a **pull request** whose title follows Conventional Commits and whose description summarises the specification; without a remote, with a local merge.
- The branch must be **synchronised with the target** before being merged.
- The branch is not merged or deleted unless the user does it or confirms it. Once merged, the temporary branch is deleted and the next specification can be opened.

## 8. Format of the artefacts

All artefacts are in English.

**`proposal.md`** — why and what changes:

```markdown
## Why
Customers cannot cancel an order once it has been placed, which generates support tickets.

## What Changes
- Customers can cancel an order while it is pending.
- A cancelled order can no longer be modified.

## Impact
- Capabilities: `orders`
- Affected code: order use cases and the orders API
```

**`design.md`** — decisions, risks and open questions:

```markdown
## Context
Orders are created and paid through the orders API; there is currently no way to revert them.

## Goals / Non-Goals
- Goal: allow cancelling pending orders.
- Non-goal: refunds of paid orders.

## Decisions
- Cancellation is a command handled by a dedicated use case.
- Deltas: 3 (within the limit of 10).

## Risks / Trade-offs
- Orders being paid while they are cancelled: the status check is made inside the transaction.

## Open Questions
- Should the customer be notified by email? (Options: yes / no / configurable)
```

**`tasks.md`** — implementation tasks, with checkboxes:

```markdown
## 1. Domain
- [ ] 1.1 Add the `cancel` operation to the order
- [ ] 1.2 Reject cancelling orders that are not pending

## 2. API
- [ ] 2.1 Add the cancellation endpoint
- [ ] 2.2 Add unit and integration tests
```

**Deltas** (`specs/<capability>/spec.md`) — each requirement has at least one scenario:

```markdown
## ADDED Requirements

### Requirement: Order cancellation
The system SHALL allow a customer to cancel an order while it is pending.

#### Scenario: Cancel a pending order
- **WHEN** the customer cancels an order whose status is `PENDING`
- **THEN** the order status becomes `CANCELLED`

## MODIFIED Requirements

### Requirement: Order modification
The system SHALL NOT allow modifying an order that is paid or cancelled.

#### Scenario: Modify a cancelled order
- **WHEN** the customer tries to add an item to a cancelled order
- **THEN** the system rejects the request
```

Rules:

- Requirements are written with **SHALL** or **MUST** and scenarios with **WHEN** and **THEN**.
- Each added or modified requirement counts as **one delta**; this example has 2.
- A specification describes **observable behaviour**, not implementation details; those go in `design.md`.

## 9. Verification

| Moment | Check |
|---|---|
| Before creating a specification | `openspec list --changes` shows no open specification |
| When the design is finished | `openspec validate <change-name> --strict` without errors; deltas ≤ 10 (`openspec show <change-name> --deltas-only`) or the user's decision |
| Before implementing | `Open Questions` empty; the user's approval; commit 1 made |
| Before archiving | Tasks completed; project verifications passed; `Open Questions` empty; the user's approval; commit 2 made |
| After archiving | `openspec list --changes` shows no open specifications; `openspec/specs/` updated; commit 3 made |
| Before merging | Branch synchronised with the target; merge or PR requested from the user |

## 10. Summary of restrictions

| Action | Allowed |
|---|---|
| Having more than one open specification in the project | ❌ |
| More than one specification per branch, or working on a specification outside its branch | ❌ |
| A specification with more than 10 deltas without the user having decided | ❌ |
| Moving from one phase to the next without the user's approval | ❌ |
| Moving on to implement or to archive with open questions | ❌ |
| Moving questions or deltas to debt to unblock the phase change | ✅ |
| Writing code during the explore and design phases | ❌ |
| Creating or modifying files during the exploration | ❌ |
| Starting without asking the user the language of the answers | ❌ |
| Starting an exploration without offering the user a debt topic or a new one | ❌ |
| Writing specifications, designs, debt, branches, commits or PRs in a language other than English | ❌ |
| Committing without the user's approval, or making more or fewer than the three commits of the workflow | ❌ |
| Archiving with `--skip-specs` or `--no-validate` | ❌ |
| Recording debt in files of the repository instead of a ticket | ❌ |
| Leaving a resolved or dismissed debt ticket open, or closing one that is still pending | ❌ |
| Merging the branch into its target without the user doing it or confirming it | ❌ |

## 11. Quick checklist

**At the start**
- [ ] OpenSpec 2.x installed and project initialised (`openspec init --tools claude`); `openspec/` and the skills version-controlled.
- [ ] Answer language asked of the user (English or Spanish).
- [ ] There is no open specification (`openspec list --changes`).

**Explore**
- [ ] User offered the chance to explore an open debt ticket or a new topic.
- [ ] Requirements settled by talking with the user, without creating files.
- [ ] The user's approval to move on to design.
- [ ] Branch `<type>/<change-name>` created from the synchronised base branch.

**Design**
- [ ] `proposal.md`, `design.md`, `tasks.md` and deltas in English.
- [ ] `openspec validate <change-name> --strict` without errors.
- [ ] Deltas ≤ 10, or the user has decided (continue, redefine or move to debt).
- [ ] No open questions (resolved or moved to debt tickets).
- [ ] The user's approval of the proposal and **commit 1**.

**Implement**
- [ ] Tasks completed (`- [x]`) following the project's development guides.
- [ ] Project verifications passed.
- [ ] No open questions; if the design changed, new approval.
- [ ] The user's approval of the implementation and **commit 2**.

**Archive**
- [ ] Specification archived (`openspec-archive-change`): deltas merged into `openspec/specs/`.
- [ ] Debt tickets resolved by the specification closed (`Closes #<number>`), dismissed ones closed with a comment, and **commit 3** made.
- [ ] Merge requested from the user (PR if a remote exists), with the branch synchronised with the target.
