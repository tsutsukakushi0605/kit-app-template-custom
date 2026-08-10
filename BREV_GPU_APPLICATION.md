# Brev GPU利用申請 検討記録

対象アプリ: `three_dimensional_shapes.my_usd_composer_streaming.kit`（[WEB_STREAMING_SETUP.md](WEB_STREAMING_SETUP.md)参照）

NVIDIA学生アンバサダー経由でBrevを利用するにあたり、申請時に必要な報告内容の検討記録と、そのまま提出できる報告文をまとめる。

## 決定事項

- デプロイ方式: **Brev Launchable**（[WEB_STREAMING_SETUP.md](WEB_STREAMING_SETUP.md)のフェーズ2参照）
- GPU: **NVIDIA L4**
- 利用: **1GPU、3〜4時間**（単発の動作検証）

## 申請報告用テキスト（提出用）

**GPUのモデル**

NVIDIA L4

理由: 本アプリ（Omniverse Kit / USD Composerベースの3Dビューアアプリ）はKit App Streaming機能により、リアルタイムレイトレーシング描画とNVENCによる動画エンコードをGPU上で行うため、RTコア搭載GPUが必須。L4はRTコアを搭載しつつ消費電力・コストのバランスが良く、今回の検証規模に適した構成として選定。

**1時間当たりの金額**

L4インスタンスで概算1〜1.5ドル/時間程度（クラウド提供元・リージョンにより変動するため目安。正確な金額はBrevのLaunchable作成画面のGPU選択時に表示される実価格で確定）

**何に使うのか**

自作のOmniverse Kitアプリ（USD Composerベースの3Dモデリング/ビューアアプリ）を、GPUを搭載していない端末からもWebブラウザ経由で操作できるようにする実証実験。Kit App Streaming機能（`omni.kit.livestream.webrtc`拡張によるWebRTC配信。NVIDIAのマネージド型セッション管理基盤であるOmniverse Kit App Streaming(OKAS)は不使用）により、GPUが以下の2つの処理を担う。
1. Kitアプリのリアルタイムレイトレーシング描画（RTXレンダラー）
2. 描画結果をWebRTCで配信するためのNVENC動画エンコード

Brevの「Launchable」機能を用い、利用者ごとに独立したGPUインスタンスをデプロイする構成で動作検証を行う。

**どのくらい使うのか？何時間、何GPU？**

- GPU数: 1台（Launchable機能により1インスタンス＝1GPUを起動し、単独で動作検証を実施）
- 利用時間: 3〜4時間

## GPU選定の検討経緯

### RTコア搭載GPUが必須な理由

Kit App Streamingは以下の2処理をGPU上で行うため、RTコア搭載GPUが必須。

1. Kitのリアルタイムレイトレーシング描画（RTXレンダラー）
2. WebRTC配信用のNVENC動画エンコード

そのため、RTコアを持たないデータセンター向け計算特化GPU（A100, H100等）は選択肢から外れる。

### 候補比較

| 系統 | 該当モデル | 備考 |
|---|---|---|
| 推奨（コスパ重視） | **L4** | Ada世代、RTコア搭載、電力効率が良く比較的安価。軽量〜中規模シーン向け。**今回採用** |
| 推奨（性能重視） | L40S, A10 / A10G | より高いレンダリング性能。複数人同時アクセスや重いシーン向け |
| 不可 | A100, H100 | RTコア非搭載 |
| 要注意 | T4 | RTコアはあるが性能が低く実用的でない |

公式の[kit-app-template-launchable](https://github.com/NVIDIA-Omniverse/kit-app-template-launchable)ではAWSでの動作確認記載あり、Crusoeインスタンスは非対応と明記。

### ローカル(RTX 5080)とのfps差についての検討

- ユーザーのローカルPC（RTX 5080）では現状120fps出ている。目標は最低30fps。
- RTX 5080とL4は性能差が大きい（消費電力だけで約5倍差、レイトレーシング性能差はそれ以上）。粗い外挿では L4は120fpsの1/5〜1/8程度、すなわち15〜20fps程度に留まるリスクがあり、**30fps目標を下回る可能性はゼロではない**。
- ただし、現在の120fpsが「GPU限界値」なのか「モニターのリフレッシュレート/Kit側のfps上限設定に張り付いているだけ」なのかで話が変わり、後者ならL4でも30fpsは十分に狙える可能性がある。理論値だけでは断定不可、**実機検証が必要**。
- 30fpsに届かない場合の対策（優先順）:
  1. レンダリング設定の調整（配信解像度/レンダー解像度スケールを下げる、RTXレンダラーをパストレーシングOFFのインタラクティブモードにする、アンチエイリアシング/サンプル数を下げる）
  2. それでも不足する場合はGPUをL40Sに変更（RTX 5080との性能差がかなり縮まる。ただし時間単価は上がる）

## 用語整理: 「Kit App Streaming」と「OKAS」の違い

申請文言の正確性のため、以下を区別して記載している。

- **使っているもの**: `omni.kit.livestream.webrtc`拡張による単一セッションの自前WebRTC配信。リポジトリのテンプレートウィザードではこの機能追加レイヤーが「Omniverse Kit App Streaming (Default)」という名前で表示されるため、機能名として「Kit App Streaming」を使うこと自体は問題ない。
- **使っていないもの**: NVIDIA製品としての正式な「Omniverse Kit App Streaming（OKAS）」——複数ユーザーのセッションをKubernetesクラスタで自動管理する基盤。BrevはOKASが要求するGPU対応K8sクラスタに公式対応していないため不使用。今回はOKASの「配信部分の技術」だけをLaunchable方式で代用している。

## 未確定・要実機確認事項

- L4インスタンスの正確な時間単価（Brevコンソールでの表示値が確定値）
- L4で実際に何fps出るか（実測が必要。届かない場合は前述の設定調整→L40S変更で対応）
