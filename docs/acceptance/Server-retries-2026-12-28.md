# Server retries · 28 December 2026

Local development check on the main working tree based on fe7abeaf26f0a4f5781fd15b23815a2f753db5c8. Windows, isolated Standard Server folders, loopback and separate background Edge contexts. Independent acceptance remains open.

## Reproduction

1. Use a synthetic station and a creator, reader and administrator. Keep the project list and attachment and job counts before each operation.
2. Submit a new model, text attachment or totals job. Let the server finish, then interrupt delivery of the response or remove the final byte. In English and Russian, check that the incomplete result is reported in the active dialog. Retry from the same form with the same details.
3. Check the returned identifier, count and activity history. Repeat with changed content under the original request identifier, after revoking read access and after granting it again. Finally submit the same data with a new identifier.

All six browser scenarios preserved one result on retry. A changed submission with the original identifier returned a conflict. Revoked access prevented retrieval of the result. A new request could create a second item. The previous version could create duplicates after a missing reply. Unit coverage also exercises concurrent submissions, rollback of a failed acknowledgement and unchanged audit timestamps.

## Interface contract

The server accepts an optional HTTP Idempotency-Key or the JSON field operationId. If both are supplied they must match. Use a fresh random 32-character hexadecimal value per intent. An identifier is scoped to the installation and authenticated user. The command and all supplied fields except operationId and cancelId form the comparison input. Changing a cancellation handle alone preserves the original action. The save command also checks the current checkout. Clients omitting the identifier keep their existing behavior.

The new acknowledgements cover model creation, sample creation, copies from a selection or upload, imports into a new model or copy, attachments, background jobs, explicit saves, administration of users and permissions, folders and added shortcuts. An explicitly keyed project open counts one visit and returns current information. Existing revision, cancellation and proposal checks remain separate. The browser retains its unresolved key in memory only. No guarantee is made across page reloads without the original key or for an operating system crash between installing a project file and committing access rights.

No production records, external services, publication or independent approval were involved.
