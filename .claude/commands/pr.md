Create a pull request for the current branch.

Steps:
1. Run `git status` and `git diff` to understand what has changed.
2. Run `git log main...HEAD` to see all commits on this branch that are not yet on main.
3. If there are uncommitted changes, ask the user whether to commit them first before opening the PR.
4. Push the current branch to origin if it has no upstream (`git push -u origin HEAD`).
5. Create a pull request with `gh pr create`, using a concise title (under 70 characters) and a body structured as:

```
## Summary
- <bullet points describing what changed and why>

## Test plan
- <checklist of steps to verify the change>

🤖 Generated with [Claude Code](https://claude.ai/claude-code)
```

6. Print the PR URL when done.
7. Merge the PR with `gh pr merge --merge --delete-branch` to merge it and delete the remote branch.
8. Switch back to main, pull the latest changes, and delete the local branch:
   `git checkout main && git pull && git branch -d <branch-name>`