# 首次连接

原理：把一个 `.sh` 放进 `documents`，越狱后的 Kindle 会把它显示成一本书，点开就运行。这本"书"放入电脑的公钥，打开 2222 端口的 SSH。只认密钥，不接受密码，也不开 telnet。

1. `desk.py init`，再 `desk.py pair --to <Kindle 盘符>`（例如 `H:\`）。盘符不出现的新型号，先 `pair` 生成文件，再用文件管理器拷进 `documents`。
2. 弹出 Kindle 并拔线。插着数据线时 Kindle 是 U 盘，连不上网。
3. 用户在书库下拉刷新，点开 **Kindle Desk**。屏幕上会显示 `IP: …`。
4. `desk.py set ip=<那个地址>`，然后 `desk.py doctor`。
5. 建议在路由器里给 Kindle 固定地址，不然换了 IP 要重新设置。

屏幕提示 `Install KOReader first`：回到 [jailbreak.md](jailbreak.md) 的最后一步，装好后再点一次这本书。

连不上时依次看：

- Kindle 睡着了：按电源键唤醒，再点一次那本书，它会保持 30 分钟不睡。
- 电脑和 Kindle 不在同一个网络。很多路由器的访客网络、有线口和无线之间是隔开的。
- 开了代理或 VPN：确认局域网地址直连。
- `Permission denied`：再点一次那本书，它会修好密钥文件的权限。
