# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | ✅ |

## Reporting a vulnerability

请通过 GitHub 的私有安全报告渠道提交：

<https://github.com/your-name/pocket-ocr/security/advisories/new>

如果该入口暂不可用，请先创建一个**不含敏感细节**的 Issue，说明希望建立私密联系，维护者会跟进。

报告中请包含：

- 受影响的版本 / commit；
- 复现步骤和影响范围；
- 建议的修复方向（如果有）。

请不要包含：

- 真实用户图片、身份信息或识别文本；
- 可直接利用的生产环境地址；
- 任何密钥（本项目本身不需要密钥，但你的部署环境可能有）。

## 响应目标

- 3 个工作日内确认收到；
- 7 个工作日内给出初步判断；
- 修复发布后，在 CHANGELOG 中致谢（如果你愿意）。

这是一个个人/社区项目，没有漏洞赏金计划。

## 部署者注意事项

- 公网部署时在网关层限制请求体大小和并发；
- 设置容器 CPU / 内存限额，防止 OCR 任务耗尽资源；
- 保持 Tesseract 和系统库更新；
- 不要把未使用的调试端口暴露到公网；
- 如果前面有可信反向代理，才启用 `TRUST_PROXY_HEADERS=true`；
- 图片默认不落盘，但请自行确认服务器日志、反向代理和监控不会记录请求体。
