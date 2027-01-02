# 検証環境: Amazon FSx for NetApp ONTAP の段階的モダナイゼーション基盤

> 証拠区分: 節ごとに書く。2026-10-07 に ap-northeast-1 で 1 回作って削除した環境の実測は
> `verified`、そのほかは手順の説明か未確認の事項である。

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）にデータを置いたまま、
Windows 上の .NET Framework アプリを 4 段階でモダナイズする検証の、環境の構成と作成・削除の手順をまとめる。
環境は ap-northeast-1 に 1 つだけ作り、段階 0 から 3 を順に実施してから削除する。

## 不可逆機能の不使用

この検証では次を使わない。環境の作成前にテンプレートの静的検査（cfn-guard）とコマンド実行前の
hook の 2 層で機械的に止める。

- SnapLock（Compliance / Enterprise、監査ログボリューム）
- snapshot locking（Tamperproof Snapshot）。retention 付きの Snapshot ポリシーと SnapMirror ポリシーも作らない
- S3 Object Lock、AWS Backup Vault Lock、EBS snapshot lock

snapshot locking には AWS API のパラメータがないので、cfn-guard では止められない。
段階 2 の間は `fsxadmin` の到達経路を塞ぎ、各段階の境界と削除前に全ボリュームを列挙して
ロックが無効であることを確かめる。

## 実測した ONTAP の版

> 証拠区分: `verified`（2026-10-07、ap-northeast-1、`SINGLE_AZ_1`、1,024 GiB / 128 MBps）。

この検証のファイルシステムは、CloudFormation で版を指定せずに作成し、`NetApp Release 9.19.1P2`
（ビルド日 2026-08-19）で動いていた。段階 0 と段階 1 の境界記録（`b0`、`b1`）に加え、削除直前の
2026-10-07 17:06 UTC にも `GET /api/cluster?fields=version` で読み、同じ値だった。

- 段階 0〜1 の結果は、すべてこの版での値である。Hub が引き継いでいる知見の基準は 9.17.1P7D1 で、
  この検証の版はそれより新しい。
- 次の 2 点は 9.19.1P2 で確かめた。SnapLock でないボリュームの `snaplock.type` は `non_snaplock`
  を返した。ドメインコントローラーの発見は `/api/protocols/cifs/domains/{svm.uuid}?fields=discovered_servers`
  で確認でき、`/api/protocols/active-directory` は 0 件を返した。
- 1 回の作成で観測した版であり、新しく作るファイルシステムが常に 9.19.1P2 になるとは言えない。
- 版は AWS 管理面の API からは読めなかった。`describe-file-systems` の `OntapConfiguration` が返したキーは
  `DeploymentType`、`DiskIopsConfiguration`、`Endpoints`、`HAPairs`、`PreferredSubnetId`、
  `ThroughputCapacity`、`ThroughputCapacityPerHAPair`、`WeeklyMaintenanceStartTime` で、版を示す
  キーはなかった（2026-10-07）。版を確かめるには、VPC 内から管理エンドポイントへ届くホストで、
  `fsxadmin` の資格情報を使い、ONTAP REST の `GET /api/cluster?fields=version` か ONTAP CLI の
  `version` を実行する。

## 実際に作った環境の構成

> 証拠区分: `verified`（2026-10-07、ap-northeast-1）。承認した見積りのパラメータで `appmod-base` を
> 1 回作成した。パラメータは既定の全新規（5 種別の `Create<X>` がすべて `true`）、`EgressMode=endpoints`。

| 要素 | 構成 |
|---|---|
| ネットワーク | 専用 VPC を新規作成、2 AZ のサブネット、インターフェイスエンドポイント 6 サービス × 1 AZ、S3 のゲートウェイエンドポイント |
| FSx for ONTAP | `SINGLE_AZ_1`、1,024 GiB、128 MBps（最小構成、固定値） |
| SVM | AD 参加、NetBIOS 名 `APPMODSVM01` |
| 対象ボリューム | `appdata`（NTFS、`SnapshotPolicy: none`、`DeletionPolicy: Retain`） |
| ディレクトリ | AWS Managed Microsoft AD（Standard、DC 2 台）を新規作成 |
| クライアント | Windows EC2（`t3.large`）1 台、Linux EC2（`t3.medium`）1 台 |

