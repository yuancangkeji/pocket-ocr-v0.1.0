<div align="center">

# PocketOCR · 本地文字识别

**图片里的文字，现在可以复制了。**

完全本地 · 不调用云 API · 无需 AccessKey · 轻量可自托管

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-E75F2B.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](Dockerfile)

[快速开始](#-快速开始) · [两种引擎](#-两种引擎) · [API](#-api) · [部署](#-部署到公网) · [限制](#-限制与取舍)

</div>

![PocketOCR 识别效果示意](docs/preview.png)

> 上图是识别效果示意（设计稿），实际以运行页面为准。示例图片由项目自己生成，随仓库提供。

## 这个项目是什么？

PocketOCR 是一个**不调用云端 OCR API** 的轻量文字识别项目：

- 上传截图、票据、扫描件，提取可复制的文字；
- 中英文段落交给本机 **Tesseract**；
- 清晰的印刷拉丁字母、数字和常用符号交给**自研模板匹配引擎**；
- 没有 API Key、没有账号、没有按次计费；
- 附带 Web 页面、CLI、Docker、HTTP API、测试和 GitHub Actions。

它适合：

- 想快速给内部工具加一个「图片转文字」入口；
- 学习 OCR 的预处理、二值化、字符分割和模板匹配；
- 在离线或内网环境处理敏感截图；
- 作为一个轻量 FastAPI + Pillow/NumPy 项目二次开发。

> **“不调用 API”** 指运行时不请求任何云端识别服务。项目仍然提供一个本地 HTTP API 供页面和脚本调用；Tesseract 也是运行在本机的本地程序。

## ✨ 特性

| | |
|---|---|
| 🔒 **完全本地** | 图片只在内存中处理，不上传，不保存 |
| 🔤 **两种引擎** | 本地 Tesseract 识别中英文段落；自研模板引擎识别字母/数字 |
| 🧠 **自己实现的部分** | Otsu 二值化、投影分割、词间距聚类、模板归一化与匹配、置信度与数字上下文修正 |
| 🚫 **零密钥** | 不需要阿里云/百度/腾讯等任何 API Key |
| 🖥️ **开箱即用** | Docker 镜像内置 Tesseract、中英文语言包和字体 |
| 🧰 **多种入口** | Web 页面、`pocket-ocr` 命令行、`POST /api/ocr` |
| 🧪 **可验证** | 41 个测试；没有 Tesseract 时仍可测试模板引擎 |
| 🐳 **可自托管** | 非 root 容器、健康检查、超时、限流、输入校验 |

## 🧭 两种引擎

| 引擎 | 适合 | 依赖 | 输出 |
|---|---|---|---|
| **Tesseract** | 中英文段落、票据、截图、多行文字 | 本机 `tesseract` 可执行文件 + `eng`/`chi_sim` 语言包 | 文本、逐行结果；可用时提供逐字置信度/坐标 |
| **Template（自研）** | 清晰的印刷 A–Z、a–z、0–9 和常用符号 | Pillow + NumPy + 系统字体 | 文本、逐行结果、逐字框和置信度 |

页面里的模式：

- **自动**：检测到可用的 Tesseract 就用 Tesseract，否则使用模板引擎；
- **通用文字**：强制使用 Tesseract，支持 `eng`、`chi_sim`、`chi_sim+eng`；
- **字母 / 数字**：强制使用模板引擎，不依赖 Tesseract。

> 模板引擎不是通用中文 OCR。中文、手写体、复杂背景、倾斜或字符粘连的图片请使用 Tesseract 模式。

### 自研模板引擎怎么做？

不是调用现成 OCR，也不是训练大模型，而是一条可读的传统视觉流水线：

```text
图片
  → 灰度 / 自动对比度
  → Otsu 二值化（自动处理深底浅字）
  → 去除长横线/竖线等版面元素
  → 水平投影切行
  → 垂直投影切字符
  → 字符归一化为 32×32
  → 与多字体模板做余弦相似度匹配
  → 大小写/数字上下文修正
  → 词间距聚类 + 置信度
  → 文本 / 逐行 / 逐字结果
```

模板来自系统字体在运行时渲染出的字形，不随项目打包字体文件。Docker 镜像会安装 DejaVu 与 Liberation 字体；本地可以通过 `OCR_FONT_PATHS` 增加字体。

## 🚀 快速开始

### 方式一：Docker（推荐，含 Tesseract）

需要 Docker 与 Docker Compose。

```bash
git clone https://github.com/your-name/pocket-ocr.git
cd pocket-ocr
docker compose up --build
```

打开 <http://localhost:8000>。

镜像内已经安装：

- Tesseract 5
- `eng` 与 `chi_sim` 语言数据
- DejaVu / Liberation 字体

### 方式二：本地 Python（字母/数字模式，无需 Tesseract）

需要 Python 3.9+。

```bash
git clone https://github.com/your-name/pocket-ocr.git
cd pocket-ocr

python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m uvicorn pocket_ocr.api:app --reload

# macOS / Linux
# source .venv/bin/activate
# pip install -e .
# uvicorn pocket_ocr.api:app --reload
```

打开 <http://127.0.0.1:8000>，选择「字母 / 数字」模式即可。没有安装 Tesseract 时，「自动」模式也会回退到模板引擎。

> Linux 最小系统可能没有字体；安装 `fonts-dejavu-core`，或通过 `OCR_FONT_PATHS` 指向一个 TTF/TTC 字体。

### 方式三：本地 Python + Tesseract（完整中英文）

先安装 Tesseract 和语言包：

- **Windows**：[UB Mannheim 安装包](https://github.com/UB-Mannheim/tesseract/wiki)，安装时勾选 English 与 Chinese (Simplified) 语言数据。
- **macOS**：`brew install tesseract tesseract-lang`
- **Ubuntu / Debian**：

```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-chi-sim fonts-dejavu-core
```

验证：

```bash
tesseract --version
tesseract --list-langs
# 应看到 eng、chi_sim
```

如果 `tesseract` 不在 PATH 中，或者语言包不在默认目录：

```dotenv
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
TESSDATA_DIR=C:\Program Files\Tesseract-OCR\tessdata
```

然后照常启动：

```bash
pip install -e .
uvicorn pocket_ocr.api:app --reload
```

页面右上角/顶部提示会显示 **本地 Tesseract 已就绪**。

### 示例自动演示

```text
http://127.0.0.1:8000/?sample=1
```

会自动加载 `examples/sample.png` 并执行识别。

## 🖥️ Web 页面

- 拖拽、点击或粘贴图片；
- 模式切换（自动 / 通用文字 / 字母数字）；
- 语言选择（自动 / 中英混合 / 中文 / English）；
- 文本、逐行、字符三个结果视图；
- 复制全文、下载 `.txt`；
- 显示引擎、耗时、字符数、行数、置信度与警告；
- 图片只在浏览器和本机服务之间传输，不写入应用磁盘。

## ⌨️ 命令行

```bash
# 自动选择引擎
pocket-ocr examples/sample.png

# 强制使用自研字母模板
pocket-ocr examples/sample.png --mode glyphs --json

# 使用本地 Tesseract 识别中英文
pocket-ocr examples/sample.png --mode text --lang chi_sim+eng

# 仅英文
pocket-ocr examples/sample.png --mode text --lang eng
```

## 🔌 API

### `GET /api/health`

```json
{
  "status": "ok",
  "version": "0.1.0",
  "engine_default": "text",
  "tesseract": {
    "available": true,
    "version": "tesseract 5.x.x",
    "languages": ["chi_sim", "eng"],
    "reason": ""
  },
  "template": {
    "available": true,
    "fonts": 4,
    "charset_size": 87,
    "reason": ""
  },
  "max_image_bytes": 10485760
}
```

### `POST /api/ocr`

请求体是**图片原始字节**，不是 multipart 表单。

查询参数：

| 参数 | 默认 | 说明 |
|---|---|---|
| `mode` | `auto` | `auto` / `text` / `glyphs` |
| `lang` | `auto` | `auto` / `eng` / `chi_sim` / `chi_sim+eng` |
| `filename` | `upload.png` | 仅用于结果展示，会被安全清洗 |

```bash
curl -X POST "http://127.0.0.1:8000/api/ocr?mode=text&lang=chi_sim+eng&filename=note.png" \
  -H "Content-Type: image/png" \
  --data-binary "@examples/sample.png"
```

PowerShell：

```powershell
$body = [IO.File]::ReadAllBytes("examples/sample.png")
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/ocr?mode=text&lang=chi_sim+eng" `
  -Method Post `
  -ContentType "image/png" `
  -Body $body | ConvertTo-Json -Depth 6
```

响应示例（省略部分字段）：

```json
{
  "engine": "tesseract",
  "mode": "text",
  "lang": "chi_sim+eng",
  "text": "HELLO WORLD\nINVOICE 2026",
  "lines": [
    {
      "text": "HELLO WORLD",
      "confidence": 92.0,
      "box": { "x": 242, "y": 230, "width": 706, "height": 70 },
      "chars": []
    }
  ],
  "width": 1400,
  "height": 900,
  "warnings": [],
  "elapsed_ms": 412,
  "request_id": "a1b2c3d4e5f6",
  "created_at": "2026-12-14T08:00:00Z",
  "filename": "note.png"
}
```

`glyphs` 模式下，`lines[].chars` 会包含逐字结果：

```json
{
  "char": "A",
  "confidence": 93.2,
  "box": { "x": 120, "y": 80, "width": 34, "height": 42 },
  "alternatives": [
    { "char": "4", "confidence": 4.1 }
  ]
}
```

### 错误格式

```json
{
  "error": {
    "code": "IMAGE_TOO_LARGE",
    "message": "图片不能超过 10 MB",
    "request_id": "a1b2c3d4e5f6"
  }
}
```

| HTTP | `code` | 含义 |
|---|---|---|
| 400 | `INVALID_REQUEST` | Content-Length 等请求头不合法 |
| 413 | `IMAGE_TOO_LARGE` | 超过大小或像素限制 |
| 415 | `UNSUPPORTED_IMAGE` / `INVALID_IMAGE` | 格式不支持或文件损坏 |
| 415 | `UNSUPPORTED_CONTENT_TYPE` | 请求 Content-Type 不是图片 |
| 422 | `IMAGE_TOO_SMALL` / `INVALID_MODE` | 图片过小或模式不合法 |
| 429 | `RATE_LIMITED` | 触发进程内限流 |
| 500 | `TESSERACT_ERROR` | Tesseract 执行失败 |
| 503 | `TESSERACT_UNAVAILABLE` | 未安装 Tesseract 或缺少语言包 |
| 503 | `GLYPH_ENGINE_UNAVAILABLE` | 没有可用字体 |
| 504 | `OCR_TIMEOUT` | 识别超时 |

### 输入限制

- 格式：JPEG / PNG / BMP / WebP（静态图片）
- 默认大小：≤ 10 MB
- 默认像素：≤ 2400 万
- 最小尺寸：8×8
- 请求体方式：`application/octet-stream` 或 `image/*`

## ⚙️ 配置项

所有配置都通过环境变量或 `.env` 读取。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `TESSERACT_CMD` | 自动查找 | Tesseract 可执行文件路径 |
| `TESSDATA_DIR` | 自动查找 | 包含语言包的 `tessdata` 目录 |
| `OCR_FONT_PATHS` | 空 | 模板引擎额外字体路径；Windows 用 `;`，Linux/macOS 用 `:` 分隔 |
| `TESSERACT_PSM` | `6` | 页面分割模式；`6` 适合截图/单块文本，`3` 适合复杂版面 |
| `MAX_IMAGE_MB` | `10` | 最大上传大小 |
| `MAX_IMAGE_PIXELS` | `24000000` | 最大像素数 |
| `PROCESSING_MAX_SIDE` | `3200` | 送入识别前缩放的最大边长 |
| `OCR_TIMEOUT_SECONDS` | `25` | 单次本地识别超时 |
| `RATE_LIMIT_PER_MINUTE` | `20` | 每 IP 每分钟请求数；`0` 关闭 |
| `TRUST_PROXY_HEADERS` | `false` | 仅在可信反向代理后读取 `X-Forwarded-For` |
| `CORS_ORIGINS` | 空 | 允许跨域的 Origin，逗号分隔 |
| `LOG_LEVEL` | `INFO` | Python 日志级别 |

> 限流是单进程内存限流。多 worker / 多实例部署时，请在 Nginx、网关或 WAF 层再加一层限流。

## 🐳 Docker

```bash
# 构建（会把 Tesseract 与语言包装进镜像）
docker build -t pocket-ocr:local .

# 运行
docker run --rm -p 8000:8000 pocket-ocr:local
```

镜像使用 `python:3.12-slim`，以非 root 用户运行，内置 `HEALTHCHECK`。Tesseract 在镜像内执行，不会访问云端。

## 🌍 部署到公网

任何支持 Docker 的平台都可以：VPS、Render、Railway、Fly.io、阿里云 ECS / ACK。

上线建议：

1. 公网部署前设置较低的 `RATE_LIMIT_PER_MINUTE`；
2. 在 Nginx / 网关层限制请求体大小和并发；
3. 给容器设置 CPU / 内存限额，避免大图或 OCR 任务拖垮实例；
4. 反代后才启用 `TRUST_PROXY_HEADERS=true`；
5. 启用 HTTPS；
6. 如果不需要公开 Demo，建议只在内网使用——OCR 是 CPU 密集型任务，公开接口容易被刷。

> 本项目没有云端调用费用，但会消耗服务器 CPU。超大图片、高并发和旧版 Tesseract 都可能让单次识别变慢；请在网关层做限制。

## 🧱 项目结构

```text
.
├── src/pocket_ocr/
│   ├── api.py               # FastAPI、上传、错误处理、安全头
│   ├── config.py            # 环境变量配置
│   ├── imaging.py           # 图片解码/校验/EXIF/透明背景处理
│   ├── template_engine.py   # 自研二值化、分割、模板匹配、置信度
│   ├── tesseract_engine.py  # 本地 Tesseract CLI + TSV/纯文本解析
│   ├── service.py           # 引擎选择与结果编排
│   ├── ratelimit.py         # 单进程滑动窗口限流
│   ├── cli.py               # 命令行入口
│   └── web/                 # 原生 HTML / CSS / JS
├── tests/                   # 41 个测试
├── examples/sample.png      # 项目生成的示例票据
├── docs/preview.png         # README 效果示意
├── Dockerfile
├── docker-compose.yml
└── .github/workflows/ci.yml
```

## 🧪 开发与测试

```bash
pip install -e ".[dev]"

# 不依赖云服务；没有 Tesseract 时集成测试会自动跳过
python -m unittest discover -s tests -t . -v

# 也可以使用 pytest
pytest

# 代码检查
ruff check .

# 可选自动格式化
ruff format .
```

CI 会在 Python 3.9 / 3.10 / 3.11 / 3.12 上运行 lint 和测试，并在 push 到 main 时构建 Docker 镜像。

## ⚠️ 限制与取舍

### 模板引擎

- 只支持拉丁字母、数字和少量符号，**不支持中文**；
- 对无衬线字体、清晰的大写字母和数字最稳；小写、衬线字体、倾斜、手写、艺术字、粘连字符和复杂背景可能混淆；
- 针对清晰、端正的印刷体；对倾斜、手写、艺术字、粘连字符、复杂背景不稳定；
- 字符分割依赖竖直投影，字符紧贴时可能合并；
- 置信度来自模板相似度的相对分布，低置信度时应人工复核；
- 不包含语言模型，不会自动纠正拼写。

### Tesseract

- 识别质量取决于 Tesseract 版本、语言包和图片质量；
- 某些旧版本/中文语言包在 TSV 模式下不返回字符坐标，本项目会自动回退为纯文本，并给出提示；
- 首次安装需要联网下载安装包/语言数据；安装完成后可以离线运行；
- 手写体、复杂表格、竖排文字不是它的强项。

### 为什么不用 PaddleOCR / EasyOCR？

它们通常更准，但依赖更重（模型下载、ONNX/PyTorch、较大镜像）。PocketOCR 的目标是**轻量、可读、离线、零密钥**，而不是追求最高准确率。

## ❓ 常见问题

<details>
<summary><strong>真的完全不需要 API Key 吗？</strong></summary>

是的。运行时不调用任何云端识别 API，也没有 AccessKey/Token 配置。页面只请求本机的 `/api/ocr`；Tesseract 是本机可执行文件。
</details>

<details>
<summary><strong>没有安装 Tesseract 能用吗？</strong></summary>

可以，使用「字母 / 数字」模式。自动模式检测不到 Tesseract 时也会回退到模板引擎。中文需要 Tesseract + `chi_sim` 语言包。
</details>

<details>
<summary><strong>图片会被保存吗？</strong></summary>

不会。应用在内存中读取图片；Tesseract 通过 stdin/stdout 处理 PNG 字节，不创建上传文件。浏览器预览使用本地 Object URL。
</details>

<details>
<summary><strong>为什么 Tesseract 模式有时没有逐字置信度？</strong></summary>

中文 TSV/hOCR 在部分 Tesseract 版本中可能不返回字符框。项目会回退到纯文本，因此只有文本和逐行结果，没有逐字坐标。
</details>

<details>
<summary><strong>能识别中文吗？</strong></summary>

通用文字模式可以，需安装 Tesseract 与 `chi_sim` 语言包。Docker 镜像已包含。模板模式只支持拉丁字符。
</details>

<details>
<summary><strong>能识别 PDF 吗？</strong></summary>

当前只接收图片。可以先把 PDF 页面渲染成 PNG，再上传。
</details>

<details>
<summary><strong>可以商用吗？</strong></summary>

代码以 MIT 协议开源。Tesseract、字体和语言数据有各自的许可证，商用前请分别确认。项目不提供任何识别准确率保证。
</details>

## 🗺️ Roadmap

- [x] Web 上传、文本/逐行/字符视图、复制/下载
- [x] Tesseract 本地引擎 + 中文语言包
- [x] 自研模板匹配引擎（字母/数字）
- [x] Docker、CLI、API、测试、CI
- [ ] 自动纠偏（deskew）
- [ ] 连通域分割，改善粘连字符
- [ ] 用户词典与简单语言模型纠错
- [ ] PDF / 多页图片
- [ ] 批量识别
- [ ] 可选 PaddleOCR / EasyOCR Provider

欢迎开 Issue 或 PR。参与前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 🔐 安全

- 不需要任何云端密钥；
- 默认不落盘处理图片；
- 有输入大小/像素限制、进程超时、限流和安全响应头；
- 公网部署前请阅读[部署到公网](#-部署到公网)，并在网关层限制资源。

发现安全问题请通过 [SECURITY.md](SECURITY.md) 中的私下渠道报告。

## 📄 License

[MIT](LICENSE) © 2026 PocketOCR contributors

---

<div align="center">
<sub>Built with FastAPI, Pillow, NumPy, and a local Tesseract.</sub>
</div>

## English

PocketOCR is a small, offline OCR app for text and printed Latin letters. It
uses a local Tesseract binary for general Chinese/English text and a
from-scratch template-matching engine for clean printed letters, digits, and
symbols. No cloud API, no API key, no image upload to a third party.

```bash
docker compose up --build
# open http://localhost:8000
```

For local Python without Tesseract, the letter/digit mode still works. See the
Chinese sections above for Tesseract installation, configuration, API details,
and deployment notes.
