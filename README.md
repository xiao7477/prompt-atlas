# Prompt Atlas · 提示词图鉴

Prompt Atlas 收录可组合的 CineLex 原子预设和 Style Prompts 风格提示词。

| 内容 | 下载与说明 |
| --- | --- |
| CineLex | [原子预设库](libraries/cinelex/)，含 261 项预设、260 张封面和 49 段预览视频 |
| Style Prompts | [风格提示词下载说明](libraries/style-prompts/)，含 191 条提示词和 764 张原始 PNG |
| 三维制作工程 | [Blender 场景与重建说明](libraries/cinelex/projects/motion-scene/)，含 3 份场景、4 个角色及使用的环境素材 |
| 网页源码 | [构建说明](web/README.md)，支持浏览、筛选、组合和复制提示词 |

到 [GitHub Releases](https://github.com/xiao7477/prompt-atlas/releases) 获取独立库文件。Release 的 **Source code (zip)** 包含整个仓库文件及三维工程。

## 本地看网页

1. 在 Releases 下载 `Style-Prompts.aigclibrary.zip`，将其中的 `style-prompts.aigclibrary` 文件夹解压到 `libraries/style-prompts/`。
2. 使用 Node.js 22，在 `web/` 运行：

   ```sh
   npm ci
   npm run dev
   ```

3. 打开终端打印的地址。

Cloudflare Pages 连接此仓库的 `main` 分支，将根目录设为 `web`，构建命令设为 `npm ci && npm run build:pages`，输出目录设为 `dist-public`，并设置 `SKIP_DEPENDENCY_INSTALL=1`。构建直接使用仓库中的网页预览数据，原始 PNG 可从同仓库的 Releases 下载。

第三方示例和素材的来源及许可见对应预设数据、风格条目与[三维资产说明](libraries/cinelex/projects/motion-scene/README.md#素材来源)。
