# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/lang/zh-CN/).

## [0.1.0] - 2026-12-14

### Added

- 完全本地的 OCR 应用，不依赖任何云 API 或 AccessKey。
- 自研模板匹配引擎：Otsu 二值化、长线清理、投影分割、词间距聚类、多字体模板匹配、大小写/数字上下文修正。
- 本地 Tesseract CLI 引擎：stdin/stdout 调用、语言包发现、TSV 解析、中文纯文本回退、超时控制。
- FastAPI Web 页面：模式/语言切换、拖拽上传、文本/逐行/字符三视图、复制/下载。
- `pocket-ocr` CLI，支持 `--mode`、`--lang`、`--json`。
- 图片校验：JPEG/PNG/BMP/WebP、10 MB、2400 万像素、EXIF 方向、透明背景处理。
- 单进程滑动窗口限流、安全响应头、错误映射、请求 ID。
- Dockerfile、docker-compose、非 root 用户、健康检查；镜像内置 Tesseract 与中英语言包。
- 41 个单元/API 测试，GitHub Actions CI（Python 3.9–3.12）。
- README、CONTRIBUTING、SECURITY、发布清单、Issue/PR 模板、Dependabot。

[0.1.0]: https://github.com/your-name/pocket-ocr/releases/tag/v0.1.0
