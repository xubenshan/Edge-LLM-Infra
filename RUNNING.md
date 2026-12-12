# 在 Ubuntu 虚拟机中构建与运行

以下示例假设仓库位于 `~/jianli/Edge-LLM-Infra`，请按实际路径调整。

```bash
cd ~/jianli/Edge-LLM-Infra
bash scripts/build-local.sh
bash scripts/run-local.sh start
python3 sample/smoke_test.py
python3 sample/test.py
```

默认 TCP 端口为 10001。`unit_manager` 网关和 `node/test` 测试节点由当前用户的 systemd 管理，关闭 SSH 后继续运行。此处没有设置开机自动启动，重启虚拟机后请重新执行 `start`。

测试节点模拟 LLM：流式返回输入内容、`hello` 和结束标记，不加载真实模型。真实模型推理需要对应的 RK3576/RK3588 硬件、推理库和模型。

```bash
bash scripts/run-local.sh status
bash scripts/run-local.sh logs
bash scripts/run-local.sh stop
bash scripts/run-local.sh restart
```

网关配置在 `unit-manager/master_config.json`；程序优先按可执行文件的位置查找配置，也支持安装目录的 `share/unit_manager/master_config.json`。可以从项目根目录、构建目录或其他目录启动。配置缺失、JSON 格式错误、必要字段缺失时，会输出 `Startup failed` 并返回退出码 1。依赖从仓库自带压缩包编译，安装到项目内的 `install/`，不需要 sudo。基础环境需要 CMake、G++、Make、Python 3、Boost、ZeroMQ、glog，以及原 CMake 链接列表中的系统库。

构建日志默认输出到终端。服务日志通过上述 `logs` 命令或 `journalctl --user -u edge-infra-manager -u edge-infra-test` 查看。

## 在浏览器中观察实际通信

```bash
cd ~/jianli/Edge-LLM-Infra
bash scripts/demo-local.sh start
```

虚拟机浏览器打开 `http://127.0.0.1:18082`，输入内容并点击“发送并观察链路”。页面展示实际的 setup、inference、流式响应、exit 事件和原始 JSON。时间由 Python 演示入口测量，不是各 C++ 模块内部的单独耗时；`setup` 阶段已完成 ZeroMQ PUB/SUB 的 `__sync__` 探测握手，不再需要额外的订阅等待。输出仍由测试节点模拟，不是真实模型回答。

演示服务只监听虚拟机本机。在 Mac 上使用 SSH 转发时，将下方的 `your-vm` 替换为虚拟机的 SSH 别名或 `用户名@主机地址`。

```bash
ssh -N -L 127.0.0.1:18182:127.0.0.1:18082 your-vm
```

然后在 Mac 浏览器打开 `http://127.0.0.1:18182`。

使用 `bash scripts/demo-local.sh status`、`logs` 或 `stop` 管理演示服务。重启虚拟机或停止网关后，需要重新执行 `start`；重新连接 Mac 时也需要重新建立 SSH 转发。
