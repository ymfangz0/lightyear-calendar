# 桌面日历（Windows 11 / Python + PySide6）

一个轻量的本地日历工具：月视图看记事、双击格子加事项、到点弹托盘提醒，数据存本机 SQLite。

## 功能

- **窗口半透明**：顶部 ◐ 按钮拖动滑块调节 30%–100%，设置自动保存
- **品牌标识**：标题栏最左侧显示「光年日历」Logo（星空光束图标，取自参考图并裁剪增强，经 base64 内嵌、圆角裁剪），紧邻天气胶囊左侧；文字颜色随深色 / 浅色主题自适应，打包无需外部图片资源
- **自定义标题栏**：无边框窗口，顶部为滚动文本条（约占窗口 2/3 宽），从右往左缓慢滚动，滚完消失后自动换下一条；双击可编辑，右侧 ⚙ 配置多条轮播文本
- **实时时钟**：头部显示 12 小时制时间（hh:mm:ss AM/PM），与月份标题同字号，每秒刷新
- **天气信息**：标题栏左侧以矢量图标显示当前天气，图标随晴/多云/雨/雪/雾/雷雨变化；胶囊显示「城市 + 温度 + 天气」，城市名以本地设置为准（始终显示当前城市）；默认北京，点击胶囊可切换城市（常用城市 + 在线搜索）、手动刷新、隐藏天气；30 分钟自动刷新，网络不通时不显示天气，隐藏后可从托盘菜单恢复；城市选择自动保存
- **日期分类标记**：右键日期格子 →「自定义标记」统一管理器，可选用默认标记与历史自定义标记、新建标记、停用/恢复任意标记（含默认）及清除当前标记；标记以彩色胶囊显示在格子中央
- **月视图**：公历 + 农历（初一显示月名），节日高亮（元旦、春节、中秋、国庆等），周末标红，今天高亮，格子底部用彩点表示当天记事数量
- **黄历（三级展示）**：① 悬停日期格子显示完整黄历（宜/忌/冲煞/五行/值星等）；② 右侧面板「黄历」页签置于首位，面板打开即默认显示并跟随当前选中日期，展示其完整详情，可在页签内勾选「在日历格子中显示干支」把干支两字显示在格子内；③ 数据来自本地 lunar-python 库，纯离线计算、无网络依赖，按日期懒加载并缓存
- **二十四节气**：仅在节气当天，日历格子以绿色标注对应节气名（优先于农历显示）；非节气日不显示节气。数据由 lunar-python 离线计算
- **记事标记**：有记事的格子右上角显示蓝色计数徽标，点击即展开该日记事面板（再点收起）
- **右侧面板**：首次运行默认展开（黄历页置顶），之后沿用上次开合状态；点徽标或顶部「记事面板」按钮可收起/展开；搜索时自动展开并切到「当日记事」页；面板含「黄历 / 当日记事 / 重要待办」三个页签
- **重要待办**：与日期无关的快速待办清单；顶部输入框回车即存，双击编辑，右键「移入已完成 / 移回未完成 / 上移 / 下移 / 删除」，拖动可排序；不设优先级与截止日期，可从「记事面板」的页签进入
- **记事管理**：标题、日期、全天/定时（24 小时下拉选择，默认非全天）、分类（工作 / 个人 / 重要 / 其他，各有颜色）、备注、提醒
- **提醒**：托盘通知，可选准时、提前 5/15/30 分钟、1 小时、1 天；关窗后仍生效
- **搜索**：按标题 / 备注 / 分类关键字跨月份检索
- **记事导出**：头部最右侧 ⇩ 图标按钮，从最早有记录的日期起导出全部记事为 CSV（Excel 可直接打开，UTF-8 BOM），文件名与完成提示显示真实日期范围
- **深色模式**：默认深色启动，右上角 ☀ / ☾ 一键切换，选择自动保存
- **快捷键**：`Ctrl+N` 新建，`Ctrl+F` 搜索，`Ctrl+T` 回今天，`PgUp/PgDn` 翻月，鼠标滚轮翻月

## 目录结构

