# Agentic Robotics Seminar 网站

纯静态网站，不依赖网络（字体已打包在 `assets/fonts/`），双击 `index.html` 即可在浏览器里预览。

## 文件结构

| 路径 | 内容 |
| --- | --- |
| `index.html` | 整个网站只有这一页：teaser 图、Overview、Schedule（点击跳到各人自己的主页）、Organizers |
| `data/seminar.json` | **所有内容的唯一来源**（文案、speaker、organizer、teaser 出处） |
| `build.py` | 根据 `seminar.json` 重新生成 `index.html` |
| `assets/style.css` | 样式 |
| `assets/teaser.jpg` | 首页顶部的 teaser 图（8 位 speaker 项目视频各取一帧，4×2 拼图） |
| `assets/people/` | speaker / organizer 照片（可选） |

## 修改内容

只改 `data/seminar.json`，然后运行（只需要 Python 3 标准库）：

```
python3 build.py
```

不要直接改 `index.html`，下次 build 会被覆盖。

常见操作：

- **改首页那段话**：`seminar.overview`。
- **speaker 确认了**：把该 speaker 的 `status` 从 `tentative` 改成 `invited` 或 `confirmed`，填 `date`（格式 `2027-01-20`）和 `talk_title`。有日期的 talk 自动排在前面并按日期排序，没日期的显示 “Date TBA”。
- **加一位 speaker**：在 `speakers` 里复制一段，改 `slug`、姓名、单位、`homepage`（点击后跳转的地址）和 `known_for`（“Related work” 后面显示的文字）。
- **加一位 organizer**：在 `organizers` 里加一项（`slug`、`name`、`affiliation`、`homepage`）。`homepage` 留空则名字不带链接。每行显示三位。
- **teaser 图**：替换 `assets/teaser.jpg` 即可；图下方的出处由 `seminar.teaser.credits`（`[名称, 链接]` 列表）生成。删掉 `seminar.teaser` 这一段则不显示。
- **入会链接**：`seminar.join_url`，填了之后会显示在 Schedule 标题下面。
- **照片**：把 `<slug>.jpg` 放进 `assets/people/` 后重新 build；没有照片时显示姓名缩写。

## 发布前请核对

- teaser 图里的画面来自各位 speaker 的项目视频，版权归原作者；对外发布前建议和他们打个招呼。
- 名单目前全部标为 Tentative。对外发布前请先确认每位 speaker 同意被列出。
