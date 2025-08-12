#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置文件示例
复制此文件为 config.py 并修改相应配置
"""

# NapCat API配置
NAPCAT_URL = "http://localhost:3000"  # NapCat API地址
NAPCAT_ACCESS_TOKEN = ""  # NapCat API访问令牌（Bearer Token）

# 群组配置
TARGET_GROUP = "123456789"  # 需要审核入群申请的目标群号
ADMIN_GROUP = "987654321"   # 发送人工审核通知的管理群号

# B站用户验证配置
MIN_BILIBILI_LEVEL = 1  # 最低B站等级要求（大于此等级才能自动通过）
BYPASS_BILIBILI_CHECK = False  # 是否跳过B站验证（True=直接通过，False=正常验证）
BILIBILI_CHECK_MODE = "api"  # B站验证模式："api"=使用API获取用户信息，"exist"=仅检查用户是否存在

# B站API认证配置（使用bilibili-api库）
# 如果不填写这些信息，将使用匿名访问（可能有访问限制）
BILIBILI_SESSDATA = ""  # B站SESSDATA Cookie（从浏览器获取）
BILIBILI_BILI_JCT = ""  # B站bili_jct Cookie（从浏览器获取）
BILIBILI_BUVID3 = ""  # B站buvid3 Cookie（从浏览器获取）

# 日志配置
LOG_LEVEL = "INFO"  # 日志级别：DEBUG, INFO, WARNING, ERROR
LOG_FILE = "qq_bot.log"  # 日志文件名

# WebSocket配置（如果使用WebSocket监听事件）
WS_URL = "ws://localhost:3001"  # WebSocket地址
WS_ACCESS_TOKEN = ""  # 访问令牌（如果需要）

# HTTP轮询配置（备用方案）
POLL_INTERVAL = 5  # 轮询间隔（秒）
ENABLE_POLLING = False  # 是否启用HTTP轮询

# 消息模板
MANUAL_REVIEW_TEMPLATE = """需要人工审核！
入群申请回答：{comment}
申请用户：{user_id}
原因：{reason}"""

# 自动回复配置
AUTO_APPROVE_MESSAGE = "欢迎加入群聊！"  # 自动通过时的欢迎消息（可选）
ENABLE_WELCOME_MESSAGE = False  # 是否启用欢迎消息