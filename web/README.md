# Prompt Atlas 网页预览

两个页面读取 Prompt Atlas 项目中的真实库数据。CineLex 读取本地预设数据和预览文件。风格提示词可以读取 Workbench 软链接或解压后的 [GitHub 下载包](https://github.com/xiao7477/prompt-atlas/releases)。

```sh
npm ci
npm run dev
```

打开终端打印的本地地址。顶部「原子预设」和「风格提示词」分别进入两个页面。右上角可切换浅色和深色模式，设置会随导航保留。

- 风格提示词支持中文视觉特征、目录和关键词筛选，卡片主封面示例 JSON 复制、正文变量编辑与完整提示词复制，画面比例可手填，原图可在页内放大。支持原图、提示词文本和结构化模板下载。
- CineLex 支持按图片或视频、类别和子类别筛选。选中的预设按 Workbench 的分组规则组合，可追加画面描述并切换输出语言。组合预览可查看和移除已选卡片，并立即更新完整提示词。

`npm run build` 生成与本地预览一致的静态页面，输出到 `dist/`。CineLex 读取本地封面，Style Prompts 保留自有示例图和原图下载。使用 `npm run preview` 可打开构建结果。

如需另行制作公开构建，运行 `ATLAS_PUBLIC_BUILD=1 npm run build -- --outDir dist-public`，输出单独保存在 `dist-public/`。

网页顶部的「下载源文件」会在新标签页打开 Prompt Atlas 的 GitHub Releases。可在构建环境设置 `VITE_ATLAS_DOWNLOAD_URL` 指向其他下载页。

如需切换来源，可用 `ATLAS_STYLE_LIBRARY` 指定风格库，或用 `ATLAS_PROJECT_ROOT` 指定包含 `libraries/` 的项目根目录。

## Cloudflare Pages

在 `web/` 运行 `npm ci && npm run build:pages`，输出目录为 `dist-public`。构建使用 `pages-assets/` 中的风格预览数据，并写入 Prompt Atlas 的 Releases 下载链接。工作台风格库更新后，在 `web/` 运行 `npm run stage:styles` 刷新预览数据，将变更随源码提交。原始 PNG 随 Style Prompts 下载包更新。
