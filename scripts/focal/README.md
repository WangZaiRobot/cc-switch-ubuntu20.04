# CC Switch 在 Ubuntu 20.04 上的原生桌面包

此构建适用于更新到 WebKitGTK 2.38 的 Ubuntu 20.04 amd64 桌面。程序使用系统的 GTK 3、WebKitGTK 4.0、libsoup 2.4 和 OpenSSL 1.1。桌面入口运行 `/usr/bin/cc-switch`，可以直接打开宿主机的 GNOME Terminal。命令行中同名的用户级工具可以继续使用。

## 安装与首次使用

在文件管理器里双击生成的 `cc-switch-focal_…_amd64.deb`，或从包所在目录运行 `sudo apt install ./完整文件名.deb`。安装后在应用菜单中打开 **CC Switch (Ubuntu 20.04)**。

这个版本默认读取 `~/.cc-switch`。如果正在使用同一配置的 Flatpak 4.0.38，请先完全退出它并备份该目录，再启动原生版。4.0.38 的数据库版本是 27，此源码的版本是 31。保留升级前的备份，之后需要切回旧版时可恢复。备份中可能包含供应商凭据，请放在自己的私有目录。

## 从源码构建和更新

在 Ubuntu 20.04 amd64 上准备仓库指定的 Rust 工具链、Node.js（见根目录 `.node-version`）以及 pnpm 10.12.3 或 Corepack。构建工具包括 `build-essential`、`pkg-config`、`dpkg-dev`、`rsync`、`patch`、`python3`、`libgtk-3-dev`、`libssl-dev`、`libxdo-dev` 和 `libwayland-dev`。运行桌面还需要 `libwebkit2gtk-4.0-37`、`libsoup2.4-1` 和托盘指示器库。构建脚本优先使用已安装的 WebKit 开发包，也可按本机 APT 索引下载开发文件，以 SHA-256 或 SHA-512 校验后解压到构建目录。

在仓库根目录运行构建脚本。

```bash
bash scripts/focal/build.sh
```

默认产物位于 `src-tauri/target/focal/packages/`。可用 `FOCAL_OUTPUT_DIR` 指定输出目录，`FOCAL_BUILD_DIR` 指定构建缓存目录。

兼容改动保存在本地分支 `ubuntu-20.04-native`。以后要跟进上游版本，可在这个仓库中按以下步骤合入上游并重新构建，再安装新生成的包。

```bash
git switch ubuntu-20.04-native
git fetch origin
git merge origin/main
bash scripts/focal/build.sh
```

## 兼容改动和验证

- `prepare.py` 在独立的源码副本中应用 `webkit40.patch`。`soup/` 对接 libsoup 2 的消息头、Cookie 和日期类型。准备步骤会核对上游 Cargo 依赖版本，遇到变化会指出需要复核的 crate。
- WebKitGTK 2.38 读取不到自定义协议的 POST 请求体，Linux 构建使用 Tauri 的 `postMessage` 通道传递命令参数。前端按 Safari 15 的语法范围构建。
- WebKitGTK 2.42 才支持一次枚举所有浏览器 Cookie。此接口按运行时能力启用，CC Switch 当前的供应商终端流程使用自己的配置。Wayland 客户端低于 1.20 时托盘面板使用普通背景。
- 每次打包时，`verify-deb.sh` 会检查原生库、glibc 版本、动态符号以及桌面入口。要重新验证界面，先安装测试工具 `xvfb`、`x11-utils`、`webkit2gtk-driver`、`bubblewrap`、`dbus` 和 `gnome-terminal`，再用以下命令测试已安装的程序。

```bash
python3 scripts/focal/smoke.py /usr/bin/cc-switch
```

测试会创建无外网的临时用户目录、X11 显示和 D-Bus 会话，在真实 WebKit 窗口中添加虚构的 Antigravity 供应商，调用终端按钮对应的命令，并检查 GNOME Terminal 中的测试进程收到的目录和网关配置。

本次验证的上游提交是 `f5cf211217`（4.0.47 之后）。在 Ubuntu 20.04.6 amd64 上，从安装包解出的程序通过了上述图形和终端测试。另用 Ubuntu 官方 Focal 软件源解析了安装依赖，并用官方 glibc 2.31 加载器和全部 127 个动态库完成了符号重定位检查。
