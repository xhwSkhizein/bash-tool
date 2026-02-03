# BashTool 代码审查报告

## 已修复问题

1. ✅ **文件句柄泄漏** - `process_registry.py` 使用 `with` context manager 确保文件正确关闭
2. ✅ **timeout 参数** - `execute_command` 添加 `timeout: float | None = None` 参数，超时后自动终止进程
3. ✅ **正确获取退出码** - 使用 `process.poll()` 获取真实退出码，而非硬编码 `-1`

---

## 未修复问题（按优先级排序）

### 🔴 高优先级

#### 1. 沙箱隔离不足
**位置**: `bash_tool/sandbox/local_subprocess.py`

**问题**: `LocalSubprocessSandbox` 仅使用临时目录，**零真实隔离**：
- 可访问整个文件系统
- 无网络限制
- 无资源限制

**影响**: 生产环境存在严重安全隐患

**建议**: 
- 实现 `DockerSandbox` 提供真正隔离
- 添加文件系统访问白名单/黑名单
- 限制网络访问

#### 2. 缺少资源限制
**位置**: `bash_tool/sandbox/local_subprocess.py`

**问题**: 无以下限制：
- 内存使用上限
- CPU 使用上限
- 磁盘使用上限
- 并发执行数量限制

**影响**: 恶意或错误命令可导致系统资源耗尽

**建议**: 使用 `resource` 模块或容器技术实现资源限制

#### 3. 命令注入风险
**位置**: `bash_tool/sandbox/local_subprocess.py:73`, `bash_tool/sandbox/process_registry.py:99`

**问题**: 直接使用 `subprocess.Popen` + `shell=True` 执行用户输入，无危险命令验证

**影响**: 潜在的命令注入攻击

**建议**: 
- 添加危险命令黑名单（如 `rm -rf /`, `mkfs`, `dd if=/dev/zero` 等）
- 考虑使用 `shlex.split` + `shell=False` 模式

---

### 🟡 中优先级

#### 4. 缺少审计日志
**位置**: 全局

**问题**: 无命令执行历史记录

**影响**: 无法追踪和审计用户操作

**建议**: 
- 添加审计日志模块
- 记录命令、时间、执行结果、用户ID

#### 5. 错误处理不完善
**位置**: `bash_tool/tools.py`, `bash_tool/sandbox/local_subprocess.py`

**问题**: 
- 异常捕获后只返回简单字符串
- 无错误分类（系统错误 vs 用户错误）
- 无重试机制

**建议**: 
- 定义异常层次结构
- 区分可重试错误和永久错误

#### 6. 工具返回格式不统一
**位置**: `bash_tool/tools.py`

| 工具 | 返回类型 |
|------|----------|
| `BashTool` | `CommandResult` |
| `ReadFileTool` | `str` |
| `WriteFileTool` | `dict[str, str]` |

**影响**: 调用方需要处理多种返回格式

**建议**: 统一为 dataclass 或 TypedDict

---

### 🟢 低优先级

#### 7. 缺少流式输出
**位置**: `bash_tool/sandbox/local_subprocess.py`

**问题**: 长时间运行命令无法实时获取输出

**影响**: 用户体验差，无法看到进度

**建议**: 实现 `execute_command_streaming` 返回异步生成器

#### 8. 文件操作限制不足
**位置**: `bash_tool/tools.py`, `bash_tool/sandbox/local_subprocess.py`

**问题**: 
- 无文件大小限制
- 无文件类型检查
- 无文件数量限制（单次 write_files）

**建议**: 
- 添加 `max_file_size` 参数
- 添加文件类型白名单/黑名单

#### 9. 进程管理完善
**位置**: `bash_tool/sandbox/process_registry.py`

**问题**: 
- 进程日志文件句柄已关闭，外部无法读取日志
- 无自动清理过期进程记录机制
- `combined_path` 实际上未写入内容

**建议**: 
- 使用 `tee` 模式或重新打开文件读取
- 添加定期清理逻辑

#### 10. 测试覆盖不足
**位置**: `tests/`

**问题**: 
- 无 timeout 相关测试
- 无资源限制测试
- 无安全边界测试（路径逃逸已覆盖）

---

## 生产环境建议

当前代码适合原型验证，**生产环境使用前需要**：

1. **立即**: 实现 DockerSandbox 提供真实隔离
2. **短期**: 添加资源限制、审计日志、统一返回格式
3. **长期**: 流式输出、更细粒度的安全策略、性能监控

## 技术债务

- `ProcessSandbox` 协议与 `Sandbox` 协议继承关系复杂
- `LocalProcessSandbox` 继承 `LocalSubprocessSandbox` 但重写方法只是调用 super()
- 部分类型注解使用 `Any`，缺乏严格类型检查
