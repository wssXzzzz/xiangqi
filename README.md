# 中国象棋局域网服务

一个基于 Python 标准库的中国象棋网页服务，支持：

- 单机对战电脑
- 账号注册 / 登录
- 局域网玩家匹配对战
- 单机自动悔棋
- 玩家对战悔棋申请与同意

## 环境要求

- macOS / Windows / Linux
- Python 3.9 或更高版本

本项目不依赖第三方 Python 包。

## 启动方式

### macOS 双击启动

直接双击：

- `start_xiangqi.command`

停止服务可双击：

- `stop_xiangqi.command`

### Windows 双击启动

直接双击：

- `start_xiangqi.bat`
- `stop_xiangqi.bat`

如果你的机器已经安装 Python 3，脚本会自动尝试使用：

- `py -3`
- 或 `python`

### 命令行启动

在项目目录执行：

```bash
python3 server.py --host 0.0.0.0 --port 8000
```

启动后可在本机打开：

```text
http://127.0.0.1:8000
```

如果同一局域网下的其他设备要访问，请打开：

```text
http://你的电脑局域网IP:8000
```

## 使用说明

### 单机模式

1. 注册或登录一个账号
2. 点击“与电脑对战”
3. 进入棋局后点击“悔棋”，会直接生效

### 玩家对战模式

1. 两个玩家分别在各自浏览器中注册或登录不同账号
2. 两边都点击“玩家匹配”
3. 匹配成功后开始对局
4. 如果一方点击“悔棋”，另一方会看到“同意悔棋 / 拒绝悔棋”

## 测试

运行全部测试：

```bash
python3 -m unittest -v
```

## 项目结构

```text
engine.py            棋规与电脑 AI
service.py           账号、匹配、悔棋与对局服务层
server.py            HTTP 服务入口
static/              前端页面、样式和交互
test_engine.py       棋规测试
test_service.py      账号 / 匹配 / 悔棋测试
```

## 发布到 GitHub 后如何给别人使用

别人拿到仓库后，只需要：

```bash
git clone <你的仓库地址>
cd <仓库目录>
python3 server.py --host 0.0.0.0 --port 8000
```

然后在浏览器访问：

```text
http://127.0.0.1:8000
```

如果想让同网其他设备一起玩，就把本机局域网 IP 发给对方即可。

## License

本项目默认使用 MIT License，详见 `LICENSE` 文件。
