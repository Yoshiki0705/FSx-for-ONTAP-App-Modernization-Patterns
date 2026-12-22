# Branch: containerization

> Evidence label: `open/not measured`. This document defines a future navigation and ownership path. Verified container runtime behavior is outside this Spoke's scope.

## Branch position

This Spoke covers the staged modernization of `DocIntake` through stages 0 to 3.
Containerization is a future branch owned by the Container-Datastore Spoke. This Spoke has not verified the container runtime, deployment, or data-store connection behavior.

From stage 1 (multiprotocol) onward, the path can be considered as either modernizing to .NET 10 on Linux over NFS (stage 2) or pursuing containerization. Container procedures and results are not duplicated into this Spoke.

## Ownership link

- Container-Datastore Spoke: [FSx-for-ONTAP-as-Container-Datastore](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns)

This link is `documented` navigation and ownership context for the adjacent Spoke. Its content does not expand this Spoke's verified coverage.

## Public records in adjacent Spokes

For containers, and for other workloads that use the same FSx for ONTAP, the owning Spokes publish their own records. None of them concerns `DocIntake`, and each link is pinned to a commit.

- Persistent volumes on EKS with Trident: [Container-Datastore verification record](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns/blob/24b411dbec9d4f7136f688bde3120fa18c548e9c/docs/en/atx-containerization-fsxn-storage-verification.md) (section 4.3)
- Parquet reads through Amazon Athena: [Lakehouse evidence record](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations/blob/a0d2cc1dd4a959c69eb2c1a12f144f585d4005cd/verification-pack/athena-parquet-read/evidence/2026-10-28/evidence-record.yaml)
- Permission-aware RAG search: [Agentic RAG evaluation record](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG/blob/3dd74b5ddea63f05aef1790b8100dff4975abdfb/docs/en/evaluation.md) (section 3.3)

These are `documented` context. This Spoke's verified scope is unchanged, and containerizing `DocIntake` remains `open/not measured` here.

## Statements in the published article that this Spoke holds no record of

The article published on 2026-10-31 (the measurement of six paths) states the following two points. For both, the record of the Spoke that owns it is authoritative, and this Spoke keeps no record of the values.

### The cost estimate for path D

- The article's statement: the stack of path D lived about 36 to 70 minutes. With the unit prices for an EKS cluster ($0.10 per hour) and two nodes (m5.large, $0.124 per hour each) from the AWS Price List API (ap-northeast-1, 2026-10), that is about $0.2 to $0.4. NAT data processing is not included.
- Derived: the hourly total is 0.10 + 2 × 0.124 = $0.348. Multiplied by 36 minutes (0.6 hours) and 70 minutes (about 1.17 hours), that gives about $0.21 and about $0.41.
- No published record that supports "about 36 to 70 minutes" (creation and deletion times) was found. It is treated as a statement of the article.

### The cost estimate for path E-2 and the statements about its results

- The cost statement: a WAF web ACL ($5 per month, $1 per month per rule, prorated by the hour), plus small pay-as-you-go charges for CloudFront, Lambda and Amazon Bedrock, is expected to stay under $3 over a few disposable hours. The article says it did not calculate the cost against the actual time the stack ran, and did not check a bill. No document breaks down the amounts other than WAF.
- The results as observations the article states: the default inline path has no cache and reads DynamoDB every time. Adding the confidential group's SID to a general user turned the same search into ALLOW at once, and removing it turned it back to DENY. With `usePermissionFilterLambda=true`, the same four cases and the group additions and removals gave the same decisions, and `filterLog.source` was `lambda`. The Lambda path has a five-minute cache: after the group was removed, the pre-change decision was returned until the cache was cleared. CDK and one script got through it, with the Cognito password as the only manual step.
- The disagreement with the record: the evaluation record for permission-aware RAG search linked above (section 3.3) says that a group just added or removed, the Lambda path, an AD-joined SVM and response time were not confirmed. It also says that ingestion failed for every document the first time and the S3 Vectors index was recreated by hand, and that the access point was created by hand with the CLI. The article and the evaluation record disagree, and this Spoke does not resolve the disagreement. Read the results above as observations the article states, not as confirmed values.

## Open boundary

Container-Datastore containerization remains `open/not measured` in this Spoke. ECS, EKS, NFS / SMB / S3 Access Points from containers, cluster execution, deployment, and failure behavior have not been verified.
