# 装到 NAS 或一直开着的电脑

电脑关了，画面就不更新。家里有 NAS、小主机或服务器时，把取数据和画图搬过去。

**先在电脑上全部跑通，再搬。** 越狱和首次连接仍然要用电脑。

需要：NAS 能用 SSH 登录，装了 Docker。让用户自己配好 SSH 密钥登录（`ssh-copy-id 用户@NAS`），**不要让他把 NAS 密码发在对话里**。

1. 把本 skill 文件夹复制到 NAS，例如 `/volume1/docker/kindle-desk`。
2. 把电脑上的 `~/.kindle-desk` 复制成它里面的 `state` 文件夹（含连接 Kindle 的密钥，权限设为只有自己可读）。不用复制 `out`、`demo`、`backup`。
3. 在 NAS 上运行：`docker compose -f docker/compose.yml up -d --build`。
4. 检查：`docker exec kindle-desk python scripts/desk.py doctor`，再看 `docker logs kindle-desk`。
5. 看到画面更新以后，在电脑上 `schedule --remove`，避免两边同时更新。

## Agent 页怎么办

任务和工作记录在电脑上，不在 NAS 上。在电脑上设置：

```
desk.py set nas="用户@NAS:/volume1/docker/kindle-desk/state/data"
```

以后每次 `desk.py task …` 会自动把任务送到 NAS；`desk.py sync` 会连同近 14 天的工作时间一起送过去，可以让系统每小时运行一次。

## 其他

- 时区默认是 `Asia/Shanghai`，用环境变量 `TZ` 改。
- TeslaMate 也在这台 NAS 上时，`car.psql` 不能用 `docker exec`（容器里没有 docker），改成从 NAS 定时把结果写进 `state/data/car.json`，查询语句在 `scripts/teslamate-*.sql`。
- 卸载：`docker compose -f docker/compose.yml down`，再删掉文件夹。
