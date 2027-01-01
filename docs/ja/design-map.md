# 設計マップ: 移行先のコスト・性能・アクセス性・データ保護・データ活用を経路ごとに読む

> 証拠区分: この文書は索引です。新しい測定は含みません。各セルの「この Spoke の記録」は、リンク先の文書が持つ区分に従います。Hub と隣の Spoke のリンクは文書上の記載で、この Spoke で動作を確認した範囲を広げません。一次情報（AWS のドキュメント）は 2027-01-01 に読みました。

モダナイゼーションで移行先を選ぶとき、コスト、性能、アクセス性、データ保護、データ活用は、選んだ経路（アプリの実行環境と、ボリュームへの到達プロトコルの組）で読む場所が変わります。このページは、この Spoke が扱う経路ごとに、5 つの観点で「この Spoke の記録」「Hub のノート」「隣の Spoke と一次情報」を並べます。人が設計するときの入口と、AI エージェントが調査や構築や運用の手順を選ぶときの入口を兼ねます。エージェント向けの手順は [設計・構築・運用の手順](../agent/design-runbook.md) にあります。

## 先に開く総合の索引

| 知りたいこと | 開く先 |
|---|---|
| 旅程のどの段階にいるか | [モダナイゼーション旅程マップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/modernization-journey-map.md)（Hub） |
| 走らせているワークロードから最初に読むノート | [ワークロード別の入口マップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/workload-entry-map.md)（Hub） |
| 性能の実測がどの Spoke のどの文書にあるか | [性能実測の所在マップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/performance-evidence-map.md)（Hub） |
| プロトコル、サイズ境界、AWS サービスからの利用の実測がどこにあるか | [確認済みの所在マップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/verification-evidence-locator.md)（Hub） |
| どの主張をどのリポジトリから引いているか | [プロジェクト間の引用索引](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/cross-repo-index.md)（Hub） |
| 上限値 | [上限値・クォータ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/limits/README.md)（Hub）と、AWS の [Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) |
| 性能の仕様 | AWS の [Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) |

このページは数値を写しません。上限、スループット、単価は、上の一次情報を開いた日付つきで読みます。この Spoke の数値は、リンク先の文書にある環境と日付の条件つきの観測です。

## 経路の一覧

