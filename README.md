# NVM Node Version Switcher

一个基于 Python Tkinter 的本地图形界面，用来管理你本机 `nvm-windows` 的 Node 版本。

## 功能

- 查看当前激活的 Node 版本
- 查看 `nvm` 已安装的版本列表
- 双击或选中后切换 Node 版本
- 输入版本号后执行 `nvm install`
- 查看最近一次命令输出

## 运行方式

### 直接运行 exe

打包后的可执行文件在 `dist\NvmSwitcher.exe`

- 这是单文件 GUI 程序
- 已带管理员权限清单，双击时会弹 UAC

### 方式 1：双击启动

直接运行 `launch_nvm_switcher.bat`

- 默认会自动申请管理员权限
- 如果你更想显式区分管理员启动，也可以继续使用 `launch_nvm_switcher_admin.bat`

### 方式 2：命令行启动

```powershell
pythonw .\nvm_switcher.pyw
```

如果你想在控制台里看错误，也可以这样运行：

```powershell
python .\nvm_switcher.pyw
```

## 说明

- 这个工具直接调用本机已经安装好的 `nvm` 和 `node`
- 如果 `nvm use` 在你的环境里需要管理员权限，请用管理员身份启动
- `Install` 按钮本质上执行的是 `nvm install <version>`
- 当系统当前没有可用 `node.exe` 时，界面会显示 `Not available`，不会再因为 `node -v` 缺失直接报 `WinError 2`
