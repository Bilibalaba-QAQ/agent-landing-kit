# 第三方组件声明（THIRD PARTY NOTICES）

本目录内以下文件为第三方开源组件原样分发，**不适用本仓库根目录的 MIT License**，以其自身许可证为准：

| 组件 | 版本 | 文件 | 来源 | 许可证 |
|---|---|---|---|---|
| asciinema-player | v3.10.0 | `asciinema-player.min.js`、`asciinema-player.css` | https://github.com/asciinema/asciinema-player | **Apache-2.0** |

说明：
- 许可证全文见同目录 `LICENSE-asciinema-player.txt`（取自上游 v3.10.0 标签的 `LICENSE`，该版本 `package.json` 的 `license` 字段同为 `Apache-2.0`）。
- 两个文件未做修改。asciinema-player 只用于 slides 里「终端实录回放」这一可选内嵌功能；不用该功能可删掉这两个文件，模板自带的纯 CSS/JS 打字机终端（`.term`）可替代。
