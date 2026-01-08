# DocCompressorWeb (FastAPI + Vanilla)

仅支持上传 **PDF / DOCX**，后端生成三档压缩版本（**极致 / 适中 / 基础**）用于下载。

## 安装与运行（Ubuntu）

### 1) 安装系统依赖

```bash
sudo apt-get update -y
sudo apt-get install -y ghostscript python3-venv zip
```

### 2) 创建虚拟环境并安装 Python 依赖

```bash
cd /home/ubuntu
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

### 3) 启动服务

**重要**：后端需要持续运行，不能只启动一次就关闭。关闭终端或 SSH 会话会导致服务停止。

#### 方式一：使用 systemd（推荐，开机自启）

创建 systemd 服务文件：

```bash
sudo nano /etc/systemd/system/doccompressor.service
```

写入以下内容（注意替换 `/home/ubuntu` 为你的实际路径）：

```ini
[Unit]
Description=DocCompressorWeb FastAPI Service
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu
Environment="PATH=/home/ubuntu/.venv/bin"
ExecStart=/home/ubuntu/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

启用并启动服务：

```bash
sudo systemctl daemon-reload
sudo systemctl enable doccompressor.service
sudo systemctl start doccompressor.service
```

查看状态：`sudo systemctl status doccompressor.service`  
查看日志：`sudo journalctl -u doccompressor.service -f`  
停止服务：`sudo systemctl stop doccompressor.service`

#### 方式二：使用 nohup（简单，但需手动启动）

```bash
cd /home/ubuntu
. .venv/bin/activate
nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 > /tmp/doccompressor.log 2>&1 &
```

查看日志：`tail -f /tmp/doccompressor.log`  
停止：找到进程 ID（`ps aux | grep uvicorn`）后执行 `kill <PID>`

#### 方式三：使用 screen 或 tmux（适合临时测试）

```bash
# 使用 screen
screen -S doccompressor
cd /home/ubuntu
. .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
# 按 Ctrl+A 然后按 D 退出 screen（服务继续运行）

# 重新连接：screen -r doccompressor
```

打开页面：`http://<server>:8000/`

## 常见问题
- **前端提示“压缩失败”**：通常是后端没启动或已退出。请在服务器上确认 `uvicorn` 正在运行，并且 8000 端口可访问。
- **每次都要手动启动吗**：如果使用 systemd（方式一），服务会在开机时自动启动，无需手动操作。


## 接口
- `POST /api/compress`：multipart 上传 `file`，返回 `{ job_id, filename, input_type }`
- `GET /api/jobs/{job_id}`：查询任务状态与输出列表
- `GET /api/jobs/{job_id}/download/{level}`：下载输出（`level=extreme|balanced|basic`）


