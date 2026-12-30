# 排查

先运行 `desk.py doctor`，再看 `~/.kindle-desk/desk.log`（电脑）和 `/mnt/us/kindle-desk/desk.log`（Kindle）。

| 现象 | 原因和处理 |
|---|---|
| 插电后先看到旧画面 | 正常。新画面要等连上 Wi-Fi，一般在一分钟内 |
| 画面一直不变 | 电脑睡了或关了；`once` 看报错 |
| Kindle 不在线 | 没插电时大部分时间在睡觉，每小时醒约一分钟，正常。要马上连它，按电源键点亮。插着电还不在线，看 Wi-Fi 和 IP 有没有变 |
| 锁屏后先闪过原来的封面 | 正常，约 3 秒后换成看板 |
| 不插电时画面没更新 | 看 Kindle 日志。有 `woke up` 但后面是 `no new pages`，说明电脑没开、不在同一个网络，或者 Wi-Fi 连得慢。定时唤醒后系统不会自己开 Wi-Fi，`desk.sh` 用 `sendPendingResume` 让它补发恢复事件；别的固件没有这个属性时，日志里会有 `Wi-Fi still off` |
| 插着电却当成没插 | 有的型号充满后 `online` 会变成 0。看 `/sys/class/power_supply/*/` 里哪个值跟着插拔变化，改 `desk.sh` 的 `plugged` |
| 重启后不显示 | 有的越狱方法没有开机钩子，重启后点一次 Kindle Desk 这本书 |
| 不能翻页 | 插着电、锁着屏才能翻页。不行就到 `/proc/bus/input/devices` 找出名字，加进 `desk.sh` 的 `input_on`。也可以改成自动翻页：`set rotate_minutes=5` 后重新 `install` |
| 画面方向或大小不对 | `ssh` 上去运行 `eips -i`，核对 `size` |
| 车页只有路线没有地图 | 路线不在自带底图的范围里，运行 `desk.py map` |
| 画面有残影 | 每次换页都会全屏刷新；还有残影就翻一页 |
| 想看书 | 按电源键，不用拔电。想停用看板：Kindle 上建一个空文件 `/mnt/us/kindle-desk/off`，删掉就恢复 |

长期插着电会加快电池老化。隔一段时间看一眼外壳，鼓起来就停用。
