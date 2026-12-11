# Feature demos

Watchable demos of the feature branches (see `NewFeatures/`). Each one drives Chrome through a
feature, with captions saying what you're seeing, and records a video.

    cd demo && npm install            # once (uses the Chrome already installed)
    npx playwright-core install ffmpeg # once, for the videos
    node run.mjs --list                # which demos are ready
    node run.mjs all                   # play them all, one after another
    node run.mjs glossary timelines    # or some of them
    DEMO_SPEED=1.5 node run.mjs all    # faster (0.7 = slower)
    DEMO_WORKTREE=/Users/david/code/theology-wt/merge-features node run.mjs all   # all from one checkout

Each feature runs from its own worktree (`../theology-wt/<branch>`, with its own data) on its own
port (8201–8210), so nothing else needs to be running. The videos are saved in `demo/videos/`.

The demos never ask Theo's model anything (no cost). Where a feature appears inside an answer,
they use a saved conversation, or show a sample answer and say so.

A scenario is `scenarios/<branch>.mjs`; `lib.mjs` has the helpers (`say`, `point`, `click`,
`type`, `hover`, `scroll`).