```
desktop_calendar/
├── main.py                  程序入口
├── app/
│   ├── db.py                SQLite 数据层（库文件在 %APPDATA%\光年日历\桌面日历\calendar.db）
│   ├── migration.py         升级迁移：把旧版设置与数据库搬到新组织名路径
│   ├── lunar.py             农历换算（lunardate）
│   ├── almanac.py           黄历数据（lunar-python 封装 + 按日缓存）
│   ├── almanac_panel.py     侧栏黄历详情页签
│   ├── logo_badge.py        标题栏「光年日历」品牌标识（星空光束图标 + QPainter 圆角裁剪）
│   ├── logo_asset.py        星空光束图标资源（base64 内嵌，无外部文件依赖）
│   ├── theme.py             浅色/深色配色与 QSS
│   ├── icons.py             程序图标（星空 logo 圆角裁剪，窗口/ICO 共用）
│   ├── daycell.py           日历格子自绘控件
│   ├── event_dialog.py      记事编辑对话框
│   ├── marquee.py           顶部滚动文本控件
│   ├── todo_panel.py        重要待办面板
│   ├── weather.py           天气数据（Open-Meteo + 城市搜索）
│   ├── weather_chip.py      标题栏天气胶囊（QPainter 矢量图标）
│   └── main_window.py       主窗口
├── scripts/
│   ├── make_ico.py          生成 build/app.ico
│   ├── make_doc.py          生成单文件 HTML 使用说明（内嵌截图）
│   ├── screenshot.py        离屏渲染截图（开发自检）
│   └── build.ps1            一键打包 exe + 安装包
├── installer/setup.iss      Inno Setup 安装脚本
├── 使用说明.html            单文件 HTML 使用手册（可直接打开）
├── LICENSE                  MIT 许可证
└── requirements.txt
```

## 本地运行

双击 `run.bat` 即可（源码模式，无需打包）：

```bat
cd desktop_calendar
.venv\Scripts\python.exe main.py
```

若虚拟环境缺失：

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 打包

双击 `build.bat` 一键打包，或在 PowerShell 中执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

`build.bat` 会先清空 `dist\` 再打包（避免 PyInstaller 清理旧产物失败导致安装包内混入旧代码）。

产物：

- `dist\光年日历\光年日历.exe`（文件夹形态，双击即用）
- `dist_installer\光年日历-安装程序-<版本>.exe`（需已安装 Inno Setup：`winget install -e --id JRSoftware.InnoSetup`）

安装程序与可执行文件的图标均为「光年日历」星空光束 Logo；程序名称、开始菜单与桌面快捷方式统一显示为「光年日历」。

安装向导的「附加任务」提供「开机自动启动」选项（默认不勾选），勾选后写入当前用户的 Windows 启动项；重装时取消勾选即可关闭自启，卸载时自动移除。

## 数据位置

- 数据库：`%APPDATA%\光年日历\桌面日历\calendar.db`
- 备份：直接复制该文件即可；卸载程序不会删除它
- 升级：从旧版本升级时，程序会自动把旧位置的设置与数据库迁移到上述路径

## 已知限制

- 提醒依赖程序运行（可最小化到托盘），不会注册 Windows 计划任务
- 农历支持 1900–2099 年
- 暂不支持重复记事（每周/每月）与 ICS 导入导出
- 天气功能需要联网（Open-Meteo），断网时自动隐藏；其余功能完全离线

## 致谢

- [Qt / PySide6](https://www.qt.io/) — 界面框架
- [lunar-python](https://github.com/6tail/lunar-python) — 黄历与农历数据
- [lunardate](https://github.com/lunardate/lunardate) — 农历换算
- [Open-Meteo](https://open-meteo.com/) — 免费天气 API（无需密钥）

## 贡献

欢迎提交 Issue 与 Pull Request。提交前请确保：

1. `python -m py_compile main.py app/*.py scripts/*.py` 通过；
2. 新增功能同步更新 README 与 `使用说明.html`；
3. 提交中不包含 `build/`、`dist/`、`dist_installer/`、虚拟环境与个人数据。

## 许可证

本项目采用 [MIT License](LICENSE)。第三方依赖各自遵循其原始许可证。
