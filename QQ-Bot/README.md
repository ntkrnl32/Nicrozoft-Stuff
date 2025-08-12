# QQ群入群申请自动审核机器人

基于NapCat API和bilibili-api库实现的QQ群入群申请自动审核机器人。当指定群组收到入群申请时，机器人会提取申请消息中的B站UID，查询用户等级，并根据等级自动审核或请求人工审核。

## 功能特性

- 🤖 自动提取入群申请消息中的B站UID
- 📊 查询B站用户信息和等级
- ✅ 自动审核：等级大于1的用户自动通过
- 👥 人工审核：不满足条件的申请转发到管理群
- 📝 详细日志记录
- 🔧 灵活的配置选项

## 环境要求

- Python 3.10+
- NapCatQQ（已配置并运行）
- 网络连接（访问Bilibili API）

## 安装步骤

1. **克隆或下载项目文件**

2. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

3. **配置NapCatQQ**
   - 确保NapCatQQ已正确安装和配置
   - 启动NapCatQQ并确保HTTP API可用
   - 配置Bearer Token鉴权（如果启用了鉴权）
   - 默认API地址：`http://localhost:3000`

4. **配置机器人**
   ```bash
   # 复制配置文件
   cp config_example.py config.py
   ```
   
   编辑 `config.py` 文件，修改以下配置：
   ```python
   NAPCAT_URL = "http://localhost:3000"     # NapCat API地址
   NAPCAT_ACCESS_TOKEN = "your_token_here"  # NapCat API访问令牌
   TARGET_GROUP = "你的目标群号"            # 需要审核的群号
   ADMIN_GROUP = "你的管理群号"             # 接收审核通知的群号
   ```

## 使用方法

### 基本使用

1. **启动机器人**
   ```bash
   python nicrozoft-qq-bot.py
   ```

2. **测试功能**
   - 让用户在目标群发送入群申请，消息中包含B站UID
   - 支持的格式：
     - `UID:12345678`
     - `uid:12345678`
     - `12345678`（数字）

### 工作流程

1. **接收申请** - 监听目标群的入群申请
2. **提取UID** - 从申请消息中提取B站UID
3. **查询信息** - 调用Bilibili API获取用户信息
4. **等级检查** - 检查用户等级是否大于1
5. **自动审核** - 满足条件自动通过，否则转人工审核

### 消息格式示例

✅ **支持的格式：**
- `我的B站UID:123456789`
- `uid: 123456789`
- `123456789`
- `我是UP主，UID：123456789，请让我加群`

❌ **不支持的格式：**
- `我想加群`（无UID）
- `111111111111` (无效UID)

## 配置说明

### 主要配置项

<<<<<<< Updated upstream
| 配置项                  | 说明                  | 示例                    |
| ----------------------- | --------------------- | ----------------------- |
| `NAPCAT_URL`            | NapCat API地址        | `http://localhost:3000` |
| `NAPCAT_ACCESS_TOKEN`   | NapCat API访问令牌    | `your_bearer_token`     |
| `TARGET_GROUP`          | 目标群号              | `123456789`             |
| `ADMIN_GROUP`           | 管理群号              | `987654321`             |
| `MIN_BILIBILI_LEVEL`    | 最低等级要求          | `1`                     |
| `BYPASS_BILIBILI_CHECK` | 跳过B站验证           | `False`                 |
| `BILIBILI_CHECK_MODE`   | B站验证模式           | `"api"` 或 `"exist"`    |
| `USE_WBI_AUTH`          | 启用WBI鉴权           | `False`                 |
| `BILIBILI_SESSDATA`     | B站Cookie中的SESSDATA | `your_sessdata`         |
| `BILIBILI_BILI_JCT`     | B站Cookie中的bili_jct | `your_bili_jct`         |
| `BILIBILI_BUVID3`       | B站Cookie中的buvid3   | `your_buvid3`           |
=======
| 配置项 | 说明 | 示例 |
|--------|------|------|
| `NAPCAT_URL` | NapCat API地址 | `http://localhost:3000` |
| `NAPCAT_ACCESS_TOKEN` | NapCat API访问令牌 | `your_bearer_token` |
| `TARGET_GROUP` | 目标群号 | `123456789` |
| `ADMIN_GROUP` | 管理群号 | `987654321` |
| `MIN_BILIBILI_LEVEL` | 最低等级要求 | `1` |
| `BYPASS_BILIBILI_CHECK` | 跳过B站验证 | `False` |
| `BILIBILI_CHECK_MODE` | B站验证模式 | `"api"` 或 `"exist"` |
| `BILIBILI_SESSDATA` | B站Cookie中的SESSDATA（可选） | `your_sessdata` |
| `BILIBILI_BILI_JCT` | B站Cookie中的bili_jct（可选） | `your_bili_jct` |
| `BILIBILI_BUVID3` | B站Cookie中的buvid3（可选） | `your_buvid3` |
>>>>>>> Stashed changes

