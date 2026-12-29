# Locating the correct download

29 December 2026 · Local documentation check on Windows with Python 3.14.7. These checks cover the instructions and release links prior to publication. They do not establish publisher trust or customer acceptance.

1. Run the product identity tests in [the unit suite](../../tests/unit/test_product_identity.py). The original guide linked to a separate workstation repository and failed two of the three checks. With the updated guide, all three pass. The English and Russian entries explain the scope of the synthetic example and link to the same destinations.
2. Run the [link checker](../../tools/check_links.py) from the repository root. It verified 900 local references, headings and images. Remote links require a separate check against the published attachments.
3. Before running Server on Windows, follow the [verification instructions](../../SECURITY.md#verify-a-download). If the listed file is missing or its hash differs, stop and obtain a new copy. A matching hash does not identify the publisher.

The application version and data formats are unchanged. Use the source tag and the Server commit in VERSION.txt to identify the files used for a particular build.
