# 海光 DCU BW (gfx936, 64GB) 远程实例连接与操作清单

本文档旨在供协作者或其他 AI Agent 直接接管、连接并操作国家超算互联网（SCNet）郑州区的 **海光 DCU BW (gfx936, 64GB)** 实例。

---

## 1. 硬件与环境信息

| 配置项 | 详细信息 |
| :--- | :--- |
| **云平台与区域** | 国家超算互联网 (SCNet) · 华中一区【郑州 / zzhpc】 |
| **平台账号** | `xdzs2026_b0113` |
| **加速卡型号** | 1 × Hygon DCU BW (`gfx936:sramecc+:xnack-`) |
| **显存容量** | **64GB HBM2** |
| **系统与软件栈** | Ubuntu 22.04 LTS / Python 3.10.16 |
| **驱动与工具链** | DTK 25.04 (`/opt/dtk -> /opt/dtk-25.04`) / HIP 6.1.25065 |
| **深度学习框架** | PyTorch 2.4.1 (ROCm 适配版) |
| **持久化存储** | 主目录 (450GB NFS): `/public/home/xdzs2026_b0113`<br>共享目录 (50GB): `/public/share/xdzs2026_b0113` |
| **典型项目路径** | 基准与评测代码: `/root/第一题_4/code`<br>参赛交付物目录: `/root/team_submission` |

---

## 2. 连接架构说明

由于超算互联网郑州区容器实例安全组限制，**不提供外网原生 TCP SSH 直连**，而是提供 HTTP 反向代理（“自定义服务端口”映射到容器内端口）。

我们采用轻量化高吞吐的代理通信机制：
1. **容器端**：运行一个 Python 原生多线程 HTTP Agent，监听在 `0.0.0.0:8888`，支持命令执行（JSON RPC）、流式文件上传（tar.gz）、文件下载；
2. **反向代理网关**：超算互联网分配给容器自定义服务端口的公网 URL；
3. **本地客户端**：Mac 端脚本 `/Users/renfate/Desktop/先导杯/tools/remote_cli.py`，免装额外依赖（纯 Python 标准库 urllib/json/tarfile 实现）。

### 当前网关反向代理 URL
```text
https://zzhpc.scnet.cn:65051/ai-forward/254238b9b1f042bab6ec7b209cff77b8a0008888/
```
> **注意（实例重建时）**：若在控制台重新创建或更换了容器实例，需在「实例详情 -> 自定义服务端口（8888）」复制新的公网 URL，更新至本地脚本 `/Users/renfate/Desktop/先导杯/tools/remote_cli.py` 第 10 行的 `REMOTE_URL`。

---

## 3. 本地客户端工具（Mac 端直接调用）

客户端脚本位置：`/Users/renfate/Desktop/先导杯/tools/remote_cli.py`

### 3.1 测试实例连通性 (`ping`)
```bash
/Users/renfate/Desktop/先导杯/tools/remote_cli.py ping
```
*正常响应输出：*
```text
Pong: {'status': 'ready', 'pid': 1234}
```

### 3.2 远程执行命令 (`exec`)
```bash
# 查看 DCU 驱动与卡状态
/Users/renfate/Desktop/先导杯/tools/remote_cli.py exec "rocm-smi"

# 检查编译环境与版本
/Users/renfate/Desktop/先导杯/tools/remote_cli.py exec "hipcc --version && python3 -c 'import torch; print(torch.__version__, torch.cuda.is_available())'"

# 运行评测脚本
/Users/renfate/Desktop/先导杯/tools/remote_cli.py exec "cd /root/team_submission && bash run.sh --formal --reference-dir data"
```

### 3.3 本地向容器上传文件或目录 (`upload`)
```bash
# 语法: remote_cli.py upload <本地路径> <远端目标目录>
# 示例：将本地最新代码上传至容器
/Users/renfate/Desktop/先导杯/tools/remote_cli.py upload /Users/renfate/Desktop/先导杯/CSCC/problem-1/code /root/team_submission
```

### 3.4 从容器下载结果或产物 (`download`)
```bash
# 语法: remote_cli.py download <远端文件路径> <本地保存路径>
# 示例：下载评测生成的日志或结果 json
/Users/renfate/Desktop/先导杯/tools/remote_cli.py download /root/team_submission/results/formal_eval_latest.json ./formal_eval_latest.json
```

