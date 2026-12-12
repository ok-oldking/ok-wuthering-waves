---
name: issue-review
description: Review and reply to GitHub issues for ok-wuthering-waves, including bug reports that lack the log ZIP exported by the app.
---

# Review GitHub issues

Use `ok-oldking/ok-wuthering-waves`. When no issue number is given, scan the open issues and prioritize reports awaiting a useful reply or with new evidence. Read the issue and its comments before replying. Use the reporter's language and avoid repeating requests already made.

For bug validation, reproduction, and fixes, use only reporter evidence contained in the original `OK-WW-log-YYYYMMDD-HHMMSS.zip` (legacy `OK-WW-log.zip`) generated through OK-WW's **Log → Export Logs** (「日志 → 导出日志」). The issue author must attach the unchanged ZIP directly to the GitHub issue or a follow-up comment. Use the issue text to understand the claim. Use repository code, tests, and releases to check the evidence from the ZIP. Exclude standalone screenshots, recordings, pasted or individual logs, externally hosted files, and manually packed archives from the diagnosis.

If the ZIP is missing or unusable, ask the reporter to attach a fresh app export and defer bug validation, reproduction, and fixes. If the app cannot open or the attachment fails, ask what blocks the export or upload. If a maintainer already asked for the ZIP, wait for the reporter's response. Questions and feature requests do not require the ZIP.

Use the **Ground your analysis** guidance in [issue-triage.md](../../../.github/workflows/issue-triage.md) for checking attachments, releases, code, and related issues. The workflow's labeling, assignment, and closure steps apply to that workflow. For a manual review-and-reply request, post comments only unless the user authorizes other issue changes.
