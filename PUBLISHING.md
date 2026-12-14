# 发布到 GitHub 的维护者清单

这份清单面向仓库所有者。第一次发布大约需要 10 分钟。

## 1. 替换占位符

本项目有意使用 `your-name` 作为 GitHub 用户名占位符。发布前全局搜索并替换：

```powershell
Get-ChildItem -Recurse -File | Select-String -Pattern "your-name"
```

至少涉及：

- `README.md` 中的 clone 地址和徽章链接；
- `pyproject.toml` 的 `[project.urls]`；
- `.github/ISSUE_TEMPLATE/config.yml` 的安全报告链接；
- `SECURITY.md` 的安全报告链接；
- `CHANGELOG.md` 的 release 链接。

如果仓库名也改了（例如 `local-ocr`），一并替换 URL 中的 `pocket-ocr`。Python 包名 `pocket_ocr` 可以保持不变。

## 2. 检查没有临时文件

```powershell
git status --short
Get-ChildItem -Force | Where-Object { $_.Name -like ".env*" }
```

只应该提交 `.env.example`，不要提交 `.env`、`.venv/`、`.scratch/`、`__pycache__/`。

## 3. 初始化 Git 并提交

```powershell
git init -b main
git add .
git status
git commit -m "feat: initial release"
```

## 4. 创建 GitHub 仓库

### 方式 A：GitHub CLI

```powershell
gh auth login
gh repo create pocket-ocr --public --source=. --remote=origin --push
```

### 方式 B：网页创建

1. 打开 <https://github.com/new>；
2. Repository name 填 `pocket-ocr`；
3. 选择 Public；
4. **不要**勾选初始化 README / .gitignore / License（本地已有）；
5. 创建后执行：

```powershell
git remote add origin https://github.com/<你的用户名>/pocket-ocr.git
git push -u origin main
```

## 5. 仓库设置

在 **About** 区域填写：

- Description：`完全本地的轻量 OCR：中英文文字 + 自研字母模板，不调用云 API。`
- Website：你的在线 Demo（可选）；
- Topics：`ocr` `offline` `text-recognition` `template-matching` `fastapi` `python` `docker` `tesseract` `computer-vision`

建议开启：

- Issues；
- Discussions（可选）；
- Dependabot alerts / security updates；
- Actions；
- Branch protection：要求 PR 通过 CI 再合并。

Social preview 可以使用 `docs/preview.png`；它是效果示意，建议之后换成真实页面截图。

## 6. 创建第一个 Release

```powershell
git tag -a v0.1.0 -m "v0.1.0"
git push origin v0.1.0
```

在 GitHub 的 **Releases → Draft a new release** 中选择 `v0.1.0`，把 `CHANGELOG.md` 的 `0.1.0` 段落粘贴进去。

## 7. 发布后验证

- [ ] README 图片正常显示；
- [ ] Actions 里 CI 全绿（Python 3.9–3.12）；
- [ ] 按 README 的 Docker 命令可以启动；
- [ ] 页面显示「本地 Tesseract 已就绪」或正确回退到模板；
- [ ] 上传 `examples/sample.png` 可以识别；
- [ ] 安全报告链接指向正确的仓库；
- [ ] 没有提交 `.env` 或用户图片。

## 8. 可选：在线 Demo

如果部署公开 Demo：

- 限制容器 CPU / 内存；
- 在网关层限制请求体和并发；
- 设置较低的 `RATE_LIMIT_PER_MINUTE`；
- 不需要任何云端密钥；
- 仍然要考虑 OCR 任务对 CPU 的消耗。

如果不打算承担公开计算资源，可以只在 README 放本地运行说明，不提供在线 Demo。
