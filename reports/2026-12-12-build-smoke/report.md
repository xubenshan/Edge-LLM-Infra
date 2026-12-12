# Edge-LLM-Infra 构建与流式通信记录

从 Ubuntu VM 的 `$HOME/jianli/Edge-LLM-Infra`、用户级 systemd 日志、当时的构建和运行终端输出，以及同机 `$HOME/interview-audit-1212` 隔离副本整理。时间均为 UTC+08:00，JSON 的 `created` 为 Unix 秒。归档时只读历史文件和日志，未重新构建或发起请求。

**服务日志中有 17 次完整会话，隔离副本另有 1 次。** 其中 3 次同时留有客户端 PASS 输出。测试节点模拟 LLM，实际经过 TCP 网关和 ZeroMQ，验证范围为会话建立、分片顺序、结束标记和退出。没有真实模型推理速度或准确率结论。

## 12 月 4 日的完整链路

15:38:30，Ubuntu ARM64 VM，原工作目录当时未记录可定位的 Git 提交，无法确定测试版本。使用本机 TCP 10001、`unit_manager` 和 `node/test`。历史终端记录保留了以下命令及[构建末段、服务状态与客户端标准输出](terminal-1204.log)。临时目录的赋值省略。

```bash
bash scripts/build-local.sh >"$test_dir/build.log" 2>&1
tail -18 "$test_dir/build.log"
bash scripts/run-local.sh start
timeout 25s python3 -u sample/smoke_test.py | tee "$test_dir/smoke.log"
```

两个目标都构建到 100%，两个服务均为 active。客户端请求 `model=test`，输入与响应格式均为 `llm.utf-8.stream`，输入只有一片，`index=0` 且 `finish=true`。下表对应服务端 [service.log](service.log) 中 15:38:30 的请求与回包，五帧的 `error.code` 均为 0。

| request_id | 结果 | index | finish |
| --- | --- | --- | --- |
| smoke-setup | 分配 `llm.0` | — | — |
| smoke-inference | `infra 链路验证` | 0 | false |
| smoke-inference | `hello` | 1 | false |
| smoke-inference | 空字符串 | 2 | true |
| smoke-exit | `llm.0` 退出回执，data 为字符串 `None` | — | — |

拼接得到 `infra 链路验证hello`。客户端输出 `PASS: setup, streaming inference, exit`。服务日志逐帧匹配。未找到该次构建的完整临时日志，保留的是当时终端打印的末段。

## 12 月 12 日的两个独立环境

当天的[系统摘录](audit/environment.log)记录 Ubuntu 24.04.5 LTS、aarch64、6 vCPU、内核 7.0.0-44-generic。两个环境都发送 `infra 链路验证`，均返回输入、`hello`、空结束片及退出回执。

| 时间 | 工作区、输入条件和历史命令 | 原始结果及限制 |
| --- | --- | --- |
| 13:54:27–28 | 当时项目[没有 Git 版本](audit/workspace.txt)。复制源码后改为仅监听 `127.0.0.1:19121`，使用独立 IPC 路径。`CXXFLAGS="-O1 -g -fno-omit-frame-pointer" JOBS=3 bash scripts/build-local.sh`，随后 `timeout -k1 12 python3 copies/edge/sample/smoke_test.py --port 19121` | [构建日志](audit/build.log)中 GNU 13.3.0 构建成功。[客户端](audit/smoke.log)得到 `llm.0` 和 PASS，[网关](audit/gateway.log)五帧一致，[测试节点](audit/node.log)记录 setup、端点及退出。具体提交未知。 |
| 16:02–16:03，响应于 16:03:03 | 暂存树 `2222e3e5a7658e940b788364d2c40b447bd3561e` 单独导出，后来提交为 [eac7de3](https://github.com/xubenshan/Edge-LLM-Infra/commit/eac7de3fe6462ad05fb50ad806174882be12838a)。`JOBS=4 bash scripts/build-local.sh`，从导出目录执行 `timeout 20s python3 sample/smoke_test.py` | [构建末段](build-logs/staged-1212.log)显示目标构建完成。[客户端](terminal-1212.log)得到 `llm.11` 和 PASS。两份摘录取自首次提交时的终端输出。客户端连接的是 12 月 8 日已经启动的 10001 服务，服务端二进制版本无法确定。不能把此次联通结果归到刚编译的服务端。 |

隔离副本的[构建命令](audit/edge-build.sh.txt)、[端口及路径差异](audit/isolation.patch)、[启动命令](audit/edge-smoke.sh.txt)与[测试脚本 SHA-256](audit/smoke-source.sha256)一起保存。该哈希与首次公开版本的 `sample/smoke_test.py` 相同，只能确认这个脚本。历史脚本摘录仅用于核对输入。

## 更早的构建与其他会话

[会话表](sessions.csv)按日志顺序记录每次 setup 和 exit 的回执时间。服务重启后会复用 `work_id`，因此没有按 ID 去重。以下各次为原 VM 中的 systemd 网关与模拟节点，配置使用本机 IPC。具体提交和当次完整系统版本无法确定。服务端留有请求体，无法从它推断客户端的完整启动命令。

| 时间 | 记录、命令与输入 | 结果 |
| --- | --- | --- |
| 10 月 6 日 21:04:39、21:06:42 | [unit-manager-build.log](build-logs/unit-manager-build.log) 和 [build-local.log](build-logs/build-local.log) 的文件修改时间。前者为 CMake 编译输出，原命令未保存。后者有 `scripts/build-local.sh` 的完成行，实际传参未知 | 前者链接 `unit_manager` 成功，后者显示 simdjson、stackflow、unit_manager、test 均构建完成。文件时间只作定位。 |
| 10 月 6 日 21:05:24、21:06:30、21:06:42 | 首次输入 `infra smoke test`，之后两次为 `infra 链路验证` | 3 次均返回原文、`hello`、结束片和退出回执 |
| 10 月 8 日 22:57:23 | `infra 链路验证` | 1 次完整，`llm.0` |
| 12 月 8 日 14:54:01–02 | 相同输入，日志记录两项服务启动 | 10 次完整，`llm.0` 至 `llm.9` |
| 12 月 12 日 11:54:19 | 相同输入 | 1 次完整，`llm.10` |

以上 15 次的独立客户端标准输出均**未找到运行记录**，只按网关日志计数。`service.log` 来自 `journalctl --user -u edge-infra-manager -u edge-infra-test -o short-iso-precise`，只摘取启动、加载配置和 `smoke-*` 消息。保留原时间、PID、请求 ID、分片和状态。主机名、用户目录、临时目录标识、内存地址及服务调用标识已脱敏，去掉终端颜色控制符。

## 离线核验

在本目录运行 `python3 -B verify.py`。该脚本依次检查请求、回包、分片索引、结束标记和 3 份客户端输出，重建 `sessions.csv`。`sha256sum -c SHA256SUMS` 校验发布文件。日志时间包含记录和调度影响，不能据此推算单模块耗时。
