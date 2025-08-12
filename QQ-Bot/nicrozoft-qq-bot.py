#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QQ群入群申请自动审核机器人
基于NapCat API和Bilibili API实现
"""

import asyncio
import aiohttp
import json
import re
import logging
import websockets
from typing import Optional, Dict, Any
from datetime import datetime
import sys
import os
from bilibili_api import user, Credential

# 尝试导入配置文件
try:
    from config import *
except ImportError:
    # 如果没有config.py，使用默认配置
    NAPCAT_URL = "http://localhost:3000"
    NAPCAT_ACCESS_TOKEN = ""
    TARGET_GROUP = "123456789"
    ADMIN_GROUP = "987654321"
    MIN_BILIBILI_LEVEL = 1
    BYPASS_BILIBILI_CHECK = False
    BILIBILI_CHECK_MODE = "api"
    BILIBILI_SESSDATA = ""
    BILIBILI_BILI_JCT = ""
    BILIBILI_BUVID3 = ""
    LOG_LEVEL = "INFO"
    LOG_FILE = "qq_bot.log"
    WS_URL = "ws://localhost:3001"
    WS_ACCESS_TOKEN = ""
    POLL_INTERVAL = 5
    ENABLE_POLLING = False
    MANUAL_REVIEW_TEMPLATE = """需要人工审核！
