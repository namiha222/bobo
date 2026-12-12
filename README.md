# tvbox-config

你自己的 TVBox 接口，托管在 GitHub / 任意静态托管上：**改一次文件，所有设备下次启动自动更新**。

当前 `tvbox.json` 是一份完整接口：**152 个站点**、5 路直播源、7 个解析、19 条流净化规则、61 个播放平台标识、DoH 与播放器参数。`ads`（广告域名黑名单）字段已按要求移除。

---

## ⚠️ 上传之前先看这一条

`tvbox.json` 里有 **32 个本地文件引用**（`./` 开头的路径），它们必须和配置一起上传，**缺了对应站点直接空白**。当前缺 31 个，完整清单见 **[依赖清单.md](依赖清单.md)**。

最关键的是 `./jar/spider.jar` —— 所有 `csp_XXX` 源都靠它，缺了这个文件，一百多个站点全部打不开。

自查一条命令：

```powershell
python tools/check.py
```

它会列出每个本地依赖是「有」还是「缺」、被哪个站点引用。

---

## 一、目录结构

```
tvbox-config/
├── tvbox.json              # 接口主文件（客户端填它的地址）
├── 依赖清单.md              # 32 个本地依赖的逐项清单与现状
├── tvboxtv.txt             # lives 里 "ipv6" 引用的直播源
├── lives.txt               # 备用直播源模板
├── repos.json              # 多仓聚合示例
├── jar/                    # ← 放 spider.jar
├── js/                     # ← 放 drpy 脚本（15 个）
├── py/                     # ← 放 pyspider 脚本（10 个）
├── json/                   # ← 放站点数据文件（5 个）
├── examples/sites-示例.json
├── tools/check.py          # 自检工具
├── .github/workflows/check.yml
└── README.md
```

---

## 二、补齐依赖（必做）

从你原来那份接口包里，把下面这些目录**整个复制过来**，保持相对路径不变：

| 复制到 | 从原接口包里拿 | 数量 |
|---|---|---|
| `jar/` | `spider.jar` | 1 |
| `js/` | 所有 `.js`（豆瓣、茶杯狐、新闪雷、优酷、腾云驾雾…） | 15 |
| `py/` | 所有 `.py`（Ncat、Didahd、ITalkBBTV、华数…) | 10 |
| `json/` | `ky4kbgq7b273.json`、`SEJY.json`、`XXKT.json`、`CZKT.json`、`GZKT.json` | 5 |

复制完再跑一次 `python tools/check.py`，全部显示「有」再上传。

### 关于 spider.jar 的 md5

`spider` 写的是：

```
./jar/spider.jar;md5;ace1ab7192d06f9b897e6da908d2aa63
```

用的是原来那份 jar 就不用动；**换了 jar 必须重算**，否则客户端校验失败、全部爬虫源失效：

```powershell
python tools/check.py --md5 jar/spider.jar
```

---

## 三、推到 GitHub

### 1. 建仓库

GitHub → `+` → New repository → 名称 `tvbox-config`。

**建议选 Private**：仓库里是第三方 spider.jar 和上百个站点规则，Private 只有你自己能拉取，能少很多麻烦。私有仓库不能开 Pages、也不能走 jsDelivr，但**可以走 GitHub 的私有 raw 直链**（下文给做法）。

### 2. 上传

网页方式：`Add file` → `Upload files`，把 `tvbox-config` 文件夹里的内容整体拖进去（`.github`、`jar`、`js`、`py`、`json` 都是隐藏/多文件目录，Windows 先在「查看」里勾选“显示隐藏的项目”；文件多时用命令行更快）。

命令行方式（推荐，能一次带上全部依赖）：

```powershell
cd G:\豆包\tvbox-config
git init
git add .
git commit -m "init tvbox config"
git branch -M main
git remote add origin https://github.com/你的用户名/tvbox-config.git
git push -u origin main
```

### 3. 拿接口地址

| 仓库类型 | 地址写法 | 实测（2026-12-12 本机网络） |
|---|---|---|
| Public + 开 Pages | `https://用户名.github.io/tvbox-config/tvbox.json` | ✅ 可访问 |
| Public | `https://cdn.jsdelivr.net/gh/用户名/tvbox-config@main/tvbox.json` | ✅ 可访问，有缓存延迟 |
| Private | `https://raw.githubusercontent.com/用户名/tvbox-config/main/tvbox.json` + 带 token 的请求头 | ⚠️ 裸链接要鉴权，且本机直连 raw 超时 |
| 任意 | `https://raw.githubusercontent.com/...` 裸链 | ❌ 超时，不要用 |

**Public 仓库走 Pages 最省事**：`Settings` → `Pages` → Source 选 `Deploy from a branch` → 分支 `main`、目录 `/ (root)` → Save，等约 1 分钟。

**Private 仓库**：TVBox 只发一个 GET，没法加 Authorization 头，所以私有仓库的实际解法是 —— 把 `tvbox.json` 和全部依赖放在一台能访问的机器上（家里的 NAS / 软路由装个 Nginx / 直接 `python -m http.server`），地址写成 `http://192.168.1.x:8000/tvbox.json`。局域网内所有电视都能订阅，改动即时生效，也不涉及公开分发。

### 4. 填进客户端

TVBox / 影视仓 → 设置 → 配置地址 → 粘贴地址 → 确定 → **重启客户端**。

---

## 四、几个一定会遇到的问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 所有点播分类空白 | `./jar/spider.jar` 没上传，或 md5 不匹配 | 补 jar + 核对 md5 |
| 部分分类空白 | 对应的 `.js` / `.py` / `.json` 没上传 | 看 `依赖清单.md` 对照补齐 |
| js / py 站点点了没反应 | 客户端不支持 drpy / pyspider（不是所有 TVBox 分支都支持） | 换支持 js/py 源的客户端版本 |
| 弹幕没有 | `danmaku` 指向 `http://127.0.0.1:9978/...`，这是**客户端本机**的接口，只有部分客户端自带该本地服务 | 不支持就删掉 `danmaku` 字段 |
| 哔哩相关站点提示 cookie | `ext.cookie` 也是 `127.0.0.1:9978/file/TVBox/bili_cookie.txt`，需要在客户端本地放 cookie 文件 | 自己登录后导出 cookie 放到该路径 |
| 改了文件客户端没变化 | Pages / jsDelivr 有缓存 | 重启客户端；地址后加 `?v=20261212` 变体 |
| 直播分类空的 | 直播源失效（第三方源常态） | `python tools/check.py --net` 看哪路挂了，删掉或换源 |
| 提示「配置格式错误」 | JSON 语法错 / BOM / 非 UTF-8 | `python tools/check.py` 会指到第几行第几列 |

---

## 五、多仓

`repos.json` 换掉用户名后，可以把多个接口聚合成一个订阅地址：

```json
{
  "urls": [
    {"url": "https://你的地址/tvbox.json", "name": "我的主仓"},
    {"url": "https://另一个地址/tvbox-备用.json", "name": "备用仓"}
  ]
}
```

---

## 六、合规说明

接口文件本身只是一份 JSON 目录，不包含任何视频内容；`spider.jar` 及各 js/py 脚本的著作权属于原作者，重新分发前请看清其授权方式。请自行确认源站与内容的授权情况，尤其是第三方影视站与直播流。本仓库不提供任何片源，也不对第三方源的可用性、合法性做担保。
