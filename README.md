# dsh-dead-end-check

[中文](#中文)

A DeepSeek Harness plugin that adds the **dead-end-check** skill: the model steps back and checks whether a piece of work is stuck in a dead end, whether the estimate of what is left is wrong, and whether there is a simpler way. A script leads the steps and verifies every quote against the progress record; you decide the direction. The check changes nothing.

The skill included in this plugin (`skill/dead-end-check/`) is identical to the GitHub edition: https://github.com/40n14/dead-end-check. Requires Python 3.8 or newer.

## Install

**From the plugin market** (DSH's custom plugin indexes are an experimental feature):

1. In DSH, open **Plugins** and enable **Custom plugin indexes** under **Experimental plugins**.
2. In the **Discover** tab, add the following index source:
   `https://raw.githubusercontent.com/40n14/dsh-dead-end-check/main/index.json`
3. Install **Dead-end check**.

**From a local folder:**

```
git clone https://github.com/40n14/dsh-dead-end-check
```

In DSH, open **Plugins** > **Add plugin** and select the cloned folder.

**Without the plugin:** Copy the skill folder to `~/.dsh/skills/` (or `~/.agents/skills/`). DSH recognizes it without a restart.

## Use

Start a session, ask "are we stuck here?" or "is there a simpler way?", and tell the model where the progress record of the work is. It does a two-minute practice round, collects the facts with quotes, checks six known dead-end patterns and, at the default depth, recommends one way forward with one question for you.

## Licence

MIT. See `LICENSE`.

---

## 中文

DeepSeek Harness 插件，提供 **dead-end-check** 技能：让模型停下来检查一件活是不是走进了死胡同、「还剩多少」是不是估错了、有没有更简单的办法。脚本带着走每一步，并拿进度记录核对每一句引文；往哪走由你定。检查本身什么都不改。

插件中包含的技能（`skill/dead-end-check/`）与 GitHub 版本相同：https://github.com/40n14/dead-end-check 。需要 Python 3.8 及以上版本。

### 安装

**从插件市场安装**（DSH 的自定义插件索引目前为实验性功能）：

1. 在 DSH 中打开「插件」，在「实验性插件」下启用「自定义插件索引」。
2. 在「发现」页添加以下索引源：
   `https://raw.githubusercontent.com/40n14/dsh-dead-end-check/main/index.json`
3. 安装「死胡同检查」。

**从本地文件夹安装：** 先执行 `git clone https://github.com/40n14/dsh-dead-end-check`，然后在 DSH 中通过「插件」>「添加插件」选择该文件夹。

**不安装插件：** 将技能文件夹复制到 `~/.dsh/skills/`（或 `~/.agents/skills/`），DSH 无需重启即可识别。

### 用法

开始一个会话，问「是不是走进死胡同了」或「有没有更简单的办法」，并告诉模型这件活的进度记录在哪。模型先做两分钟摸底题，再附原文列出事实、对照六种死胡同；按默认深度，最后推荐一种走法，只问你一个问题。

### 许可

MIT，见 `LICENSE`。
