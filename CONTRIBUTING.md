# 贡献指南

谢谢你有兴趣改进 PocketOCR。这个项目刻意保持轻量和可读，改动不需要很大，但请尽量带上测试和清晰的说明。

## 开发环境

```bash
git clone https://github.com/your-name/pocket-ocr.git
cd pocket-ocr

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

不需要云 API 或 AccessKey。

### 只做模板引擎

不安装 Tesseract 也能开发「字母 / 数字」模式：

```bash
uvicorn pocket_ocr.api:app --reload
```

### 做通用文字模式

安装 Tesseract 与 `eng` / `chi_sim` 语言包，然后确认：

```bash
tesseract --version
tesseract --list-langs
```

如果程序没有自动找到，设置：

```bash
export TESSERACT_CMD=/path/to/tesseract
export TESSDATA_DIR=/path/to/tessdata
```

## 提交前检查

```bash
ruff check .
python -m unittest discover -s tests -t . -v
```

或者：

```bash
pytest
```

CI 会在 Python 3.9–3.12 上运行 lint 和测试。没有安装 Tesseract 时，真实 OCR 集成测试会自动跳过。

## 代码约定

- 保持核心路径无云服务依赖；
- 模板引擎输入是 `PIL.Image`，输出 `EngineOutput`；
- 新的图像算法要有可复现的测试图片，不要依赖网络图片；
- 不把用户图片、文件名或识别文本写进日志；
- Tesseract 子进程必须有超时和错误处理；
- 页面使用原生 DOM API，不引入前端框架或构建步骤；
- 不新增重量级模型依赖，除非在 PR 中说明体积和运行成本。

## 改进模板引擎

可以优先考虑：

1. **连通域分割**：改善紧贴字符；
2. **自动纠偏**：基于投影方差估计小角度旋转；
3. **更好的归一化**：保持宽高比、中心对齐、笔画粗细归一化；
4. **字体子集**：增加更多常见字体；
5. **上下文纠错**：数字串、大小写、常见单词；
6. **性能**：缓存模板矩阵，减少逐字分配。

注意：模板引擎的定位是“轻量、清晰印刷体”，不要为了个别字体把它变成不可维护的模型。

## Commit / PR

推荐使用清晰的 commit message：

```text
feat: add deskew preprocessing
fix: avoid false word spaces after narrow glyphs
docs: clarify Tesseract language pack setup
```

PR 请说明：

- 解决了什么问题；
- 如何验证；
- 是否改变 API / 配置 / 默认行为；
- 截图或识别前后对比（如果改了算法或页面）。

## 安全问题

不要用公开 Issue 报告安全问题，请走 [SECURITY.md](SECURITY.md) 中的私下渠道。
