<div align="center">
  <h1 align="center">
    <img src="https://raw.githubusercontent.com/ok-oldking/ok-wuthering-waves/master/icons/icon.png" width="200" alt="ok-ww logo"/>
    <br/>
    ok-ww
  </h1> 
  
  <p>
    <a href="https://ok-script.com">ok-script</a> で開発された、鳴潮（Wuthering Waves）向けの画像認識ベースの自動化ツールです。バックグラウンドモードに対応しています。
  </p>
  
  <p><i>Windows のユーザーインターフェースをシミュレートして動作し、メモリの読み取りやファイルの改変は一切行いません。</i></p>
</div>

<!-- Badges -->
<div class="badge-row">
  <img src="https://img.shields.io/badge/platform-Windows-blue" alt="Platform" />
  <a href="https://discord.gg/vVyCatEBgA"><img src="https://img.shields.io/discord/296598043787132928?color=5865f2&amp;label=%20Discord" alt="Discord" /></a>
</div>

<p align="center"><strong>公式サイト:</strong> <a href="https://ok-script.com/ok-ww">https://ok-script.com/ok-ww</a></p>

### [English](../en/index.md) | [简体中文](../zh-CN/index.md) | [繁體中文](../zh-TW/index.md) | 日本語

**デモ＆チュートリアル:** [![YouTube](https://img.shields.io/badge/YouTube-%23FF0000.svg?style=for-the-badge&logo=YouTube&logoColor=white)](https://youtu.be/h6P1KWjdnB4)

---

## ⚠️ 免責事項

本ソフトウェアは、鳴潮のゲームプレイの一部を自動化するために設計された外部補助ツールです。関連する法令を遵守し、標準的なユーザーインターフェース操作のシミュレートのみによってゲームと連携します。本プロジェクトはユーザーの反復的な作業を簡略化することを目的としており、ゲームバランスを損なったり、不公平な優位性を提供したりするものではありません。ゲームのファイルやデータを改変することは決してありません。

本ソフトウェアはオープンソースかつ無料であり、個人の学習および交流のみを目的としています。商業目的や営利目的の活動には使用しないでください。開発チームは最終的な解釈権を留保します。本ソフトウェアの使用によって生じたいかなる問題についても、本プロジェクトおよびその開発者は責任を負いません。

なお、Kuro Games 公式による鳴潮のフェアプレイ宣言では、以下のように定められています:
> ゲーム体験を妨害するサードパーティ製ツールの使用は固く禁止されています。
> チート、スピードハック、チートソフトウェア、マクロスクリプトなどの不正なツールの使用に対しては、厳格な措置を講じます。これには、自動周回、スキル加速、無敵化、テレポート、ゲームデータの改変などが含まれますが、これらに限定されません。
> 違反が確認された場合、その重大性と頻度に応じて、不正に得た利益の没収、ゲームアカウントの一時停止または永久凍結などを含む（ただしこれらに限定されない）処罰を科します。

**本ソフトウェアを使用することにより、あなたは上記の声明を読み、理解し、同意したものとみなされ、起こりうるすべてのリスクを自らの意思で負うことになります。**

## 📥 ダウンロードとインストール

**ok-ww のダウンロードと管理には [OK-Manager](https://github.com/ok-oldking/ok-manager) をおすすめします。** ワンクリックで ok-ww をインストール・自動更新でき、ほかのゲームのデイリースクリプト（原神の BetterGI、崩壊：スターレイルの March7thAssistant、ゼンレスゾーンゼロの ZenlessZoneZero-OneDragon、アークナイツの MAA など）と一緒にキューに入れて順番に実行できます。

1. [GitHub](https://github.com/ok-oldking/ok-manager/releases/latest) から OK-Manager のインストーラー（ファイル名が `-setup.exe` で終わるもの）をダウンロードしてインストールします。
2. OK-Manager の組み込みプロジェクトから OK-WW（鳴潮）を追加します。
3. ダウンロード元に GitHub を選ぶと、ok-ww が自動でダウンロード・インストールされます。

[Releases](https://github.com/ok-oldking/ok-wuthering-waves/releases/latest) ページから ok-ww のインストーラーやポータブル版を直接ダウンロードすることもできます。各ファイルの用途はリリースページの「Which file to download」を参照してください。

Apple シリコン Mac には試験的に対応しています（グローバル版クライアントのみ）。Mac 版を含むリリースでは「Mac (Apple Silicon, experimental)」に DMG が掲載されます。この項目がないリリースに Mac 用インストーラーはありません。要件と使い方は [Mac ガイド（中国語）](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/docs/development/mac-foreground.md) を参照してください。

## ✨ 主な機能
<img width="1217" height="945" alt="ok-ww UI デモ" src="https://raw.githubusercontent.com/ok-oldking/ok-wuthering-waves/master/readme/demo_en.webp" />

*   **高解像度対応**: 4K までのすべての 16:9 解像度（最低 1280x720）でスムーズに動作します。一部の機能は 21:9 などのウルトラワイド解像度にも対応しています。
*   **バックグラウンドモード**: ゲームウィンドウが最小化されていたり、他のウィンドウに隠れていたりしてもバックグラウンドで動作するため、PC を他の作業に使えます。
*   **インテリジェント認識**: すべてのキャラクターを自動的に認識するため、スキルシーケンスを手動で設定する必要がありません。ワンクリックで開始できます。
*   **自動ミュート**: バックグラウンドで動作している間、ゲームの音声を自動的にミュートできます。

## 🔧 トラブルシューティング

問題が発生した場合は、サポートを求める前に以下の手順を一つずつ確認してください:

1.  **アンチウイルスソフト**: ファイルが誤って削除またはブロックされるのを防ぐため、ソフトウェアのインストールディレクトリをアンチウイルスソフト（Windows Defender を含む）の**例外またはホワイトリスト**に追加してください。
2.  **ディスプレイ設定**:
    *   ゲーム内フィルターは通常有効にできます。
    *   Windows HDR は有効にできますが、Auto HDR（自動 HDR）は必ず無効にしてください。
    *   RTX HDR、RTX Dynamic Vibrance、AMD シャープニングなどの GPU フィルターは無効にすることをおすすめします。
    *   ゲームのデフォルトの明るさ設定を使用してください。
    *   ゲーム画面上に情報を表示するオーバーレイ（MSI Afterburner や Fraps などのフレームレート表示等）を無効にしてください。
3.  **カスタムキー設定**: ゲーム内のデフォルトのキー設定を変更している場合は、`ok-ww` の設定でも同様に更新する必要があります。設定に記載されているキー設定のみがサポートされています。
4.  **ソフトウェアのバージョン**: 最新バージョンの `ok-ww` を使用していることを確認してください。
5.  **ゲームのパフォーマンス**: ゲームが **60 FPS** で安定して動作することを確認してください。フレームレートが不安定な場合は、ゲームのグラフィック品質や解像度を下げてみてください。
6.  **ゲームの接続切断**: `ok-ww` の設定で「起動後にランチャーを閉じる」を有効にし、ランチャープロセスが実行されていないことを確認するか、ソースコードから `ok-ww` を実行してください。
7.  **OpenVINO エラー**: NPU 搭載の Intel CPU で `0x000005` エラーが発生した場合は、Intel の最新 NPU ドライバーに更新してください。
8.  **サポートを受ける**: 上記の手順で問題が解決しない場合は、コミュニティチャンネルを通じて詳細なバグレポートを提出してください。
9.  **自動ダッシュを無効にする**: ゲーム設定で自動ダッシュを無効にしてください。
10. **すべてのキャラクターにメイン音骸を装備する**: チーム内のすべてのキャラクターにメイン音骸を装備してください（画面右下に音骸スキルのアイコンが表示される状態）。1人でも未装備の場合、自動戦闘は正常に動作せず、敵を繰り返しロックオンするだけで攻撃しないことがあります。

---

## 💻 開発者向け

### ソースコードからの実行

開発環境、ソースからの実行、貢献については[貢献ガイド](../development/contributing.md)を参照してください。

### AI スキル

プロジェクトスキルに対応したコーディングエージェントでこのリポジトリを開き、スキル名または自然言語で依頼できます。詳しい使い方、準備、実行手順はエージェントに確認してください。

チームの評価または改善を行う前に、チームを選択し、ゲーム内の「深境再临」または「终焉矩阵」に入ってください。

| スキル | 概要 |
| --- | --- |
| [evaluate-team](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/.agents/skills/evaluate-team/SKILL.md) | 複数回の戦闘で現在のチームの自動戦闘を評価し、改善案を提示します。 |
| [improve-team](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/.agents/skills/improve-team/SKILL.md) | チームの評価に基づき、自動戦闘の改善を提案・検証します。 |
| [ok-script-develop](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/.agents/skills/ok-script-develop/SKILL.md) | ok-script を使ってゲーム自動化機能を開発・検証します。 |
| [ok-script-tasks](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/.agents/skills/ok-script-tasks/SKILL.md) | 自動化タスクを作成、変更、レビューします。 |
| [ok-ww-characters](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/.agents/skills/ok-ww-characters/SKILL.md) | キャラクターの自動戦闘ロジックを開発、レビュー、テストします。 |
| [ok-script-i18n](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/.agents/skills/ok-script-i18n/SKILL.md) | タスク UI の翻訳を追加、同期、コンパイルします。 |
| [deploy](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/.agents/skills/deploy/SKILL.md) | 完了した変更をコミットし、バージョンタグを作成して公開します。 |
| [use-local-venv](https://github.com/ok-oldking/ok-wuthering-waves/blob/master/.agents/skills/use-local-venv/SKILL.md) | Python コマンドにリポジトリ内の仮想環境を優先して使用します。 |

### コマンドライン引数

コマンドライン引数を使用して自動起動できます。

```powershell
# 例: 起動後にデイリータスクを自動実行し、完了したらプログラムを終了する
.\.venv\Scripts\python.exe main.py -t DailyTask -e
```

*   `-t` または `--task`: 起動後に指定したタスクを自動的に実行します。タスクのクラス名（例: `DailyTask`）またはタスク名を指定します。
*   `-e` または `--exit`: タスクの完了後にプログラムを自動的に終了します。

よく使うタスク（`-t` にクラス名を指定）：

| クラス名 | タスク |
| --- | --- |
| `DailyTask` | デイリータスク |
| `FarmEchoTask` | 4C音骸を周回 (フィールド/ダンジョン) |
| `NightmareNestTask` | 悪夢の巣 |
| `TacetTask` | 無音区 |
| `ForgeryTask` | 凝素領域 |
| `SimulationTask` | シミュレーション挑戦 |
| `CultivationTask` | 育成素材周回 |
| `MultiAccountDailyTask` | マルチアカウントデイリータスク |
| `MultiAccountConfigTask` | 複数アカウント設定タスク |
| `MergeEchoTask` | 破棄済み音骸を融合 |
| `EnhanceEchoTask` | 音骸一括強化 |
| `ChangeEchoTask` | 音骸メインステータス一括変更 |
| `GardenTask` | 週間楽園を自動進行 |

## 💬 参加しよう

本プロジェクトは [ok-script](https://ok-script.com) フレームワークをベースに開発されており、シンプルでメンテナンスしやすい構成です。独自の自動化プロジェクトを作成したい開発者の方は、ぜひ [ok-script](https://ok-script.com) をご利用ください。

## ❤️ スポンサーと謝辞

### スポンサー
*   **EXE 署名**: [SignPath.io](https://signpath.io/) による無料のコード署名、証明書は [SignPath Foundation](https://signpath.org/) より提供。

### 謝辞
*   [lazydog28/mc_auto_boss](https://github.com/lazydog28/mc_auto_boss)
*   [ok-oldking/OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
*   [zhiyiYo/PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
*   [Toufool/AutoSplit](https://github.com/Toufool/AutoSplit)
