# FastAPI 在线文档压缩网站计划（PDF/DOCX，三档输出）

## 目标与范围
- **输入**：仅允许上传 `.pdf` 与 `.docx`。
- **输出**：对文档内图片进行压缩，生成 **3 个版本**（极致/适中/基础），并提供下载。
- **后端**：FastAPI。
- **前端**：Vanilla（不使用 React/Vue 等框架）。

## 关键技术路线
- **PDF 压缩**：调用系统依赖 **Ghostscript**（`gs`）对 PDF 进行重写（图片降采样/重编码、对象压缩）。
- **DOCX 压缩**：把 docx 当作 zip 解包，定位 `word/media/*` 图片，用 **Pillow** 按档位做 **降采样 + JPEG/WebP/PNG 重编码**，再回写并重新打包为 docx。
  - 对不可识别/矢量类（如 emf/wmf）保留原样，避免破坏文档。

## 压缩档位定义（默认建议，可在代码中集中配置）
- **极致**：偏最小体积
  - PDF：`-dPDFSETTINGS=/screen`，并显式设置彩色/灰度图分辨率到 ~96 dpi（可选）。
  - DOCX：图片最长边 ~1280px，JPEG 质量 ~45（PNG 尝试转 JPEG；透明 PNG 保留 PNG）。
- **适中**：均衡
  - PDF：`-dPDFSETTINGS=/ebook`（~150 dpi）。
  - DOCX：图片最长边 ~1920px，JPEG 质量 ~65。
- **基础**：轻度压缩
  - PDF：`-dPDFSETTINGS=/printer`（~300 dpi）。
  - DOCX：图片最长边 ~2560px，JPEG 质量 ~80。

## API 设计
- `GET /`：返回前端页面（`static/index.html`）。
- `POST /api/compress`：上传文件并创建任务
  - 入参：multipart `file`
  - 返回：`{ job_id, filename, input_type }`
- `GET /api/jobs/{job_id}`：查询任务状态
  - 返回：`{ status: queued|running|done|error, progress?, outputs?: [{level, size_bytes, download_url}] , error? }`
- `GET /api/jobs/{job_id}/download/{level}`：下载指定档位输出（`level in extreme|balanced|basic`）

## 后端实现细节
- **任务模型**：内存任务表（字典）+ 后台线程/`BackgroundTasks` 执行；中型并发下先不引入队列系统。
- **临时文件与清理**：每个任务在 `tmp/jobs/{job_id}/` 下存输入与三档输出，任务完成后保留一段时间（如 1 小时）并定时清理。
- **校验与安全**：
  - 严格检查扩展名与 MIME（不可信但可做初筛），最终以文件头判断（PDF `%PDF-`，DOCX 为 zip 且含 `word/document.xml`）。
  - 限制大小（按“中型”默认：100MB）与处理超时。

## 前端（Vanilla）页面交互
- 单页：选择文件 + 上传按钮 + 任务状态区域。
- 上传后显示：处理中进度（轮询 `GET /api/jobs/{id}`），完成后展示三档下载按钮与体积对比。

## 目录结构（建议）
- 后端与前端同仓：
  - `/home/ubuntu/app/main.py`：FastAPI 入口、路由、静态文件挂载
  - `/home/ubuntu/app/api.py`：`/api/*` 路由
  - `/home/ubuntu/app/services/pdf.py`：Ghostscript 调用与参数
  - `/home/ubuntu/app/services/docx.py`：docx 解包与图片重编码
  - `/home/ubuntu/app/services/jobs.py`：任务状态、目录、清理
  - `/home/ubuntu/app/static/index.html`：页面
  - `/home/ubuntu/app/static/app.js`：上传/轮询/渲染
  - `/home/ubuntu/app/static/styles.css`：样式
  - `/home/ubuntu/requirements.txt`：Python 依赖

## 数据流（示意）
```mermaid
sequenceDiagram
participant Browser
participant FastAPI
participant Worker

Browser->>FastAPI: POST /api/compress (pdf|docx)
FastAPI->>Worker: enqueue job(job_id)
FastAPI-->>Browser: {job_id}
loop poll
Browser->>FastAPI: GET /api/jobs/{job_id}
FastAPI-->>Browser: status/progress
end
Worker->>Worker: generate 3 outputs (extreme/balanced/basic)
Browser->>FastAPI: GET /api/jobs/{job_id}/download/{level}
FastAPI-->>Browser: file stream
```

## 系统依赖与运行方式
- **系统依赖**：安装 `ghostscript`（提供 `gs`）。
- Python 依赖：`fastapi`, `uvicorn[standard]`, `python-multipart`, `pillow` 等。
- 启动：`uvicorn app.main:app --host 0.0.0.0 --port 8000`。

## 验收标准
- 上传 pdf/docx 后，能在页面上看到任务状态。
- 任务完成后能下载 3 个版本，且文件可正常打开。
- 对非 pdf/docx 上传返回明确错误。
- 输出文件体积随档位递增（极致最小，基础最大，通常如此）。


