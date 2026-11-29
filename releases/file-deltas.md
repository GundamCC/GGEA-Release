# Windows x64 在线更新附件

支持文件级增量的客户端从主仓库确定目标版本，再从本仓库同名标签选择与安装版本匹配的增量 ZIP 和 SHA-256 校验文件。首次安装或手动更新请使用[主仓库完整包](https://github.com/GundamCC/GGEA-SD-Gundam-G-Generation-Eternal-Assistant/releases/latest)。

主仓库的发布工作流从已发布的 Windows x64 完整包生成增量附件。每个 ZIP 对应一个旧版本和一个目标版本，内含变更文件、配置默认值及目标文件清单。客户端校验后在独立目录重建正式包并执行安装。

v1.5.20.0 和 v1.5.20.1 客户端使用[旧版兼容清单](../compat/latest/release.json)，当前可直接升到 v1.5.23.0。请先点「检查更新」，再点「下载更新」。客户端会校验文件索引，从主仓库完整 ZIP 按需下载变化的文件。每次公开新的主仓库正式版时，都要同步这份清单和对应版本的索引，确保版本号、包名、大小和 SHA-256 与主仓库正式包一致。

增量标签用于程序按版本查询。历史过渡 Release 和原有下载地址保留。发布步骤与所需权限见[主仓库发布说明](https://github.com/GundamCC/GGEA-SD-Gundam-G-Generation-Eternal-Assistant/blob/main/docs/release-migration.md)。

旧客户端验收由 `Verify legacy client upgrade` 工作流执行。它响应正式增量 Release、主仓库通知或手动运行，并定时补查漏发的通知。成功时，`compat/latest/verified.json` 记录测试基线、正式包摘要、实际下载字节数、校验文件数和 Actions 运行链接。
