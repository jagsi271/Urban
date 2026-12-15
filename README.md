# Workspace data

This branch holds only `workspace/state.json`: the pins, quick notes and reading list that the
site's home page syncs across devices ("Sync across devices"). The site writes it with the GitHub
key pasted in each browser. It has no workflows, so a save never rebuilds the site.

It is public, like the rest of this repo. Keep respondent names and private details out of notes.
To move it later, copy `workspace/state.json` and change `REPO`/`BRANCH` at the top of the sync
script in `assets/workspace.html` on `main`.
