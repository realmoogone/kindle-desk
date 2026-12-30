# 接数据

设置都用 `desk.py set 键=JSON` 写入 `~/.kindle-desk/config.json`。复杂的可以直接编辑这个文件。

## 天气

`desk.py init --city 苏州`。同名城市会列出来，选错了就把 `city` 改成正确的 `{"name","lat","lon"}`。只用城市级坐标。数据来自 Open-Meteo，不需要密钥。

## 阅读

不用设置。每次更新时从 Kindle 读书名、进度和划线。

## 人物

写 `~/.kindle-desk/data/people.json`，格式看 `scripts/demo.py` 里的例子：`center` 主角，`inner` 最多 6 人，`outer` 最多 10 人，关系最多 6 个字，写的是"他是主角的谁"。

**不能剧透。** 先看 `reading.json` 的进度，再问用户读到第几章，只写到那里，`until` 注明写到哪一章。拿不准的关系去核对，不要编。

## 家（Home Assistant）

让用户在 HA 的"个人资料 → 安全"里新建长期访问令牌，自己写进 `~/.kindle-desk/secrets.env`：

```
HA_TOKEN=……
```

然后设置（实体名从用户的 HA 里查）：

```json
"homeassistant": {"url": "http://192.168.1.10:8123"},
"home": {
  "rooms": [{"name": "客厅", "temp": "sensor.x", "ac": "climate.x", "light": "light.x", "humidity": "sensor.z"}, {"name": "餐厅", "light": "light.w"}],
  "alerts": [{"name": "扫地机拖布", "entity": "sensor.y", "below": 10, "do": "更换"}]
}
```

最多八行，按写的顺序从上到下。除了 `name` 都可以不写：没有温度计的房间只显示灯的状态。先把用户 HA 里所有带温度或灯的房间列出来，让他挑。

## 车

有 TeslaMate（只读查询，能画出全部路线）：

```json
"car": {"source": "teslamate", "psql": ["docker","exec","-i","teslamate-database-1","psql","-U","teslamate","-d","teslamate","-X","-q","-At"]}
```

在别的机器上就在前面加 `"ssh","主机名"`。默认不显示停车地点，要显示加 `"show_place": true`。

其他电动车接进 HA 的：

```json
"car": {"source": "homeassistant", "entities": {"battery": "sensor.a", "range": "sensor.b", "charging": "binary_sensor.c", "month_km": "sensor.d"}}
```

路线画在地图上，并标出到过的城市。自带中国区域的底图；路线在别的国家时运行 `desk.py map`，它下载全世界的底图再在本机裁剪，不会把位置发出去。底图精度适合跨城市的路线，只在一个城市里开的话，地图上看不到街道。

没有路线时，画面换成电量圆环。想画骑行或跑步路线，把轨迹存成 `data/tracks.json`：`[[[纬度,经度],…],…]`。

提醒用户：路线图会暴露住址，拍照或录像前先把 `car` 从 `pages` 里去掉。公开发布带中国地图的画面，还要遵守地图审核的规定。

## 加一页自己的

1. 写一个采集程序，把结果存成 `data/名字.json`。
2. 在 `pages.py` 里写画图函数，加进 `NAMES`、`BUILD`、`NEEDS`。
3. 读 [design.md](design.md)，`preview` 看图。
