# GitHub Issues

Use `gh` for issues and specs in `hasherdk/ha-smart-gulvvarme`.
Before the first issue creation each session, run `gh repo view --json nameWithOwner`.
If the target differs, confirm it with the user before filing.

## Operations

- Publish with `gh issue create --title "..." --body "..."`. Use a heredoc for multiline text.
- Fetch with `gh issue view <n> --json number,title,body,labels,comments`.
- List with `gh issue list --state open` and optional `--label` filters.
- Change labels with `gh issue edit <n> --add-label "..."` or `--remove-label "..."`.
- Explain closure with `gh issue comment <n> --body "..."` before `gh issue close <n>`.
- Link children with `gh issue edit <parent> --add-sub-issue <child>`. If unavailable, put `Part of #<parent>` at the top of the child.
- Record dependencies with `gh issue edit <child> --add-blocked-by <blocker>`. If unavailable, add `Blocked by: #<n>` at the top of the child.
- Start only when all blockers are closed. Check native blockers with `gh api repos/{owner}/{repo}/issues/<n> --jq .issue_dependencies_summary.blocked_by`.

## Pull requests

**PRs as a request surface: no.**

For an ambiguous number, try `gh pr view <n>` first, then `gh issue view <n>`.

## Wayfinder

Use one `wayfinder:map` issue for notes, decisions so far and open questions.
Link child issues and label each `wayfinder:research`, `wayfinder:prototype`,
`wayfinder:grilling` or `wayfinder:task`. If sub-issues are unavailable,
keep a task list on the map.

In map order, pick the first open, unassigned child with no open blockers.
Claim it with `gh issue edit <n> --add-assignee @me` as the first write.
Comment with the answer, close the child and add a summary and link
under `## Decisions so far` on the map.
