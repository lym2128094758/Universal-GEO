# Docker 验收准备

**NEEDS_ENVIRONMENT_TEST**。当前会话缺少 Docker、已配置的 WSL2 和管理员权限。下列步骤留给已配置 Docker 的验收环境执行。

在仓库根目录以 PowerShell 执行。给专用验收项目准备本地 .env，POSTGRES_PASSWORD 使用本机生成的密码。Compose 使用独立项目名与数据库卷，端口 5432 须可用。

```powershell
docker compose -p geo-acceptance --profile acceptance --profile test config --quiet
docker compose -p geo-acceptance up -d --wait db
docker compose -p geo-acceptance run --rm migrate
docker compose -p geo-acceptance exec -T db psql -U geo -d geo -v ON_ERROR_STOP=1 -c "SHOW server_version" -c "SELECT version_num FROM alembic_version" -c "SELECT extname, extversion FROM pg_extension ORDER BY extname" -c "SELECT '[1,0]'::halfvec <-> '[0,0]'::halfvec"
$dbContainer = docker compose -p geo-acceptance ps -q db
docker inspect --format '{{.HostConfig.Memory}}' $dbContainer
docker compose -p geo-acceptance exec -T db sh -c 'if test -f /sys/fs/cgroup/memory.max; then cat /sys/fs/cgroup/memory.max; else cat /sys/fs/cgroup/memory/memory.limit_in_bytes; fi'
docker compose -p geo-acceptance run --rm smoke
docker compose -p geo-acceptance down
```

验收记录须包含 Compose 版本、镜像摘要、服务健康状态、迁移版本 0003_transition_evidence、扩展版本、距离查询值 1.0、Docker 和 cgroup 各自报告的 2147483648 字节，以及 smoke 完整结果。若集成测试跳过，须补齐测试连接后复跑。数据库健康检查会验证 PostgreSQL 主版本和 vector、btree_gist 扩展。迁移和 smoke 依赖数据库健康状态，并以各自退出码反映成败。

静态测试只检查 YAML、健康检查命令、2 GiB 声明和服务接线。镜像运行、容器健康、容器内迁移与读写、扩展及内存限额实效均为 NEEDS_ENVIRONMENT_TEST。
