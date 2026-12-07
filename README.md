# 安隐

保持大脑清静的极简精力管理工具。

- **安**（六项）：`专注`、`深度`、`运动`、`静坐`、`唱诵`、`读经`
- **隐**（一项）：拒绝一切影响前六项的事情或行为，一心不可二用

**架构**：Apple Watch 表盘双键记录 → iCloud「安隐」日历实时同步 → 同账号 Mac 本地极简月历复盘与节律提醒。  
零第三方依赖、无需付费 Apple 开发者账号、个人数据只留在自己的 iCloud 中。

---

## 在同账号 Mac 上手（三步）

### 1. 拉取并初始化

```bash
git clone <你的仓库地址>
cd 安隐
chmod +x setup.sh start.sh
./setup.sh
```

`setup.sh` 会自动完成三件事：
1. 编译本机 Swift 日历桥接程序 `bin/anyin-cal`；
2. 在系统日历中自动创建 iCloud **`安隐`** 日历层（首次运行请在弹窗中允许终端访问日历）；
3. 自动打开签好名的 `shortcuts/安.shortcut` 与 `shortcuts/隐.shortcut`，点击「添加快捷指令」导入。

### 2. 放上 Apple Watch 表盘

1. 在「快捷指令」App 中确认 **`安`** 和 **`隐`** 已勾选「在 Apple Watch 上显示」（同一 Apple 账号会自动同步到手表）；
2. 在手机「设置 → 专注模式」中开启「在所有设备间共享」；
3. 长按 Apple Watch 表盘 → 编辑 → 在两个角落添加快捷指令 **`安`** 与 **`隐`**。

日常使用：
- **点「隐」**：1 秒写入当前时刻的 `隐` 记录，手腕微震反馈；
- **点「安」**：首次点选六项之一即开始，并自动开启手机/手表勿扰静音；结束时再点一次「安」，自动结算时长、写入日历并解除勿扰。

### 3. 启动本地日历与提醒

```bash
./start.sh
```

浏览器会自动打开 `http://127.0.0.1:8765`：
- 查看月度「安 / 隐」留痕、单日记录、补记或移除误触；
- 在右下角「提醒」栏配置每日晨/午/晚节律锚点，点击「同步到提醒事项」后会自动经 iCloud 同步到 Apple Watch 轻震提醒。

> 如需在无日历授权环境下预览界面，可运行：`python3 web/server.py --demo`

---

## 目录说明

- `native/anyin_cal.swift`：原生 macOS EventKit 工具，直接读写 iCloud「安隐」日历与提醒事项
- `shortcuts/安.shortcut`、`shortcuts/隐.shortcut`：已签名的 Apple Watch 快捷指令（可由 `shortcuts/build_shortcuts.py` 重新生成）
- `web/server.py`、`web/index.html`：纯标准库本地服务与极简单页界面
- `setup.sh` / `start.sh`：一键初始化与启动脚本
