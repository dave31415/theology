"""What the owner sets on the admin page, kept in the settings table: the limits and the site's address."""

from __future__ import annotations


from theo.accounts.db import AccountError
from theo.store import AppDb


def setting(app: AppDb, key: str, default: str = "") -> str:
    with app.connect() as db:
        sql = "SELECT value FROM settings WHERE key=?"
        row = db.execute(sql, (key,)).fetchone()
    return row["value"] if row else default


def set_setting(app: AppDb, key: str, value: str) -> None:
    with app.connect() as db:
        sql = "INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value"
        db.execute(sql, (key, value))


# Limits the owner sets on the admin page (Settings), kept in the settings table; these are the
# defaults, ranges and wording. Never environment variables: one place to see and change them.
LIMITS: dict[str, dict] = {
    "daily_questions": {
        "default": 10, "min": 0, "max": 1000, "label": "Questions a day",
        "help": "For each approved reader, unless set for them under People. You have no limit."},
    "trial_questions": {
        "default": 10, "min": 0, "max": 1000, "label": "Free questions",
        "help": "What someone who signs up may ask before you approve them."},
    "new_account_questions": {
        "default": 10, "min": 0, "max": 1000, "label": "Questions while an account is new",
        "help": "Until someone has asked this many, their account counts as new for the second check on "
                "questions (Security, below). Anyone you haven't approved yet always does."},
    "asides_flag": {
        "default": 3, "min": 0, "max": 1000, "label": "Off-subject messages before you're told",
        "help": "In a day, from one reader: jibes, the weather, or questions about how Theo is built. They appear "
                "under People, with the messages; the reader isn't told. 0: never."},
    "asides_pause": {
        "default": 5, "min": 0, "max": 1000, "label": "Off-subject messages before a pause",
        "help": "In a day, from one reader: then they can ask nothing for an hour, though they can still read. "
                "Greetings and questions about Theo itself don't count. 0: never."},
    "lookups_per_day": {
        "default": 50, "min": 0, "max": 10000, "label": "Bible-reader lookups a day",
        "help": "Passages found from a description (\"the prodigal son\"), for each reader. Cheap, not free."},
    "explains_per_day": {
        "default": 20, "min": 0, "max": 1000, "label": "Quick explanations a day",
        "help": "Ask Theo on verses chosen in the Bible reader: a short explanation from the commentaries "
                "(a few cents each). Separate from the questions a day; ones already written for the same "
                "verses are free."},
    "summaries_per_day": {
        "default": 10, "min": 0, "max": 1000, "label": "New summaries a day",
        "help": "AI summaries of a chapter's commentaries each reader may have written (about 10–15 cents "
                "each). Ones already written are free for everyone to read."},
    "signups_per_address": {
        "default": 3, "min": 1, "max": 1000, "label": "Sign-ups a day from one place",
        "help": "New accounts in 24 hours from one internet address: a household, or everyone on the church's "
                "Wi-Fi. Raise it before several people sign up together. Invitations aren't counted."},
    "signups_per_day": {
        "default": 20, "min": 1, "max": 1000, "label": "Sign-ups a day in all",
        "help": "New accounts in 24 hours from everywhere. Invitations aren't counted."},
    "max_active": {
        "default": 5, "min": 1, "max": 50, "label": "Answers at once",
        "help": "Answers written at the same moment; more get \"Theo is busy\". Each takes up to about "
                "0.5 GB of memory: about 4 on a 4 GB server, 8 on 8 GB."},
}


# Which messages the second check on questions reads (theo.gatekeeper), besides those Jev flags.
CHECKS = {"flagged": "Only messages Jev flags", "new": "New accounts, and messages Jev flags",
          "all": "Every message"}


def second_check(app: AppDb) -> str:
    """The owner's choice (a key of CHECKS)."""
    chosen = setting(app, "second_check")
    return chosen if chosen in CHECKS else "new"


def set_second_check(app: AppDb, value: str) -> None:
    if value not in CHECKS:
        raise AccountError(f"There's no such check: {value!r}")
    set_setting(app, "second_check", value)


def limit(app: AppDb, key: str) -> int:
    """A limit's current value (LIMITS)."""
    spec = LIMITS[key]
    try:
        return int(setting(app, key) or spec["default"])
    except ValueError:
        return spec["default"]


def set_limits(app: AppDb, values: dict[str, int]) -> None:
    for key, value in values.items():
        spec = LIMITS.get(key)
        if not spec:
            raise AccountError(f"There's no setting {key!r}.")
        if not spec["min"] <= int(value) <= spec["max"]:
            raise AccountError(f"{spec['label']} must be between {spec['min']} and {spec['max']}.")
    for key, value in values.items():
        set_setting(app, key, str(int(value)))


def limits(app: AppDb) -> list[dict]:
    """Every limit with its value, for the admin page."""
    return [{"key": k, **spec, "value": limit(app, k)} for k, spec in LIMITS.items()]


def site_url(app: AppDb) -> str:
    """Theo's own address, for invitation links made outside a browser (`theo invite`); set on the
    admin page (filled in from the browser the first time the owner opens it)."""
    return setting(app, "site_url").rstrip("/")
