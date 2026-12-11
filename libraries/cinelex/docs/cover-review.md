# CineLex 封面验收记录

## 2026-12-10

用户确认已逐一验证当前这套封面，全部合规，验收通过。

核验对象为 Prompt Atlas 本地网页正在使用的 CineLex 原子预设封面，共 261 项预设、260 个独立封面文件。使用的封面以[原子预设数据](../data/creative-presets-v2.json)为准，文件校验值见[预览校验清单](../data/media-manifest.json)。

本次已逐项核对本地网页返回的封面路径与预设数据一致，全部封面文件的 SHA-256 与媒体清单一致。

| 文件 | 当前版本 SHA-256 |
| --- | --- |
| `creative-presets-v2.json` | `b5b822994c3c61e65ab4d17ce60032b2929b45300700d54fae43512791dc5654` |
| `media-manifest.json` | `d72c93d09fd5472820f1c875f3d280c046a25061ada129517a95b9342b086804` |

## 2026-12-11 公开网页封面确认

用户确认以工作台创作预设数据库中的图片为准，当前验收的封面可用于 Prompt Atlas 公开网页展示。已按预设 ID 核对工作台目录修订 141，261 项封面路径一致，260 个独立封面文件的 SHA-256 逐一一致。

[公开网页封面清单](../data/public-cover-approvals.json)记录现有构建尚未纳入的 17 项，并以各自包含 SHA-256 的文件路径限定本次确认范围。原有的素材来源和许可记录保留。

| 本次核验文件 | SHA-256 |
| --- | --- |
| `creative-presets-v2.json` | `b5b822994c3c61e65ab4d17ce60032b2929b45300700d54fae43512791dc5654` |
| `media-manifest.json` | `d72c93d09fd5472820f1c875f3d280c046a25061ada129517a95b9342b086804` |
| `public-cover-approvals.json` | `61fafe9fe8c85347ab6cf51cb8976ea6a41d3658a8db07490849ddffbbbff646` |