---

## 4. 容器端 Agent 快速拉起 / 故障恢复

如果本地执行 `remote_cli.py ping` 返回：
`Ping failed: HTTP Error 502: Bad Gateway`
说明**容器内监听 8888 端口的 Python Agent 未运行**（容器曾被停止、休眠或重启）。

### 恢复步骤（5 秒完成）：
1. 在网页端登录超算互联网控制台（华中一区【郑州】），确认该容器实例处于 **运行中**；
2. 点击容器的 **「命令行 E-Shell」** 进入终端；
3. 复制并执行以下单行命令（自动终止旧进程、写入脚本并后台运行）：

```bash
fuser -k 8888/tcp 2>/dev/null; pkill -9 -f agent8888 2>/dev/null; echo aW1wb3J0IGh0dHAuc2VydmVyLCBzdWJwcm9jZXNzLCBqc29uLCB0YXJmaWxlLCBpbywgb3MsIHVybGxpYi5wYXJzZQoKY2xhc3MgSChodHRwLnNlcnZlci5CYXNlSFRUUFJlcXVlc3RIYW5kbGVyKToKICAgIGRlZiBkb19HRVQoc2VsZik6CiAgICAgICAgcSA9IHVybGxpYi5wYXJzZS5wYXJzZV9xcyh1cmxsaWIucGFyc2UudXJscGFyc2Uoc2VsZi5wYXRoKS5xdWVyeSkKICAgICAgICBpZiAnZG93bmxvYWQnIGluIHNlbGYucGF0aDoKICAgICAgICAgICAgcCA9IHEuZ2V0KCdwYXRoJywgWycnXSlbMF0KICAgICAgICAgICAgaWYgb3MucGF0aC5leGlzdHMocCk6CiAgICAgICAgICAgICAgICBzZWxmLnNlbmRfcmVzcG9uc2UoMjAwKQogICAgICAgICAgICAgICAgc2VsZi5lbmRfaGVhZGVycygpCiAgICAgICAgICAgICAgICBzZWxmLndmaWxlLndyaXRlKG9wZW4ocCwgJ3JiJykucmVhZCgpKQogICAgICAgICAgICBlbHNlOgogICAgICAgICAgICAgICAgc2VsZi5zZW5kX3Jlc3BvbnNlKDQwNCkKICAgICAgICAgICAgICAgIHNlbGYuZW5kX2hlYWRlcnMoKQogICAgICAgIGVsc2U6CiAgICAgICAgICAgIHNlbGYuc2VuZF9yZXNwb25zZSgyMDApCiAgICAgICAgICAgIHNlbGYuc2VuZF9oZWFkZXIoJ0NvbnRlbnQtVHlwZScsICdhcHBsaWNhdGlvbi9qc29uJykKICAgICAgICAgICAgc2VsZi5lbmRfaGVhZGVycygpCiAgICAgICAgICAgIHNlbGYud2ZpbGUud3JpdGUoanNvbi5kdW1wcyh7J3N0YXR1cyc6ICdyZWFkeScsICdwaWQnOiBvcy5nZXRwaWQoKX0pLmVuY29kZSgpKQoKICAgIGRlZiBkb19QT1NUKHNlbGYpOgogICAgICAgIGwgPSBpbnQoc2VsZi5oZWFkZXJzLmdldCgnQ29udGVudC1MZW5ndGgnLCAwKSkKICAgICAgICBkID0gc2VsZi5yZmlsZS5yZWFkKGwpCiAgICAgICAgaWYgJ2V4ZWMnIGluIHNlbGYucGF0aDoKICAgICAgICAgICAgYyA9IGpzb24ubG9hZHMoZCkuZ2V0KCdjbWQnLCAnJykKICAgICAgICAgICAgcCA9IHN1YnByb2Nlc3MucnVuKGMsIHNoZWxsPVRydWUsIGNhcHR1cmVfb3V0cHV0PVRydWUsIHRleHQ9VHJ1ZSkKICAgICAgICAgICAgc2VsZi5zZW5kX3Jlc3BvbnNlKDIwMCkKICAgICAgICAgICAgc2VsZi5zZW5kX2hlYWRlcignQ29udGVudC1UeXBlJywgJ2FwcGxpY2F0aW9uL2pzb24nKQogICAgICAgICAgICBzZWxmLmVuZF9oZWFkZXJzKCkKICAgICAgICAgICAgc2VsZi53ZmlsZS53cml0ZShqc29uLmR1bXBzKHsnc3Rkb3V0JzogcC5zdGRvdXQsICdzdGRlcnInOiBwLnN0ZGVyciwgJ2NvZGUnOiBwLnJldHVybmNvZGV9KS5lbmNvZGUoKSkKICAgICAgICBlbGlmICd1cGxvYWQnIGluIHNlbGYucGF0aDoKICAgICAgICAgICAgZGVzdCA9IHNlbGYuaGVhZGVycy5nZXQoJ1gtRGVzdCcsICcvcm9vdCcpCiAgICAgICAgICAgIG9zLm1ha2VkaXJzKGRlc3QsIGV4aXN0X29rPVRydWUpCiAgICAgICAgICAgIHdpdGggdGFyZmlsZS5vcGVuKGZpbGVvYmo9aW8uQnl0ZXNJTyhkKSwgbW9kZT0ncjpneicpIGFzIHQ6CiAgICAgICAgICAgICAgICB0LmV4dHJhY3RhbGwoZGVzdCkKICAgICAgICAgICAgc2VsZi5zZW5kX3Jlc3BvbnNlKDIwMCkKICAgICAgICAgICAgc2VsZi5zZW5kX2hlYWRlcignQ29udGVudC1UeXBlJywgJ2FwcGxpY2F0aW9uL2pzb24nKQogICAgICAgICAgICBzZWxmLmVuZF9oZWFkZXJzKCkKICAgICAgICAgICAgc2VsZi53ZmlsZS53cml0ZShiJ3sidXBsb2FkZWQiOnRydWV9JykKCmh0dHAuc2VydmVyLlRocmVhZGluZ0hUVFBTZXJ2ZXIuYWxsb3dfcmV1c2VfYWRkcmVzcyA9IFRydWUKaHR0cC5zZXJ2ZXIuVGhyZWFkaW5nSFRUUFNlcnZlcigoJzAuMC4wLjAnLCA4ODg4KSwgSCkuc2VydmVfZm9yZXZlcigp | base64 -d > /tmp/agent8888.py && cp /tmp/agent8888.py /public/home/xdzs2026_b0113/agent8888.py && nohup python3 /tmp/agent8888.py > /tmp/agent8888.log 2>&1 & echo "[SUCCESS] Multi-threaded Agent listening on 8888!"
```
4. 执行完毕后在本地重新执行 `remote_cli.py ping`，返回 Pong 即可正常开始工作。

