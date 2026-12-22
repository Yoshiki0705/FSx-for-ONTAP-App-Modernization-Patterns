# 分岐: コンテナ化

> 証拠区分: `open/not measured`。この文書は、将来のナビゲーションと責務の所有範囲を示します。コンテナ runtime の検証済み挙動は、この Spoke の対象に含みません。

## 分岐の位置づけ

この Spoke は `DocIntake` の段階的モダナイゼーション（段階 0〜3）を扱います。
コンテナ化は将来の分岐として Container-Datastore Spoke に渡す責務であり、この Spoke では実行形、デプロイ、データストア接続の runtime 挙動を検証していません。

段階 1（マルチプロトコル化）以降は、Linux 上の .NET 10 / NFS へモダナイズする経路（段階 2）と、コンテナ化を検討する経路に分かれます。コンテナ化の手順や結果は、この Spoke に複製しません。

## 所有範囲へのリンク

- Container-Datastore Spoke: [FSx-for-ONTAP-as-Container-Datastore](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns)

このリンクは隣接 Spoke のナビゲーションと責務の所有範囲を示す `documented` なコンテキストです。リンク先の記載は、この Spoke の検証済み範囲を拡張しません。

## 隣の Spoke の公開記録

コンテナと、同じ FSx for ONTAP を使う別のワークロードについては、所有する Spoke が記録を公開しています。いずれも `DocIntake` ではなく、リンク先のコミットに固定しています。

- EKS と Trident による永続ボリューム: [Container-Datastore の検証記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns/blob/24b411dbec9d4f7136f688bde3120fa18c548e9c/docs/ja/atx-containerization-fsxn-storage-verification.md)（4.3 節）
- Amazon Athena による Parquet 読み取り: [Lakehouse の証拠記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations/blob/a0d2cc1dd4a959c69eb2c1a12f144f585d4005cd/verification-pack/athena-parquet-read/evidence/2026-10-28/evidence-record.yaml)
- 権限を引き継ぐ RAG 検索: [Agentic RAG の評価記録](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG/blob/3dd74b5ddea63f05aef1790b8100dff4975abdfb/docs/evaluation.md)（3.3 節）

これらは `documented` なコンテキストです。この Spoke の検証済み範囲は変わらず、`DocIntake` のコンテナ化はここでも `open/not measured` です。

## 公開済みの記事にある、この Spoke に記録がない記述

2026-10-31 の記事（6 つの経路の実測）は、次の 2 点を書いていました。どちらも、所有する Spoke の記録が正で、この Spoke は値の記録を持ちません。

### 経路 D の費用の見積り

- 記事の記述: 経路 D のスタックの存続は約 36〜70 分で、EKS クラスタ $0.10/時間とノード 2 台（m5.large、$0.124/時間 × 2）の単価（ap-northeast-1、2026-10 時点の AWS Price List API）から、約 $0.2〜0.4。NAT のデータ処理は含みません。
- 導出（derived）: 時間あたりの合計は 0.10 + 2 × 0.124 = $0.348。これを 36 分（0.6 時間）と 70 分（約 1.17 時間）に掛けると、約 $0.21 と約 $0.41 です。
- 「約 36〜70 分」を裏づける作成と削除の時刻の記録は、公開されたどの記録にも見つかっていません。記事の記述として扱います。

### 経路 E-2 の費用の見込みと結果の記述

- 費用の記述: WAF の Web ACL（$5/月、ルールごとに $1/月、時間割り）に、CloudFront、Lambda、Amazon Bedrock の少額の従量を足して、使い捨ての数時間で $3 未満の見込み。記事は、実際の滞在時間に対する費用の計算も、請求額の確認もしていないと書いています。WAF 以外の金額の内訳は、どの文書にもありません。
- 結果の記述（記事が書いた観測）: 既定の inline 経路はキャッシュを持たず、DynamoDB を毎回読みます。一般ユーザーに機密グループの SID を足すと、同じ検索が即 ALLOW になり、外すと即 DENY に戻りました。`usePermissionFilterLambda=true` の経路でも、同じ 4 ケースとグループの追加・削除で同じ判定になり、`filterLog.source` は `lambda` でした。Lambda 経路には 5 分のキャッシュがあり、グループを外しても、キャッシュを消すまで変更前の判定が返りました。CDK と 1 つのスクリプトで通り、手作業は Cognito のパスワード 1 か所だけでした。
- 記録との食い違い: 上の「権限を引き継ぐ RAG 検索」の評価記録（3.3 節）は、グループの追加直後と削除直後、Lambda 経路、AD 参加済みの SVM、応答時間を「確認していない」と書いています。取り込みが初回に全件失敗して S3 Vectors のインデックスを手作業で作り直したこと、アクセスポイントも CLI で手作業で作成したことも書いています。記事の記述と評価記録は食い違い、この Spoke は食い違いを解消しません。上の結果は、記事が書いた観測として読み、確認済みの値としては扱いません。

## 未検証の範囲

Container-Datastore のコンテナ化は、この Spoke では `open/not measured` です。ECS、EKS、コンテナからの NFS / SMB / S3 Access Points、クラスタの実行、デプロイ、障害時の挙動は検証していません。