エンドポイントを 1 AZ にした構成で、SVM のドメイン参加（発見済みドメインコントローラーで確認）と
Systems Manager の Run Command はどちらも動いた。VPC にはインターネットゲートウェイもあり、
Systems Manager の通信がエンドポイントを通ったかは確かめていない。

![実験環境の構成。Windows EC2 は SMB、Linux EC2 は NFS 4.1 と SMB 3.0 で FSx for ONTAP に届く。VPC 内の Lambda は S3 ゲートウェイエンドポイントを経由して FSx for ONTAP S3 Access Points に届く。FSx for ONTAP は AWS Managed Microsoft AD に参加し、Secrets Manager が管理者パスワードを保持する。](../_assets/images/environment-architecture.svg)

図 2: 検証環境の構成。矢印のラベルは経路と用途（SMB、NFS 4.1、S3 API、認証情報の取得、ドメイン参加）である。

ダーク版: [SVG](../_assets/images/environment-architecture-dark.svg) / [PNG](../_assets/images/png/environment-architecture-dark@2x.png)。ライト版の PNG: [PNG](../_assets/images/png/environment-architecture@2x.png)。

図が示す経路は次の表と同じで、図にしか書かれていない事実はない。

| 起点 | 経路 | 到達先 |
|---|---|---|
| Windows EC2 | SMB | FSx for ONTAP のボリューム `appdata` |
| Linux EC2 | NFS 4.1、SMB 3.0 も使う | FSx for ONTAP のボリューム `appdata` |
| VPC 内の Lambda | S3 API、S3 ゲートウェイエンドポイント、FSx for ONTAP S3 Access Points の順 | FSx for ONTAP のボリューム `appdata` |
| 両クライアント | Secrets Manager から認証情報を取得 | 実行時のログオンと運用操作 |
| FSx for ONTAP の SVM | ドメイン参加 | AWS Managed Microsoft AD |
| VPC 内の Lambda | 同じ S3 ゲートウェイエンドポイント | Amazon S3 の成果物バケット |

図の補足 3 点は次のとおり。

- ファイルシステムは Single-AZ である。2 つ目のサブネットは AWS Managed Microsoft AD が 2 AZ を要するために用意した。ファイルシステム、両クライアント、Lambda は 1 つ目のサブネットに置く。
- S3 Access Points のネットワーク起点は VPC である。VPC 内の Lambda は S3 ゲートウェイエンドポイントを通って届き、成果物バケットも同じエンドポイントを通る。
- パスワードは Secrets Manager のシークレットから解決する。AWS Managed Microsoft AD と ONTAP の `fsxadmin` の作成時に参照し、両クライアントも実行時に取得する。運用操作は AWS Systems Manager の Run Command で行った。

## 作成の手順と所要時間の実測

> 証拠区分: `verified`（2026-10-07、ap-northeast-1）。承認時刻（06:07:17 UTC）は承認記録による。
> `appmod-base` の作成と削除の時刻は、スタック削除後にスタック ID で取得した CloudFormation の
> スタックイベントによる（非公開の実行記録として保存）。

1. 見積りの提示と承認（構成・所要時間・費用）。見積りの単価は 2026-10-07 に AWS Price List API から取り直した
2. シークレット 4 つの作成（パスワードは生成し、コマンドライン引数に残さない）
3. ネットワークとシークレットの前提確認（読み取りのみ）
4. 基盤スタック `appmod-base` の作成。06:09:58 UTC に始まり 06:42:39 UTC に完了し、約 33 分かかった。時間の大半はディレクトリ（AWS Managed Microsoft AD）の 29.1 分で、ファイルシステムの 15.1 分はその間に並行して進んだ。SVM（2.0 分）とボリューム `appdata`（1.0 分）はディレクトリの完了後に作られた。1 回の作成での値で、所要時間の目安であって保証ではない
5. SVM のドメイン参加の確認（発見済みドメインコントローラーで判定）
6. 全ボリュームのロック無効の確認

所要時間は 1 回の作成の値で、作成のたびに同じになるとは言えない。設計時の参考値（Hub の実測 43 分）より短かった。

## 基盤スタックのテンプレート受け渡し

