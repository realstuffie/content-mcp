## Context

`2026-11-07-ci-real-content` pinned the content commit for CI and added a weekly drift workflow against master, so that a red run on a push or pull request meant the change broke something. It considered testing against master in the main job and rejected it, because a pull request could then fail for a content change and look like its own fault.

## Goals / Non-Goals

**Goals:**
- Test the server against the content it's used with, which is master.
- Find content format changes the server doesn't handle within a week, even in weeks with no pushes.
- Keep CI current without manual commits.

**Non-Goals:**
- Reproducible runs by default. A manual run with `content_ref` re-runs against a given commit.

## Decisions

### 1. Test against content master in the main job

**Choice:** The test job checks out `inputs.content_ref || 'master'`. Pushes, pull requests and the weekly schedule test master. A manual run can name any ref.

**Rationale:** This fork has one maintainer, who runs the server against master. The pin's protection against unrelated failures on other people's pull requests matters less here than testing the content in use without bump commits. Tests that check the server's behavior, not facts about content, rarely break when master moves, so a failure usually means a real format change.

**Alternative considered:** Keep the pin and bump it after each passing drift run. That's the previous design. It costs a commit per bump, and CI lags master between bumps.

### 2. Print the content commit

**Choice:** A step after the checkout prints the commit hash, date and subject.

**Rationale:** When a run fails, the log shows which content it tested, so a content change can be told apart from the change under test, and a manual run with `content_ref` can re-test that commit or the one before it.

### 3. Weekly schedule in ci.yml

**Choice:** Run CI every Monday at 04:17 UTC, the drift workflow's old time.

**Rationale:** It keeps the weekly check without a second workflow.

## Risks / Trade-offs

- **A push or pull request can fail because content changed.** The printed commit shows it, and the fix goes in its own commit.
- **The four Python jobs each check out master when they start**, so in rare cases they test different content commits. Each prints the one it used.
- **Scheduled workflows run from the default branch**, only while the fork has Actions enabled, and GitHub disables schedules after 60 days without activity.
