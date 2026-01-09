# DocCompressorWeb (FastAPI + Vanilla)

仅支持上传 **PDF / DOCX**，后端生成三档压缩版本（**极致 / 适中 / 基础**）用于下载。

## 安装与运行（Ubuntu）

## 首次部署 vs 再次启动（你只需要跑哪些命令）

### 首次部署（第一次在这台服务器上安装）
需要依次执行：
- **步骤 1**：安装系统依赖
- **步骤 2**：创建虚拟环境并安装 Python 依赖
- **步骤 3**：启动服务

### 再次启动（不是第一次部署）
通常只需要执行 **步骤 3：启动服务**：

```bash
cd /home/ubuntu/doccompressorweb
. .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

什么时候需要重复执行“步骤 2”（重新安装 Python 依赖）：
- 你修改了 `requirements.txt`
- 你删除/重建了 `.venv`

什么时候需要重复执行“步骤 1”（系统依赖）：
- 你换了新服务器/新系统
- 你发现 `gs` 或 `zip` 等命令不存在（可用 `gs --version`、`zip -v` 检查）

### 1) 安装系统依赖

```bash
sudo apt-get update -y
sudo apt-get install -y ghostscript python3-venv zip
```

### 2) 创建虚拟环境并安装 Python 依赖

```bash
cd /home/ubuntu/doccompressorweb
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

### 3) 启动服务

```bash
cd /home/ubuntu/doccompressorweb
. .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 访问网址（打开你制作的小工具）
- **如果你在服务器本机浏览器打开**：`http://127.0.0.1:8000/`
- **如果你在自己电脑访问服务器上的网页**：`http://<服务器IP或域名>:8000/`

查看服务器 IP（示例）：`hostname -I`

## 停止服务 / 退出环境

### 停止网页服务（停止后网页将打不开）
- 如果你是在前台直接运行 `uvicorn ...`：
  - 在运行它的终端里按 `Ctrl + C` 停止
- 如果你不确定服务在哪个进程里：

```bash
sudo ss -ltnp | grep ':8000'
```

看到 `pid=xxxx` 后可停止（示例）：

```bash
kill xxxx
```

### 退出虚拟环境（不会自动停止已在运行的服务）
在同一个终端里执行：

```bash
deactivate
```

> 说明：只有当 **uvicorn 进程停止**（例如 `Ctrl+C` 或 `kill`）时，网页才会打不开；单纯 `deactivate` 只是退出当前 shell 的 Python 环境。

## 常见问题
- **前端提示“压缩失败”**：通常是后端没启动/已退出，或者 8000 端口无法访问。请确认 `uvicorn` 正在运行，并检查安全组/防火墙是否放行 8000。


## 接口
- `POST /api/compress`：multipart 上传 `file`，返回 `{ job_id, filename, input_type }`
- `GET /api/jobs/{job_id}`：查询任务状态与输出列表
- `GET /api/jobs/{job_id}/download/{level}`：下载输出（`level=extreme|balanced|basic`）