入群申请回答：{comment}
申请用户：{user_id}
原因：{reason}"""
    AUTO_APPROVE_MESSAGE = "欢迎加入群聊！"
    ENABLE_WELCOME_MESSAGE = False

# 配置日志
# 将字符串日志级别转换为logging模块的常量
log_level_map = {
    'DEBUG': logging.DEBUG,
    'INFO': logging.INFO,
    'WARNING': logging.WARNING,
    'ERROR': logging.ERROR
}
log_level = log_level_map.get(LOG_LEVEL.upper(), logging.INFO)

logging.basicConfig(
    level=log_level,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class QQBot:
    def __init__(self, napcat_url: str, target_group: str, admin_group: str, access_token: str = ""):
        """
        初始化QQ机器人
        
        Args:
            napcat_url: NapCat API地址，如 http://localhost:3000
            target_group: 目标群号（需要审核入群申请的群）
            admin_group: 管理群号（发送人工审核通知的群）
            access_token: NapCat API访问令牌
        """
        self.napcat_url = napcat_url.rstrip('/')
        self.target_group = target_group
        self.admin_group = admin_group
        self.access_token = access_token
        self.session = None
        
        # 初始化bilibili-api的Credential对象
        self.bilibili_credential = None
        if BILIBILI_SESSDATA and BILIBILI_BILI_JCT and BILIBILI_BUVID3:
            self.bilibili_credential = Credential(
                sessdata=BILIBILI_SESSDATA,
                bili_jct=BILIBILI_BILI_JCT,
                buvid3=BILIBILI_BUVID3
            )
            logger.info("已初始化bilibili-api认证信息")
        else:
            logger.warning("未配置bilibili认证信息，将使用匿名访问")
        
    async def __aenter__(self):
        """异步上下文管理器入口"""
        self.session = aiohttp.ClientSession()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        if self.session:
            await self.session.close()
    
    def extract_uid_from_message(self, message: str) -> Optional[str]:
        """
        从消息中提取数字（UID）
        
        Args:
            message: 入群申请消息
            
        Returns:
            提取到的UID字符串，如果没有找到则返回None
        """
        # 匹配UID相关的数字，支持更灵活的格式
        patterns = [
            r'UID[:\s是]*([0-9]+)',     # UID:12345 或 UID 12345 或 UID是12345
            r'uid[:\s是]*([0-9]+)',     # uid:12345 或 uid 12345 或 uid是12345
            r'([0-9]{1,16})',          # 1-16 位纯数字（B站UID范围）
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, message, re.IGNORECASE)
            for match in matches:
                # 确保提取的数字在合理的UID范围内
                if len(match) >= 1 and len(match) <= 16:
                    uid = match
                    logger.info(f"从消息 '{message}' 中提取到UID: {uid}")
                    return uid
        
        logger.warning(f"无法从消息 '{message}' 中提取UID")
        return None
    
    async def check_user_exists(self, uid: str) -> bool:
        """
        检查B站用户是否存在（使用bilibili-api库）
        
        Args:
            uid: B站用户UID
            
        Returns:
            用户存在返回True，否则False
        """
        try:
            # 创建用户对象
            u = user.User(uid=int(uid), credential=self.bilibili_credential)
            
            # 尝试获取用户基本信息来检查用户是否存在
            await u.get_user_info()
            logger.info(f"用户 {uid} 存在")
            return True
        except Exception as e:
            logger.info(f"用户 {uid} 不存在或获取失败: {e}")
            return False
    
    async def get_bilibili_user_info(self, uid: str) -> Optional[Dict[str, Any]]:
        """
        获取B站用户信息（使用bilibili-api库）
        
        Args:
            uid: B站用户UID
            
        Returns:
            用户信息字典，如果获取失败则返回None
        """
        # 根据验证模式选择不同的验证方法
        if BILIBILI_CHECK_MODE == "exist":
            # 仅检查用户是否存在
            if await self.check_user_exists(uid):
                logger.info(f"用户 {uid} 存在，通过验证（exist模式）")
                return {"name": f"User_{uid}", "level": MIN_BILIBILI_LEVEL + 1}  # 返回虚拟数据
            else:
                logger.warning(f"用户 {uid} 不存在，验证失败（exist模式）")
                return None
        
        # API模式：获取详细用户信息
        try:
            # 创建用户对象
            u = user.User(uid=int(uid), credential=self.bilibili_credential)
            
            # 获取用户基本信息
            user_info = await u.get_user_info()
            logger.info(f"成功获取UID {uid} 的用户信息: {user_info.get('name', 'Unknown')}")
            logger.debug(f"用户信息详情: {user_info}")

            return user_info
        except Exception as e:
            logger.error(f"获取B站用户信息时发生异常: {e}")
            return None
    
    def check_user_level(self, user_info: Dict[str, Any]) -> bool:
        """
        检查用户等级是否大于要求
        
        Args:
            user_info: B站用户信息
            
        Returns:
            True如果等级大于要求，否则False
        """
        level = user_info.get('level', 0)
        logger.info(f"用户等级: {level}，要求等级: >{MIN_BILIBILI_LEVEL}")
        return level > MIN_BILIBILI_LEVEL
    
    def _get_headers(self) -> dict:
        """
        获取HTTP请求头，包含鉴权信息
        
        Returns:
            请求头字典
        """
        headers = {"Content-Type": "application/json"}
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        return headers
    

    

    

    
    async def send_group_message(self, group_id: str, message: str) -> bool:
        """
        发送群消息
        
        Args:
            group_id: 群号
            message: 消息内容
            
        Returns:
            发送成功返回True，否则False
        """
        url = f"{self.napcat_url}/send_group_msg"
        data = {
            "group_id": group_id,
            "message": message
        }
        headers = self._get_headers()
        
        try:
            async with self.session.post(url, json=data, headers=headers, timeout=10) as response:
                if response.status == 200:
                    result = await response.json()
                    if result.get('status') == 'ok':
                        logger.info(f"成功发送群消息到群 {group_id}: {message}")
                        return True
                    else:
                        logger.error(f"发送群消息失败: {result}")
                        return False
                else:
                    logger.error(f"发送群消息HTTP请求失败: {response.status}")
                    return False
        except Exception as e:
            logger.error(f"发送群消息时发生异常: {e}")
            return False
    
    async def handle_group_request(self, flag: str, approve: bool, reason: str = "") -> bool:
        """
        处理群请求
        
        Args:
            flag: 请求标识
            approve: 是否同意
            reason: 拒绝原因
            
        Returns:
            处理成功返回True，否则False
        """
        url = f"{self.napcat_url}/set_group_add_request"
        data = {
            "flag": flag,
            "sub_type": "add",
            "approve": approve,
            "reason": reason
        }
        headers = self._get_headers()
        
        try:
            async with self.session.post(url, json=data, headers=headers, timeout=10) as response:
                if response.status == 200:
                    result = await response.json()
                    if result.get('status') == 'ok':
                        action = "同意" if approve else "拒绝"
                        logger.info(f"成功{action}群请求: {flag}")
                        return True
                    else:
                        logger.error(f"处理群请求失败: {result}")
                        return False
                else:
                    logger.error(f"处理群请求HTTP请求失败: {response.status}")
                    return False
        except Exception as e:
            logger.error(f"处理群请求时发生异常: {e}")
            return False
    
    async def process_group_request(self, request_data: Dict[str, Any]):
        """
        处理群入群请求
        
        Args:
            request_data: 请求数据
        """
        group_id = str(request_data.get('group_id', ''))
        user_id = str(request_data.get('user_id', ''))
        comment = request_data.get('comment', '')
        flag = request_data.get('flag', '')
        
        # 只处理目标群的请求
        if group_id != self.target_group:
            logger.info(f"忽略非目标群 {group_id} 的入群请求")
            return
        
        logger.info(f"收到群 {group_id} 的入群请求，用户: {user_id}，消息: {comment}")
        
        # 提取UID
        uid = self.extract_uid_from_message(comment)
        if not uid:
            # 没有找到UID，请求人工审核
            await self.request_manual_review(comment, user_id)
            return
        
        # 检查是否跳过B站验证
        if globals().get('BYPASS_BILIBILI_CHECK', False):
            # 跳过B站验证，直接通过
            logger.info(f"跳过B站验证，直接通过用户 {user_id} (UID: {uid}) 的入群申请")
            success = await self.handle_group_request(flag, True, "已跳过B站验证，自动通过")
            if success:
                logger.info(f"用户 {user_id} 入群申请已自动通过（跳过验证）")
                if globals().get('ENABLE_WELCOME_MESSAGE', False):
                    welcome_msg = globals().get('AUTO_APPROVE_MESSAGE', '欢迎加入群聊！')
                    await self.send_group_message(self.target_group, f"@{user_id} {welcome_msg}")
            return
        
        # 获取B站用户信息
        user_info = await self.get_bilibili_user_info(uid)

        if not user_info:
            # 获取用户信息失败，请求人工审核
            await self.request_manual_review(comment, user_id, f"无法获取UID {uid} 的信息")
            return
        
        # 检查用户等级
        if self.check_user_level(user_info):
            # 等级满足要求，自动同意
            username = user_info.get('name', 'Unknown')
            level = user_info.get('level', 0)
            await self.handle_group_request(flag, True)
            logger.info(f"自动同意用户 {user_id} 的入群请求，B站用户: {username} (LV{level})")
        else:
            # 等级不满足要求，请求人工审核
            username = user_info.get('name', 'Unknown')
            level = user_info.get('level', 0)
            await self.request_manual_review(
                comment, 
                user_id, 
                f"B站用户 {username} (UID: {uid}) 等级为 LV{level}，不满足要求"
            )
    
    async def request_manual_review(self, comment: str, user_id: str, reason: str = ""):
        """
        请求人工审核
        
        Args:
            comment: 入群申请消息
            user_id: 申请用户ID
            reason: 需要人工审核的原因
        """
        message = MANUAL_REVIEW_TEMPLATE.format(
            comment=comment,
            user_id=user_id,
            reason=reason or "未提供有效的B站UID或UID不符合要求"
        )
        
        await self.send_group_message(self.admin_group, message)
        logger.info(f"已请求人工审核用户 {user_id} 的入群申请")
    
    async def connect_websocket(self):
        """连接WebSocket并监听事件"""
        logger.info(f"正在连接WebSocket: {WS_URL}")
        # 注意：由于Python 3.13与websockets库的兼容性问题，暂时不支持extra_headers
        # 如果需要认证，请在NapCat配置中设置相应的访问控制
        if WS_ACCESS_TOKEN:
            logger.warning("检测到WebSocket访问令牌，但由于兼容性问题暂时无法使用")
        
        connection_start_time = datetime.now()
        
        try:
            async with websockets.connect(WS_URL, ping_interval=20, ping_timeout=10) as websocket:
                logger.info("WebSocket连接成功，开始监听事件...")
                
                message_count = 0
                async for message in websocket:
                    message_count += 1
                    try:
                        event = json.loads(message)
                        await self.handle_event(event)
                    except json.JSONDecodeError as e:
                        logger.error(f"解析WebSocket消息失败: {e}")
                    except Exception as e:
                        logger.error(f"处理WebSocket事件时发生异常: {e}")
                        
                connection_duration = (datetime.now() - connection_start_time).total_seconds()
                logger.info(f"WebSocket消息循环结束，连接持续{connection_duration:.1f}秒，处理了{message_count}条消息")
                
                # 如果连接持续时间很短，可能是服务端问题
                if connection_duration < 2.0:
                    raise ConnectionError(f"WebSocket连接异常短暂({connection_duration:.1f}秒)，可能NapCat服务配置错误或不稳定")
                    
        except websockets.exceptions.InvalidURI:
            logger.error(f"WebSocket URI无效: {WS_URL}")
            raise
        except websockets.exceptions.ConnectionClosed as e:
            connection_duration = (datetime.now() - connection_start_time).total_seconds()
            if connection_duration < 1.0:
                logger.error(f"WebSocket连接立即断开: {e.code} - {e.reason}，可能NapCat服务未运行")
            else:
                logger.info(f"WebSocket连接正常关闭: {e.code} - {e.reason}")
            raise
        except Exception as e:
            logger.error(f"WebSocket连接异常: {type(e).__name__}: {e}")
            raise
    
    async def handle_event(self, event: Dict[str, Any]):
        """
        处理接收到的事件
        
        Args:
            event: 事件数据
        """
        post_type = event.get('post_type')
        
        if post_type == 'request':
            request_type = event.get('request_type')
            if request_type == 'group':
                sub_type = event.get('sub_type')
                if sub_type == 'add':
                    await self.process_group_request(event)
        elif post_type == 'meta_event':
            meta_event_type = event.get('meta_event_type')
            if meta_event_type == 'heartbeat':
                logger.debug("收到心跳事件")
            elif meta_event_type == 'lifecycle':
                logger.info(f"生命周期事件: {event.get('sub_type')}")
    
    async def start_listening(self):
        """
        开始监听事件
        """
        logger.info("开始监听QQ事件...")
        retry_count = 0
        max_retries = 3
        service_error_count = 0
        
        while True:
            try:
                await self.connect_websocket()
                # 如果连接成功并正常结束，重置重试计数
                retry_count = 0
                service_error_count = 0
            except ConnectionError as e:
                # 服务端问题，需要更长的等待时间
                service_error_count += 1
                logger.error(f"检测到服务端问题: {e}")
                wait_time = min(30, service_error_count * 10)  # 最多等待30秒
                logger.info(f"将等待{wait_time}秒后重试... (服务端错误第{service_error_count}次)")
                await asyncio.sleep(wait_time)
                continue
            except websockets.exceptions.ConnectionClosed as e:
                retry_count += 1
                logger.warning(f"WebSocket连接已断开: {e}")
                if retry_count >= max_retries:
                    logger.error(f"WebSocket连接失败次数过多({retry_count})，请检查NapCat服务是否正常运行")
                    logger.info(f"将等待{POLL_INTERVAL * 6}秒后重试...")
                    await asyncio.sleep(POLL_INTERVAL * 6)
                    retry_count = 0
                else:
                    wait_time = POLL_INTERVAL * retry_count  # 递增等待时间
                    logger.info(f"将在{wait_time}秒后重试... (第{retry_count}次)")
                    await asyncio.sleep(wait_time)
                continue
            except Exception as e:
                retry_count += 1
                logger.error(f"WebSocket连接失败: {e}")
                if retry_count >= max_retries:
                    logger.error(f"连接失败次数过多({retry_count})，请检查配置和网络连接")
                    logger.info(f"将等待{POLL_INTERVAL * 6}秒后重试...")
                    await asyncio.sleep(POLL_INTERVAL * 6)
                    retry_count = 0
                else:
                    wait_time = POLL_INTERVAL * retry_count  # 递增等待时间
                    logger.info(f"将在{wait_time}秒后重试... (第{retry_count}次)")
                    await asyncio.sleep(wait_time)
                continue

async def main():
    """主函数"""
    # 获取访问令牌
    access_token = globals().get('NAPCAT_ACCESS_TOKEN', '')
    
    async with QQBot(NAPCAT_URL, TARGET_GROUP, ADMIN_GROUP, access_token) as bot:
        logger.info("QQ群入群申请审核机器人启动")
        logger.info(f"目标群: {TARGET_GROUP}")
        logger.info(f"管理群: {ADMIN_GROUP}")
        logger.info(f"NapCat API: {NAPCAT_URL}")
        
        try:
            await bot.start_listening()
        except KeyboardInterrupt:
            logger.info("收到停止信号，正在关闭机器人...")
        except Exception as e:
            logger.error(f"机器人运行时发生异常: {e}")

if __name__ == "__main__":
    # 运行机器人
    asyncio.run(main())