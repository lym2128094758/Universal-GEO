# 本机差异备份与独立演练

在工作台「备份与恢复」建立两份同一数据库的完整快照。命令行从项目根运行，使用项目虚拟环境。以下 PowerShell 示例中，父本和目标均为本机快照清单中的完整编号。

```powershell
. ./scripts/Geo-Database.ps1
$python = ".venv/Scripts/python.exe"
$env:PYTHONUTF8 = "1"
$info = & $python scripts/geo_delta.py create $parent $current | ConvertFrom-Json
$info | ConvertTo-Json | Set-Content -Encoding utf8 -NoClobber "delta-$($info.id).json"
& $python scripts/geo_delta.py check $parent $info.id --sha256 $info.sha256
& $python scripts/geo_delta.py drill $parent $info.id --sha256 $info.sha256
```

将首次得到的摘要和编号独立留存。check 验证父本、目标清单、差异集合和各个内容摘要。materialize 只重建文件。drill 在随机新目录物化，再创建临时验证库并复核每张表、序列和关联文件。验证后移除本次验证库，原始完整快照、差异包以及重建文件都保留。演练分支位于本机 Studio 的 recovery/delta-drills 下。

当前按对象文件和整表 COPY 判断变化。只要大表发生一处变动，整张表仍需复制。恢复必须保留完整父本和差异包，独立摘要用于核对内容一致性。全部快照含本机资料，禁止放进工程审查包。
