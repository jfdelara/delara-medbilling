#!/usr/bin/env bash
# one-issue.sh "title" body.md [quiet]: keep one open issue per title. The owner gets a message from GitHub when it is opened, and again when its
# text changes, unless "quiet" is given (a repeated try of the same check is not news).
set -euo pipefail
title="$1"; body="$2"
known=$(gh issue list --state open --limit 200 --json number,title --jq "[.[] | select(.title == \"$title\")][0].number // empty")
if [ -z "$known" ]; then gh issue create --title "$title" --body-file "$body"; exit; fi
if [ "$(gh issue view "$known" --json body --jq .body)" = "$(cat "$body")" ]; then echo "Issue #$known already says so."; exit; fi
gh issue edit "$known" --body-file "$body"
if [ "${3:-}" != "quiet" ]; then gh issue comment "$known" --body "Updated on $(date +%F)."; fi
