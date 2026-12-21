# GED 教材目录

本目录只保存本机已授权的 Academy 原创练习与来源指针。不抓取 ged.com 或其他网站，不复制商业教材或官方试题。

允许的操作：

- `collect_ged_resource`：仅从 `config/ged_materials.json` 列出的本地源复制
- `write_ged_material`：需要目录内 `GED_WRITE` 权限文件
- 路径必须是单层文件名，拒绝 `..` 与符号链接逃逸
- 每次 collect / write / 拒绝都会追加 `audit.jsonl`

本平台不是 GED Testing Service。
