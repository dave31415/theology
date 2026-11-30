#!/bin/sh
# The container's start command (see Dockerfile).
set -e
mkdir -p /data/conversations /data/improvements /data/claude
# Claude Code applies study/.claude/settings.json (study mode's permissions and its Stop hook) only
# in a folder marked as trusted. A fresh container has trusted nothing, and then every `uv run st`
# command is refused, so mark the study folder. ~/.claude.json isn't on the data volume, so this
# runs at every start.
python3 - <<'PY'
import json, os
path = os.path.expanduser("~/.claude.json")
try:
    with open(path) as f:
        config = json.load(f)
except (OSError, ValueError):
    config = {}
config.setdefault("projects", {}).setdefault("/app/study", {})["hasTrustDialogAccepted"] = True
with open(path, "w") as f:
    json.dump(config, f)
PY
exec uv run theo serve --host 0.0.0.0 --port 8000