| 経路 | アプリの実行環境 | 到達プロトコル | この Spoke の文書 | 区分 |
|---|---|---|---|---|
| SMB 維持 | .NET Framework 4.8、Amazon EC2（Windows） | SMB | [段階 0](stage-0-smb-ntfs.md) | 検証済み |
| SMB と NFS の併用 | 段階 0 と同じ | SMB と NFS | [段階 1](stage-1-multiprotocol.md) | 検証済み |
| NFS | .NET 10、Amazon EC2（Linux） | NFS | [段階 2](stage-2-aimf-modern-dotnet.md)、[Candidate A](candidate-a-background-nfs.md)、Java の [Candidate B](../../app/candidate-b/README.md) | 検証済み（各 1 サンプル、環境はリンク先） |
| S3 Access Points | .NET 10 の managed-runtime Lambda | FSx for ONTAP S3 Access Points | [段階 3](stage-3-s3-access-points.md)、Python の [Candidate C](../../app/candidate-c/README.md) | 検証済み（各 1 サンプル、環境はリンク先） |
| ONTAP REST API | Python の Lambda | ONTAP REST API | [Candidate C-REST](../../app/candidate-c-rest/README.md) | 検証済み（1 サンプル、環境は README の記載） |
| コンテナ | ECS / EKS | NFS / SMB / S3 Access Points | [分岐: コンテナ化](branch-containerization.md) | 隣の Spoke が記録を持つ。この Spoke では実行していません（Hub の[確認済みの所在マップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/verification-evidence-locator.md)で所在を引く） |
| 分析・RAG | 隣の Spoke の実装 | S3 Access Points ほか | [README の関連する責務](../../README.md#関連する責務) | 隣の Spoke が記録を持つ。この Spoke では実行していません（同じ所在マップで引く） |

## コスト

| 経路 | この Spoke の記録 | Hub のノート | 隣の Spoke と一次情報 |
|---|---|---|---|
| SMB 維持 | [検証環境の費用の見積りと実額](environment.md)（AD の費用は推定つきで別に計上） | [コストの領域](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/cost/README.md)、[確保した量と使った量](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/cost/notes/provisioned-versus-consumed.md) | [FSx for ONTAP の料金](https://aws.amazon.com/fsx/netapp-ontap/pricing/) |
| SMB と NFS の併用 | ボリュームの複製は要りませんでした。[段階 1](stage-1-multiprotocol.md) | [プロトコルの追加に複製は要らない](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md) | [FSx for ONTAP の料金](https://aws.amazon.com/fsx/netapp-ontap/pricing/) |
| NFS | [検証環境の費用](environment.md)、[Candidate A の手順](candidate-a-background-nfs.md) | [ボリューム単位の階層化の設計](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/cost/notes/fsx-ontap-per-volume-tiering-hybrid-design.md)、[請求が想定より高いときの決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/cost-higher-than-expected.md) | [Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)（SSD の使用率の目安と階層化の関係） |
| S3 Access Points | [段階 3 の見積りの範囲](stage-3-s3-access-points.md#段階-3-の見積りの範囲)（要求単価は料金ページを読んだ日付つき） | [経路別のコストと性能](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/cost/notes/access-path-cost-and-performance-by-service.md) | [Serverless-Patterns のコスト分析](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/cost-analysis.md)、[capacity pool の読み取り操作数](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/fsx-ontap-cpool-read-operations-measured.md)、[S3 と S3 Access Points の費用の比較](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/reference/comparison/finops-s3-vs-s3ap.md) |
| ONTAP REST API | この Spoke に専用の費用の記録はありません。[Candidate C-REST](../../app/candidate-c-rest/README.md) の構成（VPC 内の Lambda と資格情報）から見積ります | [経路別のコストと性能](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/cost/notes/access-path-cost-and-performance-by-service.md) | [ONTAP REST API の参照](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/ontap-commands-and-apis.md)（Hub） |
| コンテナ | この Spoke に記録はありません。[分岐: コンテナ化](branch-containerization.md) | [コンテナのデータストア選択の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/container-datastore-selection.md) | [Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns/blob/main/README.md) |
| 分析・RAG | この Spoke に記録はありません | [AI 周辺のコストの見方](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/cost/notes/finops-for-ai-adjacent-cost.md) | [Lakehouse の検証環境の費用](https://github.com/Yoshiki0705/fsxn-lakehouse-integrations/blob/main/docs/ja/databricks-verification-environment-cost.md) |

## 性能

この Spoke の測定は、スループットや IOPS ではなく、5 つの挙動（パス区切り、大文字小文字、ロック、ACL の評価、書き込みの可視性）の結果です。性能の数値を設計に使うときは、下の隣の Spoke と一次情報を使います。

| 経路 | この Spoke の記録 | Hub のノート | 隣の Spoke と一次情報 |
|---|---|---|---|
| SMB 維持 | [段階 0](stage-0-smb-ntfs.md)（挙動の記録。性能の測定ではありません） | [SMB の暗号化と署名のコスト](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/performance/notes/smb-encryption-and-signing-cost-in-this-test.md)、[SMB サーバーのオプション](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/performance/notes/smb-server-options-for-throughput-and-mac-clients.md) | [Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)（SMB Multichannel） |
| SMB と NFS の併用 | [段階 1](stage-1-multiprotocol.md)（書き込みが他方のプロトコルから読めるまでの時間） | [書き込みが読めるまでの時間](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-utilization/notes/how-long-until-a-write-is-visible.md) | [性能実測の所在マップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/performance-evidence-map.md)（Hub）、[S3 Access Points と NFS の相互可視性](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/s3ap-nfs-visibility.md) |
| NFS | [段階 2](stage-2-aimf-modern-dotnet.md)（Linux での挙動の差） | [1 本の接続はクライアントを測る](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md)、[スループットが決まる場所](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/performance/notes/where-throughput-is-determined-and-shared.md) | [S3-Burst のスループット検証](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/throughput-iops-concurrency.md)、[Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html)（nconnect）、[プロトコル別測定の結果](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/perf-matrix-results.md)、[指定値・バースト・ベースラインの実測](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/throughput-capacity-burst-and-baseline.md) |
| S3 Access Points | [段階 3](stage-3-s3-access-points.md)（Lambda の 1 回の実行時間とメモリ） | [SMB・S3 Access Points・S3 Standard の初回読み出し](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md) | [S3 Access Points のスループット検証](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/ja/s3ap-throughput-benchmark.md)、[capacity pool の読み取り操作数](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/fsx-ontap-cpool-read-operations-measured.md)、[階層別の `GetObject` 遅延](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/fsx-ontap-tier-latency-in-vpc-measured.md) |
| ONTAP REST API | この Spoke に性能の記録はありません。[Candidate C-REST](../../app/candidate-c-rest/README.md) | [性能実測の所在マップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/performance-evidence-map.md) | [Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) |
| コンテナ | この Spoke に記録はありません。[分岐: コンテナ化](branch-containerization.md) | [階層化されたデータのローカルキャッシュ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/performance/notes/tiering-local-cache-hides-capacity-pool-reads.md) | [ECS on EC2 での FSx for ONTAP のマウント](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns/blob/main/docs/ja/ecs-ec2-fsxn-mount.md) |
| 分析・RAG | この Spoke に記録はありません | [性能の領域](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/performance/README.md) | [エンジン選択のガイド](https://github.com/Yoshiki0705/fsxn-lakehouse-integrations/blob/main/docs/ja/engine-selection-guide.md) |

## アクセス性

| 経路 | この Spoke の記録 | Hub のノート | 隣の Spoke と一次情報 |
|---|---|---|---|
| SMB 維持 | [段階 0](stage-0-smb-ntfs.md)（AD 参加 SVM、NTFS） | [セキュリティスタイルと権限の評価](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md)、[AD への依存は存続する間続く](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/multiprotocol-identity/notes/ad-dependency-lasts-the-lifetime.md) | [マルチプロトコル・ID の領域](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/multiprotocol-identity/README.md)（Hub） |
| SMB と NFS の併用 | [段階 1](stage-1-multiprotocol.md)（root の拒否、名前マッピング） | [NFS 側の見え方は NTFS の拒否を説明しない](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/multiprotocol-identity/notes/nfs-side-view-does-not-explain-ntfs-denials.md)、[1 つの NTFS ボリュームへのプロトコル横断のアクセス](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/multiprotocol-identity/notes/cross-protocol-access-to-one-ntfs-volume.md) | [クライアント到達経路の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/client-access-route.md)（Hub） |
| NFS | [段階 2](stage-2-aimf-modern-dotnet.md)、[Candidate A](candidate-a-background-nfs.md) | [フェイルオーバーは NFS と SMB のクライアントで見え方が違う](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/client-access/notes/failover-looks-different-to-nfs-and-smb-clients.md) | [ファイルプロトコル横断リソースマップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/file-protocol-resource-map.md)（Hub） |
| S3 Access Points | [段階 3](stage-3-s3-access-points.md#ad-参加-svm-での到達性と-headbucket)（AD 参加 SVM での到達性と `HeadBucket`） | [AD に届かないときの S3 Access Points のエラー](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/multiprotocol-identity/notes/ad-unreachable-s3-access-point-errors.md)、[S3 Access Points の認可の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/access-point-authorization.md) | [対応する S3 の操作](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)、[S3 Access Points の相互運用の制約](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/reference/limits/s3ap-interoperability.md)、[S3 Access Points の権限設計（評価順序と絞り込みの層）](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/security-governance/notes/access-point-authorization-layers.md)（このページの[多層の認可とアクセスログ](#s3-access-points-の多層の認可とアクセスログ)も参照） |
| ONTAP REST API | [Candidate C-REST](../../app/candidate-c-rest/README.md)（ONTAP の資格情報、ネットワーク境界） | [エンドポイントの資格情報の置き場所](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/client-access/notes/where-endpoint-credentials-live.md) | [ONTAP REST API の参照](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/ontap-commands-and-apis.md)（Hub） |
| コンテナ | この Spoke に記録はありません。[分岐: コンテナ化](branch-containerization.md) | [コンテナのデータストア選択の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/container-datastore-selection.md) | [コンテナ化と FSx for ONTAP の連携可否](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns/blob/main/docs/ja/atx-containerization-fsxn-derivation.md) |
| 分析・RAG | この Spoke に記録はありません | [AI エージェントのサービスからのデータアクセスの決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/ai-agent-service-data-access.md) | [Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG/blob/main/README.md) |

## データ保護

この Spoke は、保持期間の満了まで削除できなくなる機能（SnapLock、snapshot locking）を使いません。各段階で、ボリュームの UUID、セキュリティスタイル、エクスポートポリシー、Snapshot が変わらないことを確かめています。

| 経路 | この Spoke の記録 | Hub のノート | 隣の Spoke と一次情報 |
|---|---|---|---|
| SMB 維持 | [検証環境の不可逆機能の不使用](environment.md#不可逆機能の不使用) | [データ保護の領域](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-protection/README.md)、[Snapshot は復旧計画ではない](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-protection/notes/snapshots-are-not-a-recovery-plan.md) | [Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/README.md) |
| SMB と NFS の併用 | [段階 1 の境界で確認すること](stage-1-multiprotocol.md#境界で確認すること) | [Snapshot が回収できる容量と自動削除](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-protection/notes/snapshot-reclaimable-space-autodelete-and-visibility.md) | [サイバーレジリエンスの枠組みとの対応](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/docs/ja/cyber-resilience-framework-mapping.md) |
| NFS | [段階 2](stage-2-aimf-modern-dotnet.md)、[Candidate A](candidate-a-background-nfs.md) | [SnapMirror と Snapshot のユースケース](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-protection/notes/snapmirror-snapshot-clone-use-cases-and-ontap-parameters.md) | [復旧目標のガイド](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/docs/ja/recovery-objectives-guide.md) |
| S3 Access Points | [段階 3 の境界で確認すること](stage-3-s3-access-points.md#境界で確認すること) | [データ活用の領域](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-utilization/README.md) | [対応する S3 の操作](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)（保持と法的保留の操作は非対応と記載） |
| ONTAP REST API | この Spoke に記録はありません。[Candidate C-REST](../../app/candidate-c-rest/README.md) | [データ保護の領域](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-protection/README.md) | [Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/README.md) |
| コンテナ | この Spoke に記録はありません。[分岐: コンテナ化](branch-containerization.md) | [データ保護の領域](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-protection/README.md) | [Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns/blob/main/README.md) |
| 分析・RAG | この Spoke に記録はありません | [データ保護の領域](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-protection/README.md) | [Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/README.md) |

## データ活用

| 経路 | この Spoke の記録 | Hub のノート | 隣の Spoke と一次情報 |
|---|---|---|---|
| SMB 維持 | [段階 0](stage-0-smb-ntfs.md) | [データ活用の領域](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-utilization/README.md) | [ファイルプロトコル横断リソースマップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/file-protocol-resource-map.md)（Hub） |
| SMB と NFS の併用 | [段階 1](stage-1-multiprotocol.md)（同じボリュームを複製なしで両方から読み書き） | [複製なしでデータに届く](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md) | [確認済みの所在マップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/verification-evidence-locator.md)（Hub） |
| NFS | [段階 2](stage-2-aimf-modern-dotnet.md) | [2 台の NFS クライアントが 1 つのボリュームを共有する](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-utilization/notes/two-nfs-clients-sharing-one-volume.md) | [S3 Access Points のユースケースマップ](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns/blob/main/docs/ja/s3-access-points-usecase-map.md) |
| S3 Access Points | [段階 3](stage-3-s3-access-points.md) | [S3 Access Points の制約](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md)、[S3 Access Points で書いたファイルを NFS と SMB で読む](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/data-utilization/notes/s3-access-points-write-read-over-nfs-versions.md) | [Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/README.md)、[S3 Access Points と NFS の相互可視性](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/s3ap-nfs-visibility.md)、[全方向の可視性の比較](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/main/docs/ja/verification/cross-protocol-directions.md) |
| ONTAP REST API | [Candidate C-REST](../../app/candidate-c-rest/README.md)（files リソースの読み出し） | [ONTAP REST API の参照](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/ontap-commands-and-apis.md) | [ONTAP の公式 API 文書の地図](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/netapp-primary-sources-map.md)（Hub） |
| コンテナ | この Spoke に記録はありません。[分岐: コンテナ化](branch-containerization.md) | [コンテナのデータストア選択の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/container-datastore-selection.md) | [Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns/blob/main/README.md) |
| 分析・RAG | この Spoke に記録はありません | [AI のデータ層の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/ai-workload-data-layer.md) | [Lakehouse-Integrations](https://github.com/Yoshiki0705/fsxn-lakehouse-integrations/blob/main/README.md)、[Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG/blob/main/README.md) |

## S3 Access Points の多層の認可とアクセスログ

FSx for ONTAP のボリュームに付けた S3 Access Points は、AWS 側の認可とファイルシステム側の権限の 2 段で判定されます。1 段目を通っても 2 段目で拒否されます。AWS のドキュメントは、アクセスポイントとボリュームの両方が許可しないと通らないと書いています（[Managing access point access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html)、2027-01-01 に読みました）。Hub の [評価順序の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/access-point-authorization.md) が順序を追い、[権限設計のノート](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/security-governance/notes/access-point-authorization-layers.md)（ap-northeast-1、ONTAP 9.18.1P3D1、2026-08-18 の実測）が絞り込みを担う層を記録しています。

| 層 | 何が判定するか | 読む場所 |
|---|---|---|
| Organizations のポリシー | SCP と RCP がその操作を許可しているか | [評価順序の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/access-point-authorization.md) |
| IAM の identity-based ポリシーと VPC エンドポイントのポリシー | 呼び出し元の IAM と、経由するエンドポイントが許可しているか。同じアカウントなら、identity-based とアクセスポイントのポリシーのどちらかの許可で通ります | [Managing access point access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html)、[評価順序の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/access-point-authorization.md) |
| アクセスポイントのポリシー | アクセスポイントに付けた resource-based のポリシー。許可を狭くしても絞り込みにならず、絞り込みは明示的な拒否が担います | [権限設計のノート](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/security-governance/notes/access-point-authorization-layers.md) |
| バケットポリシーの扱い | ボリュームに付けたアクセスポイントでは、`GetBucketPolicy` や `GetBucketAcl` などのバケット単位の操作は対応しない一覧に載っています。バケットポリシーが効くのは、成果物用などの別の通常の S3 バケットです | [対応する S3 の操作](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html)、[段階 3](stage-3-s3-access-points.md) |
| ネットワークの制限 | アクセスポイントは VPC からの要求だけに絞れます。Block Public Access は既定で有効で、変更できません。`NetworkOrigin` は作成時にだけ指定します | [Managing access point access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html)、[段階 3](stage-3-s3-access-points.md#手順) |
| ファイルシステムのユーザー | アクセスポイントに結び付けた UNIX または Windows のユーザーが、対象のファイルとディレクトリに必要な権限を持つか。AD 参加 SVM では AD への到達性も要ります | [権限設計のノート](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/security-governance/notes/access-point-authorization-layers.md)、[段階 3](stage-3-s3-access-points.md#ad-参加-svm-での到達性と-headbucket) |

アクセスログは、層ごとに別の場所にあります。S3 の呼び出しを記録する側と、ファイルへのアクセスを記録する側は、同じ要求を別の名前で見ます。

| 記録する側 | 何が残るか | 読む場所 |
|---|---|---|
| AWS 側の API 呼び出しの記録（CloudTrail） | 呼び出し元の IAM の主体。OIDC でサインインした呼び出し元の ID は CloudTrail に残り、ファイル側には残らなかったと Hub のノートが記録しています | [権限設計のノート](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/security-governance/notes/access-point-authorization-layers.md) |
| ONTAP のファイルアクセスの監査 | ファイルを操作した主体。アクセスポイントを通した操作は、結び付けたファイルシステムのユーザーの権限で評価されます（AWS のドキュメント）。Hub のノートは、`PutObject` と `CopyObject` で ONTAP の監査の記録の形を比べています。監査は SVM で設定して有効にするまで動かず、ログは SVM 上のファイルに書かれ、容量の管理が要ります | [監査ログの容量とクライアントのアクセス](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/security-governance/notes/audit-log-space-and-client-access.md)、[ファイルアクセス監査ログのフォーマット比較](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/ja/file-access-audit-format-comparison.md)、[AWS のブログ](https://aws.amazon.com/blogs/industries/fsi-services-spotlight-featuring-amazon-fsx-for-netapp-ontap/) |
| 2 つの突き合わせ | S3 側の呼び出し元と、ファイル側の主体は 1 対 1 に対応しません。アクセスポイントを共有する呼び出し元は、ファイル側では同じユーザーに見えます | [権限設計のノート](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/domains/security-governance/notes/access-point-authorization-layers.md)、[SMB の ID と監査の決定木](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/decision-trees/smb-identity-and-audit.md) |
| 外部への連携と監視 | 監査ログの転送、アラート、ダッシュボード | [セキュリティ監視のナビゲーション](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/ja/security-monitoring-index.md) |

この Spoke の記録は、段階 3 で、アクセスポイントが付いている間だけ ONTAP に name mapping が現れることと、AD 参加 SVM での到達性を扱います（[段階 3](stage-3-s3-access-points.md#s3-access-points-の付与中だけ現れる-name-mapping)）。ファイルアクセスの監査ログと CloudTrail の記録は、この Spoke では取っていません。

## 範囲に入れないもの

仮想デスクトップ（VDI、FSLogix）は、アプリの実行環境を移すモダナイゼーションの移行先ではないので、この表に行を持ちません。読むときは Hub の [VDI のシナリオの地図](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/vdi-scenario-map.md) を開いてください。階層化は行を持たず、コストと性能の列にある Hub のノートが扱います。

## この表の使い方と限界

- 行は、この Spoke のディスク上の記録（段階、Candidate、分岐）と一致させています。`make design-map` が、記録の追加で行が足りなくなること、英語版との構造のずれ、セルが空になることを検査します。リンク先の存在は、`python3 tools/check_design_map.py --verify-siblings ~/Projects` で、ローカルにある Hub と隣の Spoke のクローンの `origin/main` と突き合わせて確かめます。
- リンク先の文書の区分は、リンク先に従います。設計マップの 5 つの表は、リンク先の区分を引き上げません。
- 1 つのサンプルアプリの記録は、他のアプリや他の環境の互換性を示しません（[エビデンス境界](../../README.md#エビデンス境界)）。
- AWS の一次情報の数値は、読んだ日付を添えて使います。このページの日付は冒頭にあります。
