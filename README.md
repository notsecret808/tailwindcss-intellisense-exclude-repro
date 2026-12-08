# Reproduction: v4 auto content detection ignores `tailwindCSS.files.exclude`

Standalone reproduction for
[tailwindlabs/tailwindcss-intellisense#1636](https://github.com/tailwindlabs/tailwindcss-intellisense/issues/1636).

For a Tailwind v4 CSS-first project, auto content detection feeds the Oxide scanner a
literal `**/*` source. `tailwindCSS.files.exclude` is never applied to that scan, so the
language server opens and reads every generated file in this fixture — in both scenarios,
whether or not they are excluded.

Requires: Node.js ≥ 18, Python 3, gcc (Linux — the measurement uses an `LD_PRELOAD`
interposer; on macOS you can observe the same behavior with `fs_usage` or Activity Monitor).

## Setup

```bash
node generate-fixture.js single       # or: worktrees
cd fixture
npm init -y >/dev/null
npm i tailwindcss@4 @tailwindcss/oxide @tailwindcss/language-server
cd ..
```

## Run

```bash
./run.sh fixture A   # default excludes only
./run.sh fixture B   # excludes: **/biggen/** and **/deep/** delivered via workspace/configuration
```

## Expected result

Scenario A discovers **two** projects (the extra `biggen/ignored/extra.css` counts as its
own config); scenario B discovers **one** — proving the setting was delivered and applied
(config discovery honors it). The scan itself ignores it in both scenarios:

| Scenario | `files.exclude` | projects | `biggen/` files opened | `deep/` files opened |
|---|---|---|---|---|
| A | defaults only | 2 | 1001 (2×500 + config) | 1000 (2×500) |
| B | defaults + `**/biggen/**`, `**/deep/**` | 1 | **500 / 500 excluded files opened anyway** | **500 / 500 excluded files opened anyway** |

In scenario B every opened `biggen/` and `deep/` file is one the user explicitly excluded.

`run.sh` aborts if any `.gitignore` exists at or above the fixture: the Oxide scanner
honors parent `.gitignore` files at any depth, so a stray one silently poisons the
measurement. This is not hypothetical — it produced a false positive during development
of the fix.

`node generate-fixture.js worktrees` then `./run.sh fixture A` reproduces the
multi-worktree shape: 22 discovered projects, 11000/11000 generated files opened, each
additionally kept as an in-memory document-selector pattern.

## Verifying a fix

To verify a fix against the fixture (builds the language server from a checkout of
[tailwindcss-intellisense](https://github.com/tailwindlabs/tailwindcss-intellisense),
swaps it into an isolated fixture copy, and runs both scenarios):

```bash
./verify-fix.sh /path/to/tailwindcss-intellisense
```

Expected with a correct fix: scenario B reads `biggen=0 deep=0`; scenario A still reads
them (no over-exclusion). The isolated copy is created in a temp directory outside the
repo so repo-level `.gitignore` files cannot poison the measurement.

A GitHub Actions workflow (`.github/workflows/repro.yml`) runs both scenarios on every
push.

## Contents

- `generate-fixture.js` — builds the fixture (no network needed)
- `lsp_driver.py` — minimal LSP client that drives `tailwindcss-language-server --stdio`,
  answers `workspace/configuration`, and answers `client/registerCapability`
- `openatspy.c` — `LD_PRELOAD` interposer logging every absolute-path `open`/`openat`
  (successful and `EMFILE`) to `$OPENSPY_LOG`
- `run.sh` — one-command scenario runner (aborts on stray `.gitignore` files)
- `verify-fix.sh` — builds a checkout and verifies a fix against the fixture
