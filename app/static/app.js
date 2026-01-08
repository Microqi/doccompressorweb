const $ = (sel) => document.querySelector(sel);

function fmtBytes(n) {
  if (typeof n !== "number" || !isFinite(n)) return "-";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  let v = n;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

function parseLevelLabel(level) {
  const m = { extreme: "极致", balanced: "适中", basic: "基础" };
  return m[level] || level;
}

function setStatus(msg) {
  const el = $("#status");
  el.hidden = false;
  el.textContent = msg;
}

function setMeta(text) {
  const el = $("#meta");
  el.hidden = false;
  el.textContent = text;
}

function setProgress(pct) {
  const wrap = $("#progressWrap");
  wrap.hidden = false;
  const v = Math.max(0, Math.min(100, Number(pct) || 0));
  $("#progressBar").value = v;
  $("#progressText").textContent = `${v}%`;
}

function setOutputs(list, originalSize) {
  const el = $("#outputs");
  el.hidden = false;
  el.innerHTML = "";
  for (const o of list || []) {
    const row = document.createElement("div");
    row.className = "outputRow";
    const left = document.createElement("div");
    const reduction =
      typeof originalSize === "number" && originalSize > 0 && typeof o.size_bytes === "number"
        ? `${Math.max(0, (1 - o.size_bytes / originalSize) * 100).toFixed(1)}%`
        : null;
    left.textContent = `${parseLevelLabel(o.level)} · ${fmtBytes(o.size_bytes)}${reduction ? `（减少 ${reduction}）` : ""}`;
    const a = document.createElement("a");
    a.href = o.download_url;
    a.textContent = "下载";
    a.setAttribute("download", o.filename || "");
    row.appendChild(left);
    row.appendChild(a);
    el.appendChild(row);
  }
}

async function poll(jobId, originalSize) {
  while (true) {
    const res = await fetch(`/api/jobs/${jobId}`);
    const text = await res.text();
    let data = {};
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text || "Invalid response" };
    }
    if (!res.ok) throw new Error(data?.detail || "查询失败");

    if (data.status === "error") {
      setStatus(`失败：${data.error || "unknown error"}`);
      return;
    }
    if (data.status === "done") {
      setProgress(100);
      setStatus("完成：请选择下载档位。");
      setOutputs(data.outputs, originalSize);
      return;
    }

    setProgress(data.progress || 0);
    setStatus(`处理中：${data.status}（${data.progress || 0}%）`);
    await new Promise((r) => setTimeout(r, 1000));
  }
}

$("#uploadForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const file = $("#fileInput").files[0];
  if (!file) {
    setStatus("请选择 .pdf 或 .docx 文件");
    return;
  }

  $("#outputs").hidden = true;
  $("#uploadBtn").disabled = true;
  try {
    setMeta(`文件：${file.name} · ${fmtBytes(file.size)}`);
    setProgress(0);
    setStatus("上传中...");
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch("/api/compress", { method: "POST", body: fd });
    const text = await res.text();
    let data = {};
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text || "Invalid response" };
    }
    if (!res.ok) throw new Error(data?.detail || "上传失败");

    setStatus(`已创建任务：${data.job_id}，开始压缩...`);
    await poll(data.job_id, file.size);
  } catch (err) {
    setStatus(`失败：${err?.message || String(err)}`);
  } finally {
    $("#uploadBtn").disabled = false;
  }
});


