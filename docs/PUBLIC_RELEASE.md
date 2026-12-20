# Public source snapshot: privacy and evidence

This distribution is a new, history-free source repository. The owner chose it
instead of making the original research repository public. No original Git
history, branches, tags, reviews, comments, logs/artifacts, releases, native
backups, message databases, keys or private reports were copied here. The
original repository remains private and unchanged by publication.

The public root commit uses the intended public GitHub handle and noreply email.
Public upstream references and license notices remain. Private research review
links are plain provenance labels; they are not public evidence attachments.
Python code, fixtures, dependency pins and the CI workflow match the reviewed
snapshot that passed 848 tests. Only public-facing Markdown was adapted for
standalone navigation and scope. Public CI validates this copy independently.

## Before adding or publishing content

```sh
python3 scripts/check_public_privacy.py
python3 scripts/check_public_privacy.py --history
```

The first command checks tracked current files, including staged additions. The
second also checks reachable blobs and commit email metadata. They are offline,
read-only and print rule counts without matched values. CI runs the current-file
check. Untracked/ignored files, external GitHub comments/artifacts and all possible
secret formats are outside that check. Passing is not a privacy certification.

Use generated fixtures and reserved synthetic device identifiers. Keep native
reports, accounts, phone numbers/JIDs, database hashes, credentials, screenshots,
backups and media in private local storage. Do not attach them to public issues
or AI prompts. Prefer a public handle and GitHub noreply email for contributions;
review author/committer metadata before pushing.

The source report is deliberately scoped: a maintainer reported successful Move
to iOS after Android two-step preparation without manual SMS OTP entry in that
run. This is not a guaranteed OTP waiver, tested authenticator integration or
validation of the experimental Mac restore. Follow the official app's prompts.

## Preserve the boundary to private research

A normal cleanup commit does not remove earlier content. The original private
history required review for identifiers and non-noreply metadata; it was not
rewritten or published. Do not mirror, merge unrelated private history, import
its branches/tags, or upload its Git bundle to this public repository. Historical
device permissions in research notes apply only to that old case, never to a
reader's phone. Keep licenses and attribution intact.

If a real secret is ever exposed, revoke/rotate it through its owner/service and
review all affected references, copies, comments, caches and artifacts. Source
redaction alone does not revoke a credential.