手順 4 の `appmod-base` は `deploy.sh base` で作る。`templates/base.yaml` は 52,466 バイトで、
CloudFormation の `--template-body` のインライン上限 51,200 バイトを超えるため、インライン渡しの
`create-stack` は何も作る前に `ValidationError` で失敗する。そこで `deploy.sh` は専用のリージョン内
デプロイバケット（`appmod-deploy-<account>-ap-northeast-1`）にテンプレートをアップロードし、
`--template-url` で作成する。このバケットは base スタックが作る成果物バケットとは別で、再構築のたびに
使うため削除せず残す。`teardown.sh` はこのバケットに触れない。`stage3-serverless.yaml` は 11,923 バイトで
上限内なので、`--template-url` を使わず `--template-body` のままである。`--on-failure DELETE` と承認した
`--parameters` は、どちらの渡し方でも変わらない。

手順 2 のシークレット作成（`scripts/create-secrets.sh`）は、手順 4 の `deploy.sh base` より前に
済ませる。`deploy.sh base` は、アップロードと `create-stack` の前に、基盤スタックが作成時に解決する
2 つのシークレット（`AdAdminSecretName` → `appmod/ad-admin`、`FsxAdminSecretName` → `appmod/fsxadmin`。
見積りがこのパラメータを上書きしていればその値）の存在を `secretsmanager describe-secret` で確かめる。
どちらかが無ければ、無いシークレット名を挙げて `scripts/create-secrets.sh` の実行を促し、終了コード 2 で
止まる。このとき承認済みの見積りは消費されない（`used/` へ移さない）ので、シークレット作成後に同じ
見積りで再実行できる。この確認は、`scripts/create-secrets.sh` を飛ばした `base` の実行で生じた
2026-10-11 の事象への対処である。シークレット不在のまま `create-stack` を投げると、CloudFormation は
リソースを作り始め、ディレクトリが「Secrets Manager can't find the specified secret」で失敗し、
`--on-failure DELETE` でスタック全体がロールバックした。残るリソースは無かったが、承認済みの見積りは
投入の時点で消費された。この確認は見積りがまだ未消費のうちに止める。読み取りのみの
`scripts/preflight.sh --phase secrets` は 4 つのシークレットとその鍵を別途点検する手順で、これを
置き換えるものではなく、飛ばせないよう `deploy.sh base` 自身に置いた最後の関門である。

## 作成後に判明した前提の不足

> 証拠区分: `verified`（2026-10-07、ap-northeast-1、Windows Server 2022 の EC2 から確認）。

段階 0 の準備で、テンプレートと手順に次の 3 つの不足が見つかった。どれも直したうえで段階 0 を続けた。

| 不足 | 観測 | 対応 |
|---|---|---|
| Windows のインスタンスロールの権限 | AD ユーザーのパスワードを持つシークレット `appmod/app-users` と成果物バケットを、Windows のロールが読めなかった | 稼働中のスタックは更新せず、Windows のロールにインラインポリシー 2 つ（シークレット 1 つの ARN 限定、成果物バケットの ARN 限定）を帯域外で付けた。同じ付与は `templates/base.yaml` に入れたので、次に作る環境では帯域外の手順は要らない。削除時は `teardown.sh` が base スタックの削除前にこの 2 つを消す |
| AD ユーザーの置き場所 | ドメインルートの `CN=Users` には、AWS Managed Microsoft AD の委任管理者が書き込めなかった（Access is denied） | `appsvc` と `appreader` を委任ツリーの `OU=Users,OU=APPMOD` に作った（`scripts/create-ad-users.ps1`） |
| AD の管理経路 | Windows ホストから Active Directory Web Services（TCP 9389）に届かなかった。LDAP（389）と LDAPS（636）には届いた | ユーザー作成を ActiveDirectory モジュールではなく、`System.DirectoryServices` による LDAP で行うようにした |

## 削除の記録

> 証拠区分: `verified`（2026-10-07、ap-northeast-1）。`teardown.sh --apply` の実行記録による。

1 回目の `teardown.sh --apply` は手順 4 で止まった。`--svm` に ONTAP の SVM 名（`appmodsvm`）ではなく
FSx for ONTAP の API が返す SVM ID（`svm-` で始まる値）を渡したため、`integration-clone.sh sweep` が SVM の UUID を
解決できずに失敗した。手順 0〜3（Linux EC2 の起動、ロックが無いことの確認、`appmod-stage3` が無いことの
確認、S3 Access Points の関連付けが 0 件であることの確認）は通っていて、どれも何も削除しない手順である。
手順 4 の失敗で `teardown.sh` は終了コード 1 で止まり、`appdata` もほかのリソースも消していない。
失敗したら先へ進まない作りが、この誤入力に対して意図どおり働いた。`teardown.sh` と `--svm` を受け取る
各スクリプトは、いまは `svm-<16 進>` の形の値を何も呼ばずに終了コード 2 で拒否する。

