# Class identity and dictionary checks

These are local development checks. Independent acceptance remains open.

Create a functional position with code 0007 and two equipment classes with codes P-01 and P-02. Assign the same display name to both equipment classes. Link position 0007 to P-01.

In English and Russian, attempt to add the same equipment code, reuse a source class under another code, repeat the link, reuse the source link for P-02, reverse the endpoints and choose a missing class. Existing classes and links must remain unchanged. Messages should identify the affected business codes, show localized roles when useful and keep storage identifiers private. The same business code remains valid in distinct roles.

For dictionary exchange, compare both revisions after reopening each CSV package and workbook. Use source, version, role and record identity to distinguish namesakes. Match assignment units to their source relationships. A project translation preserves the original identifier. A replacement explicitly names a successor. Retirement alone supplies no successor. Project text and machine-readable codes stay unchanged when the interface language changes.

The bSDD sample uses a local comparison tool outside the product. Standard does not connect to bSDD. The example dictionaries and externally supplied CFIHOS library stay outside the distribution. No publisher approval or live customer data is assumed.
