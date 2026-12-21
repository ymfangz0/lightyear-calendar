"""生成单文件 HTML 使用说明：把精选截图 base64 内嵌，复制到任何位置均可直接打开。

用法：.venv\\Scripts\\python.exe scripts\\make_doc.py
"""
from __future__ import annotations

import base64
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
OUT = os.path.join(ROOT, "使用说明.html")

SHOTS = {
    "logo": "doc_logo.png",
    "dark": "preview_dark_a100.png",
    "light": "preview_a100.png",
    "almanac": "preview_almanac_dark_a100.png",
    "dialog": "preview_dialog.png",
    "marks": "preview_mark_dialog.png",
}


def embed(name: str) -> str:
    path = os.path.join(BUILD, SHOTS[name])
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("ascii")
    return f"data:image/png;base64,{data}"


HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>光年日历 · 使用说明</title>
<style>
  :root{
    --bg:#0f1216; --panel:#171b21; --panel2:#1d222a; --line:#2a313b;
    --text:#e8edf3; --sub:#aab4c2; --faint:#7d8896;
    --accent:#5b8def; --accent-soft:#233252; --ok:#12b76a; --warn:#f59e0b;
  }
  *{box-sizing:border-box;margin:0;padding:0}
  body{
    font-family:"Microsoft YaHei UI","Microsoft YaHei","Segoe UI",sans-serif;
    background:var(--bg); color:var(--text); line-height:1.75;
    -webkit-font-smoothing:antialiased;
  }
  .wrap{max-width:980px;margin:0 auto;padding:0 24px 80px}
  header{padding:56px 0 28px;border-bottom:1px solid var(--line);margin-bottom:36px}
  .brand{display:flex;align-items:center;gap:14px;margin-bottom:18px}
  .brand img{width:56px;height:56px;border-radius:14px;box-shadow:0 8px 28px #0008}
  .brand h1{font-size:30px;letter-spacing:1px}
  .brand p{color:var(--sub);font-size:14px;margin-top:2px}
  .badges{display:flex;gap:8px;flex-wrap:wrap;margin-top:18px}
  .badge{background:var(--panel2);border:1px solid var(--line);color:var(--sub);
         padding:5px 12px;border-radius:999px;font-size:12px}
  .lead{color:#c8d2df;font-size:15px;margin-top:18px;line-height:1.9}
  h2{font-size:21px;margin:44px 0 16px;padding-left:12px;border-left:3px solid var(--accent)}
  h3{font-size:16px;margin:26px 0 10px;color:#dbe4ef}
  p{color:var(--sub);font-size:14px;margin:10px 0}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:14px;
        padding:20px 22px;margin:16px 0}
  figure{margin:20px 0;text-align:center}
  figure img{width:100%;border-radius:12px;border:1px solid var(--line);
             box-shadow:0 12px 40px #0006}
  figcaption{color:var(--faint);font-size:12px;margin-top:10px}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}
  .feature{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px 18px}
  .feature b{display:block;color:var(--text);font-size:14px;margin-bottom:6px}
  .feature span{color:var(--sub);font-size:13px}
  .ico{display:inline-flex;width:26px;height:26px;align-items:center;justify-content:center;
       background:var(--accent-soft);color:var(--accent);border-radius:7px;margin-right:8px;
       font-size:14px;vertical-align:middle}
  table{width:100%;border-collapse:collapse;margin:14px 0;font-size:14px}
  th,td{text-align:left;padding:10px 14px;border-bottom:1px solid #2e343c}
  th{color:var(--accent);font-weight:600;background:var(--panel)}
  td{color:var(--sub)}
  code{background:var(--panel2);border:1px solid var(--line);border-radius:6px;
       padding:2px 7px;font-size:13px;color:#9ec1ff;font-family:Consolas,Monaco,monospace}
  .steps{counter-reset:s;list-style:none}
  .steps li{position:relative;padding:10px 0 10px 42px;color:var(--sub);font-size:14px}
  .steps li::before{counter-increment:s;content:counter(s);position:absolute;left:0;top:10px;
       width:26px;height:26px;border-radius:50%;background:var(--accent);color:#fff;
       font-size:13px;display:flex;align-items:center;justify-content:center}
  .note{background:#1b2436;border-left:3px solid var(--accent);padding:14px 18px;
        border-radius:8px;color:#b9cbe6;font-size:13px;margin:16px 0}
  .warn{background:#2b221a;border-left-color:var(--warn);color:#e8c99a}
  details{background:var(--panel);border:1px solid var(--border,#2e343c);border-radius:10px;
          padding:12px 18px;margin:10px 0}
  summary{cursor:pointer;color:#dbe4f0;font-size:14px;font-weight:600}
  details p{color:var(--sub);font-size:13px;margin-top:10px}
  .toc{columns:2;column-gap:30px}
  .toc a{color:var(--sub);text-decoration:none;font-size:14px;display:block;padding:5px 0}
  .toc a:hover{color:var(--accent)}
  footer{margin-top:56px;padding-top:20px;border-top:1px solid var(--line);
         color:var(--faint);font-size:12px;text-align:center}
  @media(max-width:640px){.toc{columns:1}header h1{font-size:24px}}
</style>
</head>
<body>
<div class="wrap">

<header>
  <div class="brand">
    <img src="__IMG_DARK_LOGO__" alt="光年日历 Logo">
    <div>
      <h1>光年日历</h1>
      <p>Windows 11 桌面日历 · 记事 · 黄历 · 天气 · 待办</p>
    </div>
  </div>
  <div class="badges">
    <span class="badge">版本 1.7.6</span>
    <span class="badge">Windows 10 / 11 · x64</span>
    <span class="badge">Python + PySide6</span>
    <span class="badge">MIT 许可证</span>
  </div>
  <p class="lead">一个轻量、隐私优先的本地桌面日历：月视图管理记事，双击格子即可新增；悬停日期查看黄历，标题栏实时显示天气与时间。所有记事保存在本机 SQLite，不上传任何服务器。</p>
  <nav class="card" style="margin-top:24px">
    <h3 style="margin:0 0 8px">目录</h3>
    <div class="toc">
      <a href="#install">一、安装与运行</a>
      <a href="#overview">二、界面总览</a>
      <a href="#calendar">三、日历与记事</a>
      <a href="#almanac">四、黄历</a>
      <a href="#weather">五、天气</a>
      <a href="#ticker">六、标题栏与滚动文本</a>
      <a href="#mark">七、日期标记</a>
      <a href="#todo">八、重要待办</a>
      <a href="#settings">九、设置与数据</a>
      <a href="#faq">十、常见问题</a>
    </div>
  </nav>
</header>

<h2 id="install">一、安装与运行</h2>
<div class="card">
  <h3>方式 A：安装包（推荐）</h3>
  <p>双击 <code>光年日历-安装程序-1.7.6.exe</code> 完成安装。安装程序为当前用户安装，无需管理员权限，自动创建开始菜单快捷方式并附带卸载程序。</p>
  <p>安装向导的「附加任务」中可勾选「开机自动启动」，登录后自动运行；该项默认不勾选。以后重新安装时取消勾选即可关闭自启，卸载程序也会自动清理启动项。</p>
  <h3>方式 B：绿色版（免安装）</h3>
  <p>解压 <code>光年日历-绿色版-1.7.6.zip</code>，进入解压后的目录，双击 <code>光年日历.exe</code> 运行。</p>
  <div class="note warn">⚠️ 绿色版必须整个目录一起复制：<code>光年日历.exe</code> 与 <code>_internal</code> 文件夹缺一不可，单独拷贝 exe 无法启动。</p>
  <h3>方式 C：源码运行（开发者）</h3>
  <p>需 Python 3.10+，在项目根目录执行：</p>
  <p><code>python -m venv .venv</code><br>
     <code>.venv\Scripts\python.exe -m pip install -r requirements.txt</code><br>
     <code>.venv\Scripts\python.exe main.py</code></p>
  <p>Windows 用户也可直接双击 <code>run.bat</code>。</p>
</div>

<h2 id="overview">二、界面总览</h2>
<p>首次启动时右侧面板默认展开，黄历页置于首位。整个界面支持深色（默认）与浅色主题，可随时切换。</p>
<figure>
  <img src="__IMG_DARK__" alt="深色主题主界面">
  <figcaption>图 1　深色主题 · 月视图 + 黄历面板（首次启动状态）</figcaption>
</figure>
<figure>
  <img src="__IMG_LIGHT__" alt="浅色主题主界面">
  <figcaption>图 2　浅色主题 · 同一界面不同配色</figcaption>
</figure>
<div class="card">
  <h3><span class="ico">◇</span>界面分区</h3>
  <table>
    <tr><th>区域</th><th>说明</th></tr>
    <tr><td>标题栏</td><td>Logo、天气胶囊、滚动文本条、设置、最小化/最大化/关闭；拖动标题栏空白处移动窗口，拖动右下角带斜纹的缩放手柄调整大小（兼容半透明无边框窗口）</td></tr>
    <tr><td>日历头部</td><td>月份、上一月/下一月、今天、实时时钟、搜索、面板与主题按钮</td></tr>
    <tr><td>月视图</td><td>42 格日历，含农历、节日、标记、记事数量徽标</td></tr>
    <tr><td>右侧面板</td><td>黄历 / 当日记事 / 重要待办三个页签</td></tr>
  </table>
</div>

<h2 id="calendar">三、日历与记事</h2>
<div class="grid">
  <div class="feature"><b><span class="ico">＋</span>新建记事</b><span>双击任意日期格子，或点「＋ 新建记事」按钮。支持标题、日期、全天/定时、分类、提醒与备注。</span></div>
  <div class="feature"><b><span class="ico">✎</span>编辑与删除</b><span>在右侧「当日记事」页双击条目编辑；底部「编辑 / 删除」按钮同样可用。</span></div>
  <div class="feature"><b><span class="ico">◉</span>记事徽标</b><span>有记事的格子右上角显示蓝色计数徽标，点击即展开该日记事面板，再点收起。</span></div>
  <div class="feature"><b><span class="ico">⌕</span>搜索</b><span>按标题、备注、分类关键字跨月份检索；搜索时面板自动展开并切到「当日记事」页。</span></div>
  <div class="feature"><b><span class="ico">⇩</span>导出</b><span>日历头部最右侧的 ⇩ 按钮，从最早有记录的日期起导出全部记事为 CSV，Excel 可直接打开。</span></div>
  <div class="feature"><b><span class="ico">◷</span>提醒</b><span>可选准时、提前 5/15/30 分钟、1 小时、1 天。需程序保持运行（可最小化到托盘）。</span></div>
</div>
<figure>
  <img src="__IMG_DIALOG__" alt="新建记事对话框">
  <figcaption>图 3　新建 / 编辑记事对话框</figcaption>
</figure>

<h2 id="almanac">四、黄历</h2>
<p>黄历采用三级展示，数据来自本地 lunar-python 库，纯离线计算，无需联网。</p>
<div class="card">
  <ol class="toc" style="columns:1">
    <li><b>格子悬停</b>：鼠标悬停日期格子，tooltip 显示宜/忌/冲煞/五行/值星等完整黄历。</li>
    <li><b>侧栏页签</b>：右侧面板首位「黄历」页展示选中日期的完整详情，随日期自动切换。</li>
    <li><b>格子干支</b>：在黄历页勾选「在日历格子中显示干支」，把干支两字直接显示在日期格子内。</li>
  </ol>
</div>
<figure>
  <img src="__IMG_ALMANAC__" alt="黄历面板">
  <figcaption>图 4　黄历面板 · 宜忌、干支、冲煞、五行</figcaption>
</figure>

<h3>二十四节气</h3>
<div class="card">
  <p><b>仅在节气当天显示</b>：当日历日期恰逢二十四节气之一时，对应日期格子以绿色显示节气名称（如「大雪」「冬至」），优先于农历显示；非节气日期不显示任何节气名称。</p>
  <div class="note">节气依据太阳黄经精确计算（含具体日期），由 lunar-python 离线得出，可离线使用。</div>
</div>

<h3>月度台历底图</h3>
<div class="card">
  <p>黄历页底部按当前月份显示一张古典山水底图（内置 12 张，每月一景），与上方黄历信息叠加呈现。</p>
  <ul>
    <li><b>月份对应</b>：由文件名中的数字决定（<code>01.png</code>–<code>12.png</code>，也支持 <code>month_03.png</code>、<code>2026_12_雪景.png</code>），与摆放顺序、创建时间无关，从根本上避免错位。</li>
    <li><b>容错</b>：缺失月份显示占位提示，重名取修改时间最新者，非法命名忽略，目录为空则自动隐藏该区域，均不影响程序使用。</li>
    <li><b>性能</b>：图片统一按 720×960 等比加载，仅缓存当月及相邻月，内存占用低。</li>
    <li><b>台历排版</b>：采用宣纸留白 + 水墨淡入的经典台历样式——整幅山水铺底（70% 透明），叠加两层从左到右的线性宣纸遮罩：第一层「左浓 215 → 右 0」令画面自然淡入，第二层中间薄纱「左浓 130 → 右 90」使文字从图案中浮出而山水仍可辨。信息以深墨华文中宋（复古雕版宋体）竖排「公元纪年 · 干支生肖 · 日柱 / 大号月日 / 星期 / 农历 / 节气（朱砂）/ 城市天气与当前温度」；日柱并入首行马年之后，不再单列节气起止日期、最低最高温与湿度、干支页脚，字号按可用高度自适应收缩以确保全部信息完整显示。随选中日期与天气变化同步更新；文字为运行时绘制，不写入图片文件，深浅主题下均保持同一宣纸质感。</li>
    <li><b>自定义</b>：托盘菜单 →「月度台历模板」打开 12 宫格自检，可更换目录、查看每月装载状态。默认目录 <code>%APPDATA%\光年日历\桌面日历\monthly\</code>。</li>
  </ul>
  <div class="note">内置底图为 AI 生成，已保留 AIGC 元数据；如需公开分发请保留该标识，并遵守相关生成内容标识规定。</div>
</div>

<h2 id="weather">五、天气</h2>
<div class="card">
  <p>标题栏最左侧天气胶囊显示「城市 + 温度 + 天气」，图标为矢量绘制，晴/云/雨/雪/雾/雷雨均清晰可辨。</p>
  <ul>
    <li>默认城市为北京，点击胶囊可切换城市（常用城市列表 + 在线搜索）、手动刷新或隐藏天气。</li>
    <li>每 30 分钟自动刷新；网络不通时整个天气胶囊自动隐藏，不影响其余功能。</li>
    <li>城市选择自动保存，下次启动沿用。</li>
  </ul>
  <div class="note">天气数据来自免费 Open-Meteo API，无需密钥。除天气外所有功能完全离线。</div>
</div>

<h2 id="ticker">六、标题栏与滚动文本</h2>
<div class="card">
  <p>标题栏中部的滚动文本条可显示诗句、待办提示等自定义内容，从右向左滚动，滚完一条自动切换下一条。</p>
  <ul>
    <li>双击文本条快速编辑当前文本；点击 ⚙ 配置多条轮播内容。</li>
    <li>标题栏空白处可按住拖动移动窗口；右上角为标准最小化 / 最大化 / 关闭按钮。</li>
  </ul>
</div>

<h2 id="mark">七、日期标记</h2>
<p>右键任意日期格子 →「自定义标记」，在统一管理器中选默认标记、应用历史自定义标记、新建标记，或停用/恢复任意标记（含默认项）。标记以彩色胶囊显示在格子中央。</p>
<figure>
  <img src="__IMG_MARKS__" alt="标记管理器">
  <figcaption>图 5　自定义标记管理器</figcaption>
</figure>

<h2 id="todo">八、重要待办</h2>
<div class="card">
  <p>与日期无关的快速待办清单，位于右侧面板「重要待办」页签。</p>
  <ul>
    <li>顶部输入框回车即存，双击条目编辑。</li>
    <li>右键菜单：移入已完成 / 移回未完成 / 上移 / 下移 / 删除；也支持拖动排序。</li>
    <li>不设优先级与截止日期，保持极简。</li>
  </ul>
</div>

<h2 id="settings">九、设置与数据</h2>
<div class="card">
  <h3>主题与透明度</h3>
  <p>日历头部 ☀ / ☾ 一键切换深色 / 浅色（默认深色）；◐ 按钮调节窗口背景透明度 30%–100%，文字始终清晰不透明。所有选择自动保存。</p>
  <h3>数据存储</h3>
  <p>数据库文件：<code>%APPDATA%\光年日历\桌面日历\calendar.db</code>。其中的 <code>%APPDATA%</code> 是当前用户的应用数据目录（可在资源管理器地址栏输入该变量直接定位）。</p>
  <p>备份只需复制该文件；卸载程序不会删除用户数据。从旧版本升级时，程序会自动把旧位置的设置与数据库迁移到新路径。</p>
  <h3>快捷键</h3>
  <table>
    <tr><th>按键</th><th>功能</th></tr>
    <tr><td><code>Ctrl+N</code></td><td>新建记事</td></tr>
    <tr><td><code>Ctrl+F</code></td><td>搜索</td></tr>
    <tr><td><code>Ctrl+T</code></td><td>回到今天</td></tr>
    <tr><td><code>PgUp / PgDn</code></td><td>上一月 / 下一月</td></tr>
    <tr><td>鼠标滚轮</td><td>翻月</td></tr>
  </table>
</div>

<h2 id="faq">十、常见问题</h2>
<details open><summary>Q：关窗后提醒还会响吗？</summary><p>A：程序关闭窗口后默认最小化到系统托盘，仍在后台计时并弹出托盘提醒。需在托盘图标右键选择「退出」才真正结束进程。</p></details>
<details><summary>Q：天气不显示怎么办？</summary><p>A：天气依赖联网。网络不通或接口不可达时，天气胶囊会自动隐藏，属于预期行为；联网后 30 分钟内自动恢复，也可点击托盘菜单的显示天气立即刷新。</p></details>
<details><summary>Q：换电脑后如何迁移记事？</summary><p>A：复制 <code>%APPDATA%\光年日历\桌面日历\calendar.db</code> 到新电脑同一路径即可（先关闭程序）。若使用绿色版，需连同目录整体复制。</p></details>
<details><summary>Q：升级后原有数据会丢吗？</summary><p>A：不会。程序在启动时自动检测旧版本数据位置，并把设置与数据库迁移到新路径，迁移幂等且只在新位置为空时执行。</p></details>
<details><summary>Q：如何开启或关闭开机自动启动？</summary><p>A：安装包在「附加任务」中提供「开机自动启动」选项，默认不勾选。需要开启时重新安装并勾选；需要关闭时重新安装并取消勾选即可。绿色版不写入系统启动项。</p></details>
<details><summary>Q：支持哪些 Windows 版本？</summary><p>A：安装包要求 Windows 10 及以上、x64 架构。源码模式在 Python 3.10+ 环境下运行。</p></details>
<details><summary>Q：开源许可证是什么？</summary><p>A：MIT License，详见项目根目录的 LICENSE 文件。第三方依赖（PySide6、lunar-python、lunardate）各自遵循其原始许可证。</p></details>

<footer>
  光年日历 · 使用说明 · 版本 1.7.6<br>
  本文档为单文件 HTML，截图已内嵌，可离线查看。
</footer>

</div>
</body>
</html>
"""

def main() -> None:
    html = HTML
    html = html.replace("__IMG_DARK_LOGO__", embed("logo"))
    html = html.replace("__IMG_DARK__", embed("dark"))
    html = html.replace("__IMG_LIGHT__", embed("light"))
    html = html.replace("__IMG_ALMANAC__", embed("almanac"))
    html = html.replace("__IMG_DIALOG__", embed("dialog"))
    html = html.replace("__IMG_MARKS__", embed("marks"))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"已生成 {OUT}（{os.path.getsize(OUT)//1024} KB）")


if __name__ == "__main__":
    main()