2 回目は正しい SVM 名で実行し、手順 0〜10 を通って約 17:41 UTC に終了コード 0 で終わった。

- 手順 1 で、走査した 2 本のボリューム（`appdata` と SVM のルートボリューム）に snapshot locking も SnapLock も無いことを確かめた
- 手順 4・5 で、残っている FlexClone も `it_*` の Snapshot も無く、回復キューが空であることを確かめた
- 手順 6 で `appdata` を `SkipFinalBackup=true` 付きで削除した
- 手順 7b で、Windows のロールに帯域外で付けたインラインポリシー 2 つを消してから、手順 8 で base スタックを削除した。スタックの削除は 17:24:53 UTC に始まり 17:40:34 UTC に完了した（約 16 分、スタックイベントによる）
- 手順 9 でシークレット 4 つを回復期間なしで削除した
- 手順 10 の API の列挙は、2 回目の確認で残存なし（ファイルシステム、SVM、ボリューム、バックアップ、S3 Access Points の関連付け、ディレクトリ、タグ付きの EC2・ENI・エンドポイント、シークレット）になった。1 回目の確認ではシークレット 4 つが一覧にまだ出ていた

手順 11 では、2026-10-09 に Cost Explorer をリソース単位で確認した。値はいずれも確定前の見込み（`Estimated`）で、クレジットと返金を除いた利用分（`RECORD_TYPE=Usage`）である。

| リソース | 2026-10-07 | 2026-10-08 |
|---|---|---|
| ファイルシステム | $4.01 | $0.00 |
| Windows EC2 | $0.98 | $0.00 |
| Linux EC2 | $0.39 | $0.00 |
| 対照: 同じアカウントで稼働を続けた別のファイルシステム 2 つ | 各 $8.70 | 各 $5.07〜$5.08 |

- 10-08 のデータは途中まで入っており、対照のファイルシステムには通常の約 6 割の額が付いている。その時点で、削除したリソースには 0 件だった。削除後に課金が止まったと判断する根拠はこの対比で、10-08 の値が確定するまでは見込みの値による判断である
- EC2 は、作業の合間に止めた時間が課金されていないので、全時間で数えた算術見積りより少ない
- AWS Managed Microsoft AD とインターフェイスエンドポイントは、リソース単位の金額が Cost Explorer に出ない。同じアカウントの別のディレクトリが稼働を続けているため、サービスの合計からは切り分けられない

