"""Releases of the library: publishing the one built here to a store (an S3 bucket), and pulling
one from it. The store is the published library's one home: any machine publishes to it, and
production and other machines pull from it (deploy/push-data.sh, deploy/pull-data.sh).

    uv run python -m st.release status
    uv run python -m st.release publish [--force]
    uv run python -m st.release pull [--to RELEASE] [--replace] [--index-only]
    uv run python -m st.release live RELEASE          (make an earlier release the live one again)

The store is the setting ST_LIBRARY_STORE (st.settings). The modules: `model` (what a release is),
`store` and `s3` (where it is kept), `publish` (and pruning), `pull`, `transfer`."""
