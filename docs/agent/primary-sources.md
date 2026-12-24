# AWS primary sources to read first

Before writing a spec, limit or performance figure for Amazon FSx for NetApp ONTAP, or before reporting a condition as "unconfirmed" or "not documented", read the two pages below in full. Hub notes and past records do not replace them. Do not report a condition as unconfirmed on their authority without opening the primary source.

| Page | Why read it |
|---|---|
| [Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) | Upper limits on the number of file systems, volumes, snapshots, SVMs, and S3 Access Points. The limits that change only when S3 Access Points are used are sub-items under the "Maximum number of volumes" row of the table. |
| [Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) | Baseline and burst network and disk values for each throughput capacity, and the differences by generation and Region. Use it as a guide to the ceiling when reading measurement results. |

## Steps

1. Read both pages in full. Do not use a search excerpt as the basis.
2. If the body of the `.html` fetch is close to empty, fetch the same URL with `.md` at the end. On 2026-12-25, `performance.html` returned 108 bytes and the `.md` version returned about 28 KB.
3. Record the date you read the pages in the environment section or body of the document you are writing.
4. When asked about a condition, check the wording of the matching row on the page before answering. Table rows have sub-items in the form "When using ...", so do not stop reading in the middle of a row.
5. For a condition the page does not state, write "not stated on the page" with the date you read it.
6. Check every specification claim and measurement result against the AWS User Guide, API Reference, AWS Blog, and What's New. Use `documented` for what you read on a page and `verified` for a result executed in this repository. Do not create an `open/not measured` label for something you did not read.

## What was missed

On 2026-12-25, a report said it was unconfirmed whether using S3 Access Points lowers the volume-count limit. The report relied only on a constraints note in the Hub. The Quotas page has a separate value for that case on the "Maximum number of volumes" row, and the page had not been opened. This repository links to the Hub for general ONTAP knowledge, so it does not copy the figure. Read the matching row on the Quotas page.
