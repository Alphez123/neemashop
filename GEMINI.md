# Project Git & GitHub Workflow Rules

- **Auto-Commit & Push:** Whenever you complete a requested code change, feature, or fix in this workspace, if a `git` remote (`origin`) is configured:
  1. Verify `git status` so only intended source/config/asset changes are staged (never force-add `.db` databases, `data/sync_settings.json`, `data/receipts/`, `dist/`, `build/`, `node_modules/`, or `scratch/`).
  2. Create one or more logical commits with clear, descriptive commit messages (`git commit -m "..."`) matching each change made.
  3. Push to GitHub (`git push` / `git push origin main`). If authentication fails or no remote is configured, report the exact issue to the user instead of ignoring it.
  4. Include the commit message(s) and push result in your final response to the user.