> 出典と手順: Hub の[クローンを消しても親を消せない期間](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/432cbd5382c5418e7cf18a1ad27b0716b77518c8/docs/ja/domains/data-protection/notes/flexclone-creation-routes-and-workloads.md#クローンを消しても親を消せない期間)に、AWS と NetApp のドキュメントの該当箇所（回復キューに 12 時間以上残ること、`volume recovery-queue purge`）と、FSx for ONTAP での確認と解消の手順があります。

## 課金時間の算術見積り

> 証拠区分: 時刻は `verified`（2026-10-07、ap-northeast-1）。始点は承認記録、終点は削除の実行記録に
> よる。金額は算術値で、請求書の値ではない。

始点は承認記録の `approved_at`（06:07:17 UTC）に置く。課金されるリソースの作成は承認の後に始まるので、
この始点は実際の作成開始より早い側にある。終点は削除の完了（約 17:41 UTC）で、これは下限である。
シークレット 4 つの削除が 17:40:58 UTC で、その後に手順 10 の 60 秒間隔の確認が少なくとも 1 回あったので、
実際の完了はこれより後になる。
この間は約 11.6 時間（11 時間 34 分）である。
承認した見積りの単価（AWS Price List API、2026-10-07、ap-northeast-1）の時間あたり合計は $0.8015 で、
11.6 時間を掛けると約 $9.3 になる。

- 内訳は FSx for ONTAP の SSD $0.2104、スループット $0.1589、AWS Managed Microsoft AD $0.146、Windows EC2 $0.1364、
  Linux EC2 $0.0544、EBS gp3 $0.0092、インターフェイスエンドポイント $0.084、Secrets Manager $0.0022（いずれも 1 時間あたり）
- EC2 2 台も全時間を数えた。データ転送、Systems Manager、S3 の要求などは含めていない
- リソース単位で Cost Explorer に出た分（ファイルシステムと EC2 2 台）の 10-07 の合計は $5.38 で、見込みの値である（削除の記録の表を参照）。AD とエンドポイントの請求額は、リソース単位では確かめられない

## 再構築した基盤の実額（2026-10-11 から 2026-10-12）

> 証拠区分: `verified`（Cost Explorer の読み取り 2026-10-13、ap-northeast-1、各 1 回）。値は `Estimated: true`
> （請求確定前）で、請求書の値ではない。取得の方法は[再現ガイド](reproduce.md)の「実額の帰属方法」にある。

読み取りの条件は、指標が `UnblendedCost`、日次、日付は UTC、`RECORD_TYPE` の Credit と Refund を除外、の 4 点である。
クレジットと返金を含めた値はアカウントのクレジットにより 0 に近かったが、請求書は確認していない。
このアカウントは他の用途と共用で、Cost Explorer のサービス単位の合計はこの検証の費用ではない。
この検証への帰属には 2 つだけを使った。CloudFormation が付けるタグ `aws:cloudformation:stack-name`
（`appmod-base`、`appmod-stage3`）で絞った値と、リソース ID 単位の値（`GetCostAndUsageWithResources`）である。

基盤の稼働は 2026-10-11T02:08:54Z（スタック作成）から 2026-10-12 約 11:44Z（`appmod-base` の削除完了）で、約 33.6 時間だった。

<!-- sum-check: cols=4 -->
| サービス | 2026-10-11（USD） | 2026-10-12（USD） | 合計（USD） |
|---|---|---|---|
| FSx for ONTAP（ファイルシステムのリソース ID 単位。タグ絞りの値と一致） | 7.837 | 4.191 | 12.03 |
| Amazon EC2 Compute（Windows t3.large、Linux t3.medium） | 4.160 | 2.199 | 6.36 |
| Amazon VPC（インターフェイスエンドポイントなど） | 1.848 | 0.924 | 2.77 |
| Amazon S3（成果物バケット） | 0.018 | 0.003 | 0.02 |
| AWS Lambda | 0 | 0 | 0 |
| 小計 | - | - | 21.18 |

- 小計は丸める前の値の和（21.1801 USD）を丸めた 21.18 USD で、表の丸めた行の和とも一致する。1 日ごとの小計は載せない
- `EC2 - Other` はどちらの日も 0.00001 未満で、表から省いた
- 日ごとの値を丸めてから足すと、0.01 ずれる日がある。2026-10-11 は、丸める前の合計 13.8632 に対し、丸めた行の合計は 13.87 である。表の各行は、2 日分の丸める前の値を足してから丸めている

帰属できなかった費用は 2 つある。

- AWS Directory Service（AWS Managed Microsoft AD、Standard、2 つのドメインコントローラー）は、Cost Explorer でリソース ID が付かず（`NoResourceId`）、CloudFormation のタグも付かない。アカウント全体の値は他の用途の分を含むので、この検証の分はリソース単位では切り出せない。比較のため、見積りの時間単価で 0.146 USD/時 × 33.6 時間 ≒ 4.91 USD と置いた。この 4.91 USD は見積りで、実額ではない。差分法による推定 4.80 USD は次の表の下と「AWS Managed Microsoft AD の差分法による推定」にある
- AWS Secrets Manager（4 シークレット）と Amazon CloudWatch は、タグ絞りでは 0 だった。見積りでは合わせて 0.07 USD 程度で、アカウント全体の値からは分離できない

見積りの時間単価を 33.6 時間に按分した値と、タグで帰属できた実額は、行ごとに 3% 以内で一致した（各 1 回の観測、ap-northeast-1、Single-AZ）。

| 項目 | 見積りの時間単価 × 33.6 時間（USD） | 実額（タグ、USD） | 差 |
|---|---|---|---|
| FSx for ONTAP（SSD 1,024 GiB + スループット 128 MBps） | 12.41 | 12.03 | −3% |
| EC2（Windows + Linux） | 6.41 | 6.36 | −1% |
| VPC インターフェイスエンドポイント | 2.82 | 2.77 | −2% |
| AWS Managed Microsoft AD | 4.91 | 4.80（差分法による推定） | −2% |
| 合計（帰属できた行のみ） | 21.64 | 21.18 | −2% |

AD の行の 4.80 USD は、リソース単位の帰属ではなく差分法による推定で、「帰属できた行のみ」の合計には入れていない（次節）。
行ごとの差の最大は −3.06% である（FSx for ONTAP の行。表の値から 12.03 ÷ 12.41 − 1 で算出した値で、表の「−3%」はその丸め）。
承認した 72 時間の見積り合計は 57.71 USD で、33.6 時間に按分すると約 26.9 USD になる。実額で確認できた範囲は、AD を除く 21.18 USD である。
この一致は時間単価の確認であって、請求書の確認ではない。AD の分は、リソース単位の実額としては確かめられていない。
AWS Transform の Cost Explorer 上の値は、タグで帰属できないため、この表に入れていない（[AWS Transform の利用分と同額のクレジット行](#aws-transform-の利用分と同額のクレジット行)）。

## AWS Managed Microsoft AD の差分法による推定

> 証拠区分: `verified`（Cost Explorer の読み取り 2026-10-13、ap-northeast-1、各 1 回）。値は `Estimated: true` で、
> 推定の前提を本文に書く。リソース単位の帰属ではない。

2 回目の構築（2026-10-11、2026-10-12）の AD は、リソース単位では帰属できない。Cost Explorer の Directory Service は
リソース ID もタグも付かず、値は同じ請求ファミリー内の他のディレクトリを含む。そこで、使用量
（`APN1-Std-MicrosoftAD-DC-Usage`、DC 時間）の日次から、この検証が無い日の定常分を引く差分法で見た。定常分は
2026-10-08 から 2026-10-10 の平均 95.72 DC 時間/日である。

<!-- sum-check: cols=4 -->
| 日（UTC） | 使用量（DC 時間） | 定常分（DC 時間） | 差（DC 時間） |
|---|---|---|---|
| 2026-10-11 | 137.12 | 95.72 | 41.40 |
| 2026-10-12 | 120.08 | 95.72 | 24.36 |
| 合計 | - | - | 65.76 |

- 差の合計 65.76 DC 時間は、期待値 2 DC × 約 33.6 時間 ≒ 67.2 DC 時間と 2% 以内で合う
- 単価は 0.073 USD/DC 時間（2026-10-08 の 7.012 USD ÷ 96.05 DC 時間）で、65.76 × 0.073 ≒ 4.80 USD。見積りの 4.91 USD と近い
- この 4.80 USD は、定常分が一定だと仮定した推定で、リソース単位の帰属ではない。実額としては扱わない
- 1 回目の構築（2026-10-07）には使えない。2026-10-06 の使用量が 48.52 DC 時間と定常分の半分で、定常分が一定とは言えないため。1 回目の AD は、見積りの時間単価による推定（約 1.6 USD）のみである

## 検証全体で特定できた費用の合計

> 証拠区分: `verified`（Cost Explorer の読み取り 2026-10-13、ap-northeast-1、各 1 回）。値は `Estimated: true` で、
> 請求書の値ではない。

タグ `appmod-base` と `appmod-stage3` で帰属できた額（Usage のみ）を、構築ごとに並べる。

<!-- sum-check: cols=3 -->
| 項目 | 日（UTC） | 金額（USD） |
|---|---|---|
| タグで帰属できた額: 1 回目の構築 | 2026-10-07 | 6.31 |
| タグで帰属できた額: 2 回目の構築 | 2026-10-11、2026-10-12 | 21.18 |
| タグで帰属できた額の小計 | - | 27.49 |

次の表は、これに AD の推定と AWS Transform の利用分を足した「特定できた額」である。

<!-- sum-check: cols=3 -->
| 項目 | 根拠 | 金額（USD） |
|---|---|---|
| タグで帰属できた額の小計 | 上の表 | 27.49 |
| AD、2 回目の構築 | 差分法による推定 | 4.80 |
| AWS Transform の利用分 | Cost Explorer の Usage 行 | 3.62 |
| 特定できた額 | - | 35.91 |

この 35.91 USD に含まれないものは次のとおり。

- 1 回目の構築の AD。推定のみで、見積りの時間単価から約 1.6 USD
- Secrets Manager、CloudWatch、Lambda。分離できず、見積りでは合計 0.1〜0.2 USD 程度
- 事故で作った 4 つのシークレット。約 0.015 USD（1.5 セント）の見込み。4 シークレット × 0.40 USD/月 × 7 時間 ÷ 730 時間（月を 730 時間とした按分）の算術で、作成の約 7 時間後に削除した。1 シークレットあたり 0.40 USD/月は単価に基づく見積りで、請求額ではない

AWS Transform の利用分には、同額のクレジットが別の行で付いていて、純額は 0 だった。アカウントのほかのクレジットは調べていない。
これらはいずれも請求書の値ではなく、請求書は確認していない。

## AWS Transform の利用分と同額のクレジット行

> 証拠区分: `verified`（Cost Explorer の読み取り 2026-10-13、ap-northeast-1、1 回）。分と金額の差の原因は未解明。

2026-10-11 の Cost Explorer には、AWS Transform の Usage が 103.49 エージェント分（3.6221 USD）、Credit の行が
−3.6221 USD で、純額は 0 と出ている。一方、atx の記録は分析 92.46 分と dotnet-modernization 139.00 分で、合計 231.46 分である。
103.49 分と 231.46 分の差は、未解明である。原因は推測しない。

## AWS Transform の分数の照合の記録

> 証拠区分: Cost Explorer の時間別データ（UTC）と atx のログ（`debug.log`）の照合は `verified`（各 1 回、2026-10-11、ap-northeast-1）。
> 無料枠が原因かどうかは `hypothesis`。上の節の差は、この照合でも解消していない。

- 数え方: atx の 92.46 分と 139.00 分は、メイン agent とサブ agent の分の合計で、実時間ではない（`verified`）。実時間は、分析が約 15 分、dotnet-modernization が約 20 分である。
  料金ページは、複数の agent が並行して動くと agent minute が実時間より増えると述べている（`documented`、出典は [AWS Transform の料金](https://aws.amazon.com/transform/pricing/)）。
  ただし分析はメイン agent だけで 78.95 分あり、実時間の約 15 分を超える。並行だけで実時間との差が説明できるかは、確かめていない
- 分析は一致: Cost Explorer の時間別データは 09 時 63.318 分、10 時 29.147 分で、合計 92.465 分である。atx の記録の同じ時間帯（63.318 分、29.147 分）に一致する
- 差の所在: dotnet-modernization が動いた UTC 11 時の Usage は 11.025 分である。atx の記録 139.00 分との差の約 127.97 分は、課金対象に現れていない（139.00 − 11.025 から算出）
- 日付と単位: atx の 2 つの実行（分析と dotnet-modernization）はどちらも UTC 2026-10-11 に収まり、日付またぎではない。9 月 1 日から 10 月 21 日までの合計も 103.49 分である。単位は分（AgentMinute）である
- 無料枠の可能性（`hypothesis`）: AWS の発表は、AWS 管理の .NET 変換に月 50,000 分の無料 agent minute が含まれるとしている（枠の存在は `documented`、出典は [AWS Transform の .NET 変換 CLI の発表](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-transform-dotnet-cli/)）。dotnet-modernization の分の大半が枠に入った可能性はあるが、Cost Explorer に枠の行は現れず、枠の消費量は確認できていない
- 未解明: 11.025 分だけが課金対象になった理由。同じ実行の PhaseValidator（検証用のサブ agent）7 回の合計が 11.027 分で、11.025 分に近いが、0.002 分の差があり、偶然を除けない。CloudWatch の dotnet-modernization の合計 144.75 分が atx の 139.00 分と 5.75 分違う点も、理由を確認していない

## 見積りの出し方

課金を伴う操作の前に、単価を AWS Price List API から取り直して見積りを作る。
単価 × 時間は算術値であり、請求書の値ではない。取得できなかった項目は「取得できなかった」と書く。

## 残る未確認事項

- Cost Explorer の 10-07 と 10-08 の値の確定（2026-10-09 の時点では見込みの値）
- インターフェイスエンドポイントを 1 AZ に置いた構成で、Systems Manager の通信がエンドポイントを通ったか
