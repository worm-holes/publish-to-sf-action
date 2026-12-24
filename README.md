# publish-to-sf-action

A GitHub Action that builds a [rogsoft](https://github.com/koolshare/rogsoft) plugin and
publishes the generated `.tar.gz` package to **SourceForge FRS** with `rsync`
over SSH.

This repository is an action repository (like the ones under
[github.com/actions](https://github.com/actions)): other repositories consume it with a
`uses:` line in their workflows, no code copy needed.

## What it does

1. (optional) runs `build.py` in the calling repository
2. locates the required package path given via the `package` input (relative to
   the workspace or absolute)
3. stages it into a `v<version>/` directory, together with `README.md` and `LICENSE`
   when present
4. uploads everything via `rsync` over SSH to
   `frs.sourceforge.net:/home/frs/project/<repo>/`, overwriting any existing files
   of the same version, mirroring the layout previously produced by `release.sh`

The action installs `rsync` on the Ubuntu runner. SSH host key checking is disabled
to match the original release script. Authentication uses an SSH key pair: the public
key is configured in the SourceForge account settings, and the private key is passed
to the action via the `key` input. Permissions and ownership are not synced
(`--no-perms`), because SourceForge FRS does not allow setting them on the project
directory; rsync exit codes 23/24 (partial transfer, files already uploaded) are
treated as warnings rather than failures.

## Inputs

| Name        | Required | Default | Description                                                                                                                                             |
| ----------- | -------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `version`   | yes      | —       | Version to publish, e.g. `1.2.3`. Uploaded under `v<version>/`. A leading `v` is stripped.                                                              |
| `key`       | yes      | —       | SSH private key used for auth against `frs.sourceforge.net`. The matching public key must be configured in the SourceForge account. Pass a secret only. |
| `owner`     | yes      | —       | SourceForge username with write access to the project, e.g. `worm-holes`.                                                                               |
| `repo`      | yes      | —       | SourceForge project (unix) name, e.g. `publish-to-sf-action`.                                                                                           |
| `package`   | yes      | —       | Required package path, relative to the workspace or absolute.                                                                                           |
| `run_build` | no       | `true`  | Whether to run `build.py` in the workspace before packaging. Set to `false` if you build in a prior step.                                               |

## Usage

In the plugin repository, add a workflow like:

```yaml
name: release

on:
  push:
    branches: [main]

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5

      - name: Get plugin version
        id: version
        run: |
          # read the version from a file in your repo, e.g. VERSION
          echo "value=$(cat VERSION)" >> "$GITHUB_OUTPUT"

          # or use the latest git tag (add fetch-depth: 0 to checkout)
          # git fetch --depth=0
          # echo "value=$(git describe --tags --abbrev=0)" >> "$GITHUB_OUTPUT"

      - name: Publish to SourceForge
        uses: worm-holes/publish-to-sf-action@main
        with:
          version: ${{ steps.version.outputs.value }}
          owner: worm-holes
          repo: publish-to-sf-action
          key: ${{ secrets.SF_SSH_KEY }}
          package: publish-to-sf-action.tar.gz
```

Store the SSH private key as a repository secret named `SF_SSH_KEY` (Settings →
Secrets and variables → Actions), and add the matching public key to the SourceForge
account SSH settings.

Resulting layout on SourceForge:

```
/home/frs/project/publish-to-sf-action/
├── LICENSE
├── README.md
└── v1.2.3/
    └── publish-to-sf-action.tar.gz
```

## Requirements for the calling repository

- the required `package` input pointing to an existing package file
- `README.md` / `LICENSE` in the repo root are uploaded automatically when present
- the SourceForge account (`owner`) must have upload access to the project files
- the SSH public key must be configured on the SourceForge account that `owner` refers to

## Versioning

Callers can pin `@main` to always run the latest changes, or pin a major
version tag (e.g. `@v1`) to freeze on a stable release:

```bash
git tag v1 && git push origin v1
```

## Local development

```bash
# Run the publishing script on Linux with rsync installed.
bash publish.sh
```

---

## 使用说明（中文）

把本仓库当作 GitHub Action 使用：在你的插件仓库里放一个 workflow（如上例），
在 SourceForge 账号中配置好 SSH 公钥，并把对应的私钥作为 `SF_SSH_KEY` 密钥存入
仓库，配置好必填的 `package` 路径后，推送到 main 分支即可发布包到 SourceForge：

- `version`：版本号（如 `1.2.3`，会自动去掉开头的 `v`）
- `owner`：SourceForge 账号（如 `worm-holes`）
- `repo`：SourceForge 项目名（如 `publish-to-sf-action`）
- `key`：SSH 私钥，务必通过 `secrets.SF_SSH_KEY` 传入，不要明文写在 workflow 里
- `package`：必填，包相对于 workspace 的路径，也可提供绝对路径

发布由 `publish.sh` 直接执行，使用 `rsync` 通过 SSH 密钥认证上传，远端同名文件会被
覆盖。私钥写入权限为 600 的临时文件并在结束后删除，不会出现在命令行参数中。由于
SourceForge FRS 不允许修改项目目录权限，同步时不传输权限/属主信息；若 rsync 以
23/24 退出（文件已传上但部分属性无法设置），仅告警不视为失败。

## License

[Apache-2.0](LICENSE)
