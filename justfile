set dotenv-load := false

# List commands
default:
    @just --list

# Lint and tests: run before saying work is done
check: lint test

lint:
    uv run ruff check .
    uv run ruff format --check .

# Tests (pass pytest args, e.g. just test -k geo)
test *args:
    uv run pytest {{args}}

fmt:
    uv run ruff format .
    uv run ruff check --fix .

# Log in to Instagram in this terminal, once per account; the password is not stored
login:
    uv run creator-finder login

# The interface on http://127.0.0.1:8080
ui:
    uv run creator-finder ui

# The interface with made-up data, no Instagram account needed
ui-fake:
    CREATOR_FINDER_FAKE=1 CREATOR_FINDER_FAKE_DELAY=0.4 CREATOR_FINDER_HOME=.fake-home uv run creator-finder ui
