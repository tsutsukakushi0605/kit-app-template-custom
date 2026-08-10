# Webストリーミング対応 作業記録

対象アプリ: `three_dimensional_shapes.my_usd_composer`（USD Composerベース）

## 目的

GPU非搭載の端末からでもこのKitアプリをWebブラウザ経由で操作できるようにする。最終的にはNVIDIA Brev上にコンテナを立てて別端末からアクセス可能にする計画。

## 全体方針

1. **フェーズ1（完了）**: Brev不使用でローカルWebストリーミングの動作確認
2. **フェーズ2（未着手）**: Brev上でコンテナ化し、別端末からアクセス可能にする

複数人が同時に別々の操作をする要件については、以下の理由から**Brevの Launchable方式**（ユーザーごとに別々のBrevインスタンスをデプロイ）を採用する方針とした。

- OKAS（Omniverse Kit App Streaming、NVIDIA公式のセッション自動管理基盤）はGPU対応Kubernetesクラスタが必須で、Brevは対応インフラとして公式サポートされていない
- BrevのVM上に自前でK8sを構築することは技術的に可能だが、AWS/Azureで自前構築するのと手間は変わらず、Brevを使う利点がない
- Brevの **Launchable** は、同じリンクを複数人がデプロイすると各人ごとに独立したGPU VMが作られる仕組みがあり、「各自が別々に操作する」要件を素直に満たせる
- 参考: 公式リポジトリ [NVIDIA-Omniverse/kit-app-template-launchable](https://github.com/NVIDIA-Omniverse/kit-app-template-launchable)（本リポジトリ専用のLaunchableテンプレート。Docker ComposeでKitアプリ＋Webビューアをまとめて起動、ポート80/1024/47998/49100を使用）
- NVCF（NVIDIAマネージドの動的セッション管理サービス）も選択肢として検討したが、K8s運用は不要になるものの別途アカウント登録等が必要

## フェーズ1: ローカルWebストリーミング検証（完了）

### 手順

1. `.\repo.bat template modify` で `omni_default_streaming`（Omniverse Kit App Streaming）レイヤーを追加
   → `source/apps/three_dimensional_shapes.my_usd_composer_streaming.kit` が生成される
   → ⚠️ 日本語IMEが有効だとSpaceキーでのチェックボックス選択ができない。半角英数（直接入力）モードに切り替えてから操作する
2. `.\repo.bat build`
3. Webクライアントとして `web-viewer-sample`（`1.5.2`ブランチ、Kit 107.3.1以降向け）をクローンし`npm install`
   - 公式には非推奨（deprecated）で、後継は `npx @nvidia/create-ov-web-rtc-app` だが、パッケージが公開npmレジストリに存在せず(404)使用不可だったため、旧サンプルを使用
   - `stream.config.json` はデフォルト（`source: "local"`, `signalingPort: 49100`）のままでOK
4. Kitアプリを起動: `.\repo.bat launch -n three_dimensional_shapes.my_usd_composer_streaming.kit -- --no-window`
5. Webクライアントを起動: `npm run dev`（`web-viewer-sample`ディレクトリ内）
6. ブラウザで `http://localhost:5173/` を開いて接続確認 → 成功

### 開き方・止め方（日常運用）

**開く:**
```powershell
# ターミナル1
cd C:\Users\iwa55\NVIDIA\kit-app-template
.\repo.bat launch -n three_dimensional_shapes.my_usd_composer_streaming.kit -- --no-window

# ターミナル2
cd C:\Users\iwa55\NVIDIA\web-viewer-sample
npm run dev
```
ブラウザで `http://localhost:5173/` を開く。

**止める:** 両ターミナルで `Ctrl+C`。反応しない場合はタスクマネージャーで `kit.exe` / `node.exe` を終了。

ブラウザを閉じてもKitアプリ（配信サーバー）自体は止まらない。再度ブラウザを開けば再接続できる。

### アーキテクチャ

サーバー側（Kitアプリ、GPU使用）がRTXレンダラーで描画したフレームを`omni.kit.livestream.webrtc`拡張でエンコードし、WebRTC経由でブラウザに映像配信する「ゲームストリーミング」型。ブラウザ側は映像を表示し、マウス/キー入力を送り返すだけの薄いクライアント（`web-viewer-sample`、`omniverse-webrtc-streaming-library`使用）。

- シグナリングポート: 49100 (TCP)
- メディア伝送ポート: 47998 (UDP)
- ポート設定キー: `settings.exts."omni.kit.livestream.app".primaryStream.signalPort` / `streamPort`（複数人で別々のセッションを持たせる場合、インスタンスごとにこの値をユニークにする必要がある）

### 使用しているシステムの位置づけ

今回使っているのは`omni.kit.livestream.webrtc`拡張による**単一セッションの自前配信**であり、NVIDIA製品の「Omniverse Kit App Streaming（OKAS）」（K8sベースの自動セッション管理基盤）そのものではない。OKASはOKASの「配信部分」だけを切り出して手動運用しているイメージ。

### 遭遇した問題と対処

- **`omni.kit.language.japanese`の自動プル問題**: Windowsの表示言語が日本語のため、Kit起動時にOSロケールを検出して`omni.kit.language.japanese`拡張を自動ダウンロード・有効化する挙動がある（リポジトリのソース側には明示的な設定は存在せず、Kitコア側のロケール自動検出によるもの）。初回、この拡張が非同期ダウンロードされた直後にアプリが自己再起動し、その直後にWebRTCストリームサーバーが`NVST_R_INTERNAL_ERROR` / `NVST_R_INVALID_STATE`で起動失敗するという不具合が発生した。`kit.exe`を完全終了して再起動することで解消（2回目以降はこの拡張がキャッシュ済みのため再起動が起きにくい）。後述の日本語フォント対応により、この拡張への依存自体を無くす方向で対応した。
- **`a_create_observation_camera.my_python_extension`のバグ**: 起動が速い（拡張キャッシュ済み）と、USDステージが開く前にカメラ作成コードが実行されて`Invalid stage`エラーになる競合状態が存在する。ストリーミング自体には影響しないが未修正の既知バグとして残っている。

## 日本語フォント対応（`omni.kit.language.japanese`非依存化）

`omni.kit.language.japanese`拡張への依存をやめ、自作の `three_dimensional_shapes.my_usd_composer_setup_extension` にフォント・リージョンファイルを直接同梱する方式に変更した。

### 追加したファイル

`source/extensions/three_dimensional_shapes.my_usd_composer_setup_extension/data/` 配下:
- `fonts/NotoSansJP-SemiBold.ttf`（`omni.kit.language.japanese`から取得）
- `fonts/OFL.txt`, `fonts/readme.txt`（ライセンス表記）
- `regions/japanese.txt`, `regions/japanese_extended.txt`（`omni.kit.renderer.imgui`拡張が保持する軽量な2ファイル構成。常用漢字＋拡張漢字のみ）

### `source/apps/three_dimensional_shapes.my_usd_composer.kit` の変更

```toml
[settings.app.font]
file = "${fonts}/OpenSans-SemiBold.ttf"
size = 16
customFontPath = "${three_dimensional_shapes.my_usd_composer_setup_extension}/data/fonts/NotoSansJP-SemiBold.ttf"
customRegionFiles = [
    "${three_dimensional_shapes.my_usd_composer_setup_extension}/data/regions/japanese.txt",
    "${three_dimensional_shapes.my_usd_composer_setup_extension}/data/regions/japanese_extended.txt",
]
overresolutionSize = 66
```

`three_dimensional_shapes.my_usd_composer_streaming.kit` はこのベースアプリを依存関係に持つレイヤー構成のため、上記設定は追加変更なしで自動的に継承される。

### 既知の制限（合意済み）

採用した軽量2ファイル構成（`japanese.txt` + `japanese_extended.txt`）には**ひらがな・カタカナが含まれていない**（漢字のみ）。`omni.kit.language.japanese`側の5ファイル構成では3つ目以降の`japanese_extended4-1.txt`にかな文字が含まれていたが、今回はそれを使わず、指定通り軽量2ファイルのみで実装することを選択した。そのため、UI上のひらがな・カタカナは表示されない（文字化け/tofu表示になる）。

## フェーズ2: Brev Launchable化（手順詳細）

### 2-0. 前提・全体像

[kit-app-template-launchable](https://github.com/NVIDIA-Omniverse/kit-app-template-launchable) は、`vscode` / `nginx` / `web-viewer` の3コンテナをdocker composeでまとめて起動するテンプレートで、Brevの「Launchable」機能でこれをGit経由でデプロイする仕組み。

```
docker-compose.yml 構成:
  vscode      : VSCode (code-server)。ビルド時に kit-app-template を git clone してプリインストール。network_mode: host, runtime: nvidia
  nginx       : リバースプロキシ。80番(→443)で待ち受け、"/" をVSCode(8080)へ、"/viewer/" をWebビューア(5173)へ、"/sign_in" をシグナリング(49100)へ転送
  web-viewer  : create-ov-web-sample製のWebRTCビューア。vite dev serverを0.0.0.0:5173で起動
```

ただし公式テンプレートの `vscode/Dockerfile` は**素のNVIDIA公式`kit-app-template`をgit clone**し、コンテナ内で `./repo.sh template new` を対話実行して新規アプリを作る前提になっている。今回は既に `three_dimensional_shapes.my_usd_composer` / `_streaming` としてカスタマイズ済み（独自拡張5つ、日本語フォント同梱など）なので、**素のテンプレートではなく自分のカスタム版をcloneするよう差し替える**必要がある。

現状の`origin`は公式リポジトリ (`https://github.com/NVIDIA-Omniverse/kit-app-template.git`) のままで、カスタム内容（`premake5.lua`・`repo.toml`の変更、`source/`一式）はローカルに存在するのみで未push。BrevのVMはインターネット経由でgit cloneするため、まず自分のリポジトリに一式pushしておく必要がある。

### 2-1. カスタム版リポジトリをGitHubに用意する

1. 現状の変更をコミット
   ```powershell
   git add premake5.lua repo.toml source/ WEB_STREAMING_SETUP.md
   git commit -m "Add web streaming support and Japanese font embedding"
   ```
2. GitHubに自分のリポジトリを作成（例: `<user>/kit-app-template-custom`）
3. リモートを追加してpush
   ```powershell
   git remote add myfork https://github.com/<user>/kit-app-template-custom.git
   git push myfork 109.0.4
   ```
   - Public/Privateどちらでも良いが、Privateにする場合はvscodeコンテナのビルド時にgit認証（Deploy Key等）が必要になり構成が複雑化する点に注意。まずはPublicで検証するのが簡単。
   - 同梱した`NotoSansJP-SemiBold.ttf`は約5.5MB（`source/`全体で約7MB）。Git LFSは不要な範囲だが、リポジトリサイズが増える点は認識しておく。

### 2-2. `kit-app-template-launchable` をフォークしてカスタマイズ

1. `NVIDIA-Omniverse/kit-app-template-launchable` を自分のGitHubにフォーク
2. `vscode/Dockerfile` を編集し、clone元を自分のリポジトリ・ブランチに変更
   ```dockerfile
   ARG KIT_APP_TEMPLATE_REPO=https://github.com/<user>/kit-app-template-custom.git
   ARG KIT_APP_TEMPLATE_BRANCH=109.0.4
   RUN git clone -b ${KIT_APP_TEMPLATE_BRANCH} ${KIT_APP_TEMPLATE_REPO}
   ```
   （公式のままだと`ARG KIT_APP_TEMPLATE_BRANCH=108.0`かつURLがハードコードでNVIDIA公式リポジトリ固定のため、URLもARG化して差し替える）
3. `vscode/README.md`の「Getting Started with Kit App Template」節を、`./repo.sh template new`（対話ウィザードで新規作成）ではなく、**既存アプリのビルド・起動**に書き換える
   ```
   cd kit-app-template-custom
   ./repo.sh build
   ./repo.sh launch -- --no-window
   # → 一覧から three_dimensional_shapes.my_usd_composer_streaming.kit を選択
   ```
4. 変更をフォークにpush

### 2-3. Brevで独自Launchableを作成

公式README「Creating Your Own Launchable」の手順に準拠:

1. [Brev](https://login.brev.nvidia.com/signin) にログイン
2. Launchables → **Create Launchable**
3. "I have code files in a git repository" を選択し、2-2でフォークしたリポジトリURLを指定
4. VM Mode: **Basic VM with Python installed**
5. セットアップスクリプト（Paste Script）:
   ```bash
   #!/bin/bash
   cd /home/ubuntu/kit-app-template-launchable
   docker compose up -d
   ```
6. Jupyter Notebook: 不要（"No, I don't want Jupyter"）
7. Secure Link: ポート`80`、名前は任意（例: `kat`）— NVIDIA Brevアカウントでの認証URLが発行される
8. TCP/UDPポート開放: `1024`, `47998`, `49100`（WebRTCのシグナリング/メディア伝送用。フェーズ1のローカル検証時と同じポート）
9. GPUインスタイプ: **RTコア搭載GPUが必須**（RTX系: L4, L40S, A10, RTX A4000/A5000/A6000など。A100/H100等RTコア非搭載GPUは不可）。公式にAWSでの動作確認記載あり、Crusoeインスタンスは非対応と明記されている
10. ディスク容量: USDアセット・シェーダーキャッシュを考慮し余裕を持って設定（目安50GB以上）
11. 名前を付けて **Create Launchable**

### 2-4. デプロイ・動作確認

1. 作成したLaunchableをDeploy（初回はvscodeイメージのビルド・git clone・web-viewerのnpm installが走るため時間がかかる）
2. インスタンスが完全に起動（running・ビルド完了・セットアップスクリプト完了）するまで待つ
3. インスタンスページの「Using Secure Links」からURLを開き、NVIDIA Brevアカウントでログイン → VSCode (code-server) が開く
4. VSCode内のターミナルで
   ```bash
   cd kit-app-template-custom
   ./repo.sh build
   ./repo.sh launch -- --no-window
   ```
   起動対象アプリの選択で `three_dimensional_shapes.my_usd_composer_streaming.kit` を選ぶ
5. 別ブラウザタブでVSCodeと同じホスト名の末尾を `/viewer/` に変えて開く（例: `https://kat.brevlab-xxxx/viewer/`）
6. 「Waiting for stream...」の後、数秒〜（初回はシェーダーキャッシュ生成のため長め）で画面が表示されることを確認

### 2-5. 複数ユーザー運用

- 各ユーザーが同じLaunchable（Deploy Nowリンク）を各自デプロイすることで、ユーザーごとに独立したBrev GPU VMが立ち上がる（[[project_web_streaming]]で決めた方針どおり）
- Brevは時間課金のため、使わない時は各自インスタンスをStopする運用を周知する
- 公式の既知の制約として「1インスタンスにつきviewerタブは同時に1つだけ開く」（複数タブを開くと正しく動作しない）

### 2-6. 未検証・要確認事項

- **フォント同梱の影響**: `NotoSansJP-SemiBold.ttf`同梱によるリポジトリサイズ増（約5.5MB）自体は問題ないと思われるが、Brev上でのgit clone時間・イメージサイズへの影響は未計測
- **`omni.kit.language.japanese`自動プル問題の再現性**: フェーズ1で発生したのはWindowsの表示言語（日本語）をKitがロケール検出して起きた問題。BrevのUbuntuコンテナ側のロケール設定次第では再現しない可能性が高いが未検証（そもそも日本語フォント同梱により依存自体は解消済みなので影響は限定的）
- **`a_create_observation_camera.my_python_extension`の起動競合バグ**: 環境非依存の競合状態のため、Brenv上でも起こり得る未修正の既知バグとして留意
- **Webビューアの版差異**: フェーズ1でローカル検証に使った`web-viewer-sample`（`1.5.2`ブランチ、非推奨版）と、Launchable同梱の`web-viewer`（`@nvidia/create-ov-web-sample@1.13.4`ベース、`/viewer/`パスでnginx配下）は別物。ポート・パス構成（シグナリング`49100`、`/sign_in`をnginx経由で公開等）が今回の`.kit`側設定（`primaryStream.signalPort`/`streamPort`のデフォルト値、明示設定なし＝49100/47998）と噛み合うかは実機で要検証
- Windows環境では`./repo.sh package_container`によるLinuxコンテナビルドは実行不可（Linux環境必須）だが、本方式はBrevのUbuntu VM上でdocker composeを直接使うため、Windows側でのコンテナビルドは不要

## 補足: `repo.sh package_container` をWindows上で実行する方法（WSL2利用）

上記フェーズ2はBrevのLinux VM上でビルドする前提だが、「Windows機のまま`package_container`（Kitアプリを1個のDockerイメージに固める公式コンテナ化ツール）を試したい」場合はWSL2で回避できる。

### 制限の正体

`repo_kit_package_container`の実体（`C:\packman-repo\chk\repo_kit_tools\1.18.1\omni\repo\kit_tools\package\package_container.py`の`run_repo_tool()`）は冒頭で明示的に

```python
if platform.system() == "Windows":
    _quiet_error("package_container is not supported on Windows. ... Please run this tool from a Linux host or WSL.")
```

とチェックしており、`.\repo.bat package_container`はネイティブWindowsである限り必ずここで弾かれる。逆に言えば、**WSL2上で`./repo.sh`(bash版)を実行すれば`platform.system()`は`"Linux"`を返すため、このチェックを正規の方法で通過できる**（エラーメッセージ自身がWSLを案内している）。

### 手順

1. WSL2 + Ubuntuを用意（未導入なら管理者PowerShellで）
   ```powershell
   wsl --install -d Ubuntu-22.04
   ```
2. Dockerを用意（どちらか）
   - **A. Docker Desktop for Windows**を使う場合: 設定の `Resources > WSL Integration` で対象ディストロ(Ubuntu-22.04)への統合を有効化。GPUサポートも標準で有効
   - **B. WSL内に直接Docker Engine**を入れる場合（Docker Desktopのライセンスを気にしたくない時）:
     ```bash
     curl -fsSL https://get.docker.com | sh
     sudo usermod -aG docker $USER
     ```
     この場合GPUを使わせるには`nvidia-container-toolkit`を別途WSL内にインストールする
3. GPU認識を確認（後述の`remove_unused_extensions`ステップでKit本体をWSL内で直接実行するため）
   ```bash
   nvidia-smi   # WSL内で実行。Windows側のNVIDIAドライバがそのままパススルーされるので追加のLinux用ドライバは不要
   ```
4. リポジトリをWSL側に用意
   - `/mnt/c/Users/iwa55/NVIDIA/kit-app-template`のようにWindows側パスをそのまま使うと、`_resolve_staging_symlinks`が行うディレクトリシンボリックリンク解決やI/O性能で問題が出ることがあるため、**WSLのネイティブファイルシステム側**（例: `~/kit-app-template`）にclone/コピーするのを推奨
   - 2-1で自分のGitHubにpush済みならそこから`git clone`、未pushならWindows側でcommit後`cp -r /mnt/c/... ~/kit-app-template`等でコピー
5. WSL上のbashで実行
   ```bash
   cd ~/kit-app-template
   ./repo.sh build
   ./repo.sh package_container --app three_dimensional_shapes.my_usd_composer_streaming.kit
   ```
   - 初回は`repo.toml`に`[repo_kit_package_container.container]`の設定が無いため、`auto_generate = true`（現状の設定）により`tools/containers/`にDockerfile・entrypoint.shのテンプレートが自動生成され、`repo.toml`にも設定が自動追記される
6. できたイメージをレジストリにpush（Brevや他のホストから参照できるように）
   ```bash
   docker tag three-dimensional-shapes-my-usd-composer-streaming:latest <registry>/<repo>:<tag>
   docker push <registry>/<repo>:<tag>
   ```

### フェーズ2本編との関係

- `kit-app-template-launchable`のvscodeコンテナは「gitでソースをcloneし、コンテナ起動後に`repo.sh build`/`launch`する」方式（＝コンテナ内でビルドが走る）。
- 一方`package_container`が作るのは「ビルド済みKitアプリを1イメージに固めたもの」。起動が速く、ソース非公開のまま配布できる利点がある。
- 将来的には、Launchableのdocker-compose構成側でvscode+ソースビルドの代わりにこの単体イメージを直接`docker run`する構成に差し替えることも可能（要: ポート49100/47998の公開設定をエントリポイント側で調整）。

### 未検証・注意点

- `remove_unused_extensions`ステップはKitバイナリをWSL2内で直接execするため、WSL2のVulkan/GPU認識が正しく機能するかは実機検証が必要（NVIDIAはCUDA on WSLを公式サポートしているが、Kitのリアルタイムレンダラー相当の動作可否は要確認）
- Docker Desktopのライセンス（組織規模によっては有償）に該当するか要確認。該当する場合はB案（Docker Engine直接インストール）を推奨
- WSL Ubuntu側のロケール設定次第で、フェーズ1で遭遇した`omni.kit.language.japanese`自動プル系の問題が別の形で再現する可能性はゼロではない（未検証）
