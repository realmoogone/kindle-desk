# 排查

先运行 `desk.py doctor`，再看 `~/.kindle-desk/desk.log`（电脑）和 `/mnt/us/kindle-desk/desk.log`（Kindle）。

| 现象 | 原因和处理 |
|---|---|
| 插电后先看到旧画面 | 正常。新画面要等连上 Wi-Fi，一般在一分钟内 |
| 画面一直不变 | 电脑睡了或关了；`once` 看报错 |
| Kindle 不在线 | 没插电时会休眠，正常。插着电还不在线，看 Wi-Fi 和 IP 有没有变 |
| 拔电后没有马上回到书 | 阅读界面重启约需 45 秒 |
| 重启后不显示 | 有的越狱方法没有开机钩子，重启后点一次 Kindle Desk 这本书 |
| 不能翻页 | 看 Kindle 日志里 `input:` 一行。`keys=none touch=none` 说明设备名没匹配上，到 `/proc/bus/input/devices` 找出名字，加进 `desk.sh` 的 `input_on`。也可以改成自动翻页：`set rotate_minutes=5` 后重新 `install` |
| 画面方向或大小不对 | `ssh` 上去运行 `eips -i`，核对 `size` |
| 车页只有路线没有地图 | 路线不在自带底图的范围里，运行 `desk.py map` |
| 画面有残影 | 每次换页都会全屏刷新；还有残影就翻一页 |
| 想临时看书，不拔电 | Kindle 上建一个空文件 `/mnt/us/kindle-desk/off`，删掉就恢复 |

长期插着电会加快电池老化。隔一段时间看一眼外壳，鼓起来就停用。
