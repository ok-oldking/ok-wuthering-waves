# Mac 打包

Apple Silicon 包由 `build_macos.py` 调用 PyAppify 的 `tools/pack.py` 生成，配置在 `pyappify-macos.yml`，依赖锁定在 `requirements-macos.txt`，不影响 Windows 构建。应用的用法与限制见 [Mac 前台运行](mac-foreground.md)。

每个线路（China、Global）生成三个文件，DMG 与 ZIP 内是同一个 `ok-ww.app`：

| 文件 | 用途 |
| --- | --- |
| `ok-ww-mac-arm64-China-v4.1.0.dmg` | 首次安装 |
| `ok-ww-mac-arm64-China-full-v4.1.0.zip` | 应用内更新的完整包 |
| `ok-ww-mac-arm64-China-update.json` | 更新索引 |

China 先查 Mirror酱（RID `okww`，`os=macos`，不带 `arch`），再查 GitHub。Global 只用 GitHub。

## 本地构建

需要 Apple 芯片的 Mac、Xcode 27、Node 20+、Python 3.11+、PyYAML 6.0.3 和 Rust stable。在同级目录检出以下版本，并在 pyappify-action 中运行 `npm ci`。版本与 `.github/workflows/build_macos.yml` 保持一致。

| 仓库 | 提交 |
| --- | --- |
| pyappify | `09864f5` |
| pyappify-action | `1f40b4e` |
| pyappify-python | `8055201` |

```sh
python3 build_macos.py v4.1.0 --pyappify ../pyappify
```

脚本打包当前提交，不包含未提交的修改，结果位于 `pyappify_dist/mac-arm64/v4.1.0/assets/`。修改 `requirements-macos.in` 后重新锁定依赖：

```sh
MACOSX_DEPLOYMENT_TARGET=15.0 uv pip compile requirements-macos.in --python-version 3.12 \
    --python-platform aarch64-apple-darwin --no-header --output-file requirements-macos.txt
```

## 发布

推送 `v*` 标签后，`build.yml` 并行构建 Windows 和 Mac，由同一个 publish 任务校验哈希并一次发布。发布说明只列出实际存在的 Mac 文件。无法从 GitHub 取得上表的提交，或 Mac 构建失败时，仍会发布仅含 Windows 文件的版本。

发布后不要重跑该工作流或其中失败的 Mac 任务来补 Mac 包，publish 任务会随之重跑并重新上传 Windows 文件。请在下一个版本中提供 Mac 包。

`build_macos.yml` 也可手动运行，只生成工作流附件，不发布。

Mirror酱 的 Mac 文件需在发布后手动上传。运行 `mirrorchyan_uploading.yml`，填写标签并选择：

| 选项 | 文件 | os | arch |
| --- | --- | --- | --- |
| `macos` | China ZIP | `macos` | 留空 |
| `macos-dmg` | China DMG | `macos` | `arm64` |

Mirror酱 会固定每个平台首次上传的类型。`macos/arm64` 只能放 DMG，如果曾上传过 ZIP，需先请 Mirror酱 管理员改为全量更新。未上传时，China 版改从 GitHub 更新。