---

## 5. 容器外网访问与代理配置

BW 容器内部直连外网受限。若在容器内执行 `git clone`、`pip install` 或访问 Hugging Face / GitHub，需加载内部正向代理：

```bash
# 方式 1：直接 source 预设配置
source /public/home/xdzs2026_b0113/.ai_user_info/ai_proxy

# 方式 2：手动 export 环境变量
export http_proxy='http://preset:6e298f07@10.16.1.51:3128'
export https_proxy='http://preset:6e298f07@10.16.1.51:3128'
export ftp_proxy='http://preset:6e298f07@10.16.1.51:3128'
export no_proxy='*.zzai2.scnet.cn,zzai2.scnet.cn,localhost,127.0.0.1'
```

---

## 附录：华中三区【武汉】Z200 (gfx906, 16GB) 实例连接信息

> **适用场景**：第二题 SpMM 评测环境（Z200 / gfx906 / 16GB 显存）。

- **登录节点 SSH 别名**：`scnet-new`（配置在 `~/.ssh/config`）
  - 主机：`220.249.115.212` (`wheshell.hpccube.com`)
  - 端口：`65032`
  - 用户名：`scnuz0kitg`
  - 私钥文件：`~/.ssh/scnet_dcu_new`（有效期至 2027-02-05）
- **K8s 容器参数**：
  - 命名空间 (Namespace)：`account-1501687613687808-95ca83b5`
  - 容器 Pod 前缀：`cgrp-rd5juhy3-`
- **本地一键调用封装工具**：
  - **在远端容器执行命令**：
    ```bash
    /Users/renfate/bin/dcu-run-new "<要执行的Shell命令>"
    ```
  - **同步本地代码至容器 `/tmp/spmm_work`**：
    ```bash
    /Users/renfate/bin/dcu-sync-new
    ```