### 高级配置

- **日志配置**：可调整日志级别和输出文件
- **WebSocket配置**：支持WebSocket事件监听
- **轮询配置**：支持HTTP轮询作为备用方案
- **消息模板**：可自定义审核通知消息格式
- **B站验证跳过**：设置 `BYPASS_BILIBILI_CHECK = True` 可跳过B站用户验证，直接通过所有包含有效UID的入群申请

### B站验证模式

机器人支持两种B站用户验证模式：

#### API模式（默认）
```python
BILIBILI_CHECK_MODE = "api"
```
- 使用bilibili-api库获取用户详细信息
- 检查用户等级是否满足要求
- 自动处理WBI签名和反爬虫机制

#### 存在模式
```python
BILIBILI_CHECK_MODE = "exist"
```
- 仅检查用户是否存在
- 不获取详细信息，只验证用户真实性
- 适用于只需要验证用户真实性的场景

### B站API认证配置

使用bilibili-api库，支持可选的认证配置以提高API调用成功率：

```python
BILIBILI_SESSDATA = "your_sessdata_from_cookie"  # 可选
BILIBILI_BILI_JCT = "your_bili_jct_from_cookie"  # 可选
BILIBILI_BUVID3 = "your_buvid3_from_cookie"      # 可选
```

**获取Cookie参数（可选，用于提高API成功率）：**
1. 登录B站网页版
2. 打开浏览器开发者工具（F12）
3. 在Application/Storage -> Cookies中找到对应参数
4. 复制SESSDATA、bili_jct、buvid3的值到配置文件
5. 如果不配置这些参数，将使用匿名访问（可能有访问限制）

## API说明

### NapCat API

机器人使用以下NapCat API接口：
- `POST /send_group_msg` - 发送群消息
- `POST /set_group_add_request` - 处理群请求
- `GET /get_status` - 获取状态（用于连接测试）
- WebSocket事件监听（推荐）

**鉴权说明：**
- 支持Bearer Token鉴权
- 在HTTP请求头中添加：`Authorization: Bearer your_token`
- WebSocket连接也支持Token鉴权

### Bilibili API

使用bilibili-api库获取用户信息：
- 自动处理API调用和WBI签名
- 支持用户信息获取：`user.User(uid).get_user_info()`
- 返回：用户基本信息，包括等级、用户名等
- 库地址：https://github.com/Nemo2011/bilibili-api <mcreference link="https://github.com/Nemo2011/bilibili-api" index="0">0</mcreference>

## 故障排除

### 常见问题

1. **机器人无响应**
   - 检查NapCatQQ是否正常运行
   - 确认API地址配置正确
   - 查看日志文件排查错误

2. **无法获取B站用户信息**
   - 检查网络连接
   - 确认UID格式正确
   - 可能是API限制，稍后重试

3. **群请求处理失败**
   - 确认机器人有群管理权限
   - 检查群号配置是否正确

### 日志查看

```bash
# 查看实时日志
tail -f qq_bot.log

# 查看错误日志
grep ERROR qq_bot.log
```

## 开发说明

### 项目结构

```
QQ Bot/
├── nicrozoft-qq-bot.py    # 主程序
├── config_example.py      # 配置文件示例
├── requirements.txt       # 依赖包列表
├── README.md             # 使用说明
└── qq_bot.log           # 日志文件（运行时生成）
```

### 扩展功能

可以根据需要扩展以下功能：
- 支持更多B站信息检查（粉丝数、投稿数等）
- 添加白名单/黑名单功能
- 支持多群管理
- 添加Web管理界面
- 数据库存储审核记录

## 注意事项

⚠️ **重要提醒：**

1. **权限要求**：机器人需要目标群的管理员权限
2. **API限制**：注意Bilibili API的调用频率限制
3. **隐私保护**：妥善保管配置文件，避免泄露群号和访问令牌等敏感信息

## 许可证

本项目仅供学习和研究使用，请遵守相关法律法规和平台规定。

## 更新日志

### v1.1.0
- 🔄 重构：使用bilibili-api库替代自实现的API调用
- ✨ 改进：自动处理WBI签名和反爬虫机制
- 🛠️ 优化：简化配置，移除USE_WBI_AUTH配置项
- 📦 依赖：新增bilibili-api-python和httpx依赖
- 🧪 测试：添加bilibili-api库功能测试脚本

### v1.0.0
- 初始版本
- 支持基本的入群申请自动审核
- 集成NapCat API和Bilibili API
- 完整的日志记录功能
