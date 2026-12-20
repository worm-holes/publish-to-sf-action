# release-to-sf

A GitHub Action that builds a [rogsoft](https://github.com/koolshare/rogsoft) plugin and
publishes the generated `.tar.gz` package to **SourceForge FRS** over SFTP.

This repository is an action repository (like the ones under
[github.com/actions](https://github.com/actions)): other repositories consume it with a
`uses:` line in their workflows, no code copy needed.

## What it does

1. (optional) runs `build.py` in the calling repository, which produces the plugin
   package `<repository-name>.tar.gz`
2. locates the package (or the path given via the `package` input)
3. stages it into a `v<version>/` directory, together with `README.md` and `LICENSE`
   when present
4. uploads everything via SFTP to
   `frs.sourceforge.net:/home/frs/project/<sf_repo>/`, mirroring the layout previously
   produced by `release.sh`

SSH connections that fail while reading the server banner are retried up to three
times with a short backoff. Authentication and upload failures are not retried.

## Inputs

| Name        | Required | Default                    | Description                                                                                               |
| ----------- | -------- | -------------------------- | --------------------------------------------------------------------------------------------------------- |
| `version`   | yes      | —                          | Version to publish, e.g. `1.2.3`. Uploaded under `v<version>/`. A leading `v` is stripped.                |
| `sf_pass`   | yes      | —                          | SourceForge account password used for SSH/SFTP auth against `frs.sourceforge.net`. Pass a secret only.    |
| `sf_owner`  | yes      | —                          | SourceForge username with write access to the project, e.g. `worm-holes`.                                 |
| `sf_repo`   | yes      | —                          | SourceForge project (unix) name, e.g. `release-to-sf`.                                                    |
| `package`   | no       | `<repository-name>.tar.gz` | Path of the package to upload, relative to the workspace.                                                 |
| `run_build` | no       | `true`                     | Whether to run `build.py` in the workspace before packaging. Set to `false` if you build in a prior step. |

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
        uses: worm-holes/release-to-sf@main
        with:
          version: ${{ steps.version.outputs.value }}
          sf_owner: worm-holes
          sf_repo: release-to-sf
          sf_pass: ${{ secrets.SF_PASS }}
```

Store the SourceForge password as a repository secret named `SF_PASS`
(Settings → Secrets and variables → Actions).

Resulting layout on SourceForge:

```
/home/frs/project/release-to-sf/
├── LICENSE
├── README.md
└── v1.2.3/
    └── release-to-sf.tar.gz
```

## Requirements for the calling repository

- a `build.py` that produces `<repository-name>.tar.gz` (or pass `package` explicitly)
- `README.md` / `LICENSE` in the repo root are uploaded automatically when present
- the SourceForge account (`sf_owner`) must have upload access to the project files

## Versioning

Callers can pin `@main` to always run the latest changes, or pin a major
version tag (e.g. `@v1`) to freeze on a stable release:

```bash
git tag v1 && git push origin v1
```

## Local development

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt     # Windows: .venv\Scripts\pip
# entrypoint.py reads INPUT_* env vars, see get_input() in entrypoint.py
```

---

## 使用说明（中文）

把本仓库当作 GitHub Action 使用：在你的插件仓库里放一个 workflow（如上例），
配置好 `SF_PASS` 密钥后，推送到 main 分支即可自动把 `build.py` 生成的
同名 `.tar.gz` 发布到 SourceForge：

- `version`：版本号（如 `1.2.3`，会自动去掉开头的 `v`）
- `sf_owner`：SourceForge 账号（如 `worm-holes`）
- `sf_repo`：SourceForge 项目名（如 `release-to-sf`）
- `sf_pass`：该账号的密码，务必通过 `secrets.SF_PASS` 传入，不要明文写在 workflow 里

SSH banner 阶段发生连接错误时会最多重试三次；认证和上传失败不会重试。

## License

[Apache-2.0](LICENSE)
