# Windows x64 在线更新附件

支持文件级增量的客户端从主仓库确定目标版本，再从本仓库同名标签选择与安装版本匹配的增量 ZIP 和 SHA-256 校验文件。首次安装或手动更新请使用[主仓库完整包](https://github.com/GundamCC/GGEA-SD-Gundam-G-Generation-Eternal-Assistant/releases/latest)。

主仓库的发布工作流从已发布的 Windows x64 完整包生成增量附件。每个 ZIP 对应一个旧版本和一个目标版本，内含变更文件、配置默认值及目标文件清单。客户端校验后在独立目录重建正式包并执行安装。

v1.5.20.0 和 v1.5.20.1 可在软件内直接升级到 v1.5.22.0。旧客户端通过更新源取得[兼容清单](../compat/v1.5.22.0/release.json)，按文件索引从主仓库完整 ZIP 下载变化的文件。更新页已提示下载失败时，重新检查更新后重试即可。

增量标签用于程序按版本查询。历史过渡 Release 和原有下载地址保留。发布步骤与所需权限见[主仓库发布说明](https://github.com/GundamCC/GGEA-SD-Gundam-G-Generation-Eternal-Assistant/blob/main/docs/release-migration.md)。
