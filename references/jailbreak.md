# 越狱

以 kindlemodding.org 的说明为准，本页只讲怎么选、要注意什么。开始前打开 `check` 给出的那个方法的网页，读完再动手；网页和本页不一样时听网页的。

## 选方法

`desk.py check 型号 固件` 实时读取官方支持列表。有多个结果时，优先选不需要注册账号的，再选页面里步骤最少的。支持 SpiderCat 就用它：只要点开一本书。

结果为空，说明固件太新或机器太特殊。告诉用户先别升级，过一段时间再查。

## 开始前

1. `backup` 已经完成。
2. 电量 50% 以上。
3. **防止中途自动升级**：把 Kindle 的存储填到只剩 50–100 MB。拷进去的填充文件放在单独的文件夹里，事后好删。官方页面另有要求的（例如 SpringBreak 反而需要空间）按页面做。
4. 删掉 Kindle 根目录里 `update` 开头的 `.bin` 文件。
5. 告诉用户风险，得到同意。

## SpiderCat 的过程

1. 从官方页面下载 `spidercat.azw3`，拷进 `documents`，弹出。也可以用 Kindle 自己的浏览器打开 `kindlemodding.org/spidercat` 直接下载。
2. **Wi-Fi 一直开着。** 用户在书库点开 SpiderCat。
3. 白屏几秒是正常的，然后文字往下滚。跳出 application error 不用管。
4. Kindle 自己重启，完成。它会自动挡住以后的系统升级。
5. 最后一行是 `abort:no-firm`：型号或固件不在支持范围，停下来重新核对。

## 装 KOReader

看板借用它自带的 SSH 程序。在 Kindle 首页的搜索框输入：

```
;kpm update
;kpm install koreader
```

每条输入后等它回到首页。**同一时间只能有一个 kpm 在运行**，两个一起跑会把安装包写坏。

没有 `kpm` 的方法（多见于老型号），按官方 Post Jailbreak 页面装 KOReader。

## 不要做

- 不要改系统分区。这个 skill 只写 `/mnt/us`。
- 不要照抄几年前的教程。
- 不要把 Kindle 交给来路不明的"一键越狱"。
