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
import hashlib
import urllib.parse
import time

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
    USE_WBI_AUTH = False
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
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('qq_bot.log', encoding='utf-8'),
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
        检查B站用户是否存在（通过space页面）
        
        Args:
            uid: B站用户UID
            
        Returns:
            用户存在返回True，否则False
        """
        url = f"https://space.bilibili.com/{uid}"
        
        try:
            headers = self._get_headers()
            async with self.session.get(url, headers=headers, timeout=10, allow_redirects=False) as response:
                # 如果返回404，说明用户不存在
                if response.status == 404:
                    logger.info(f"用户 {uid} 不存在（404）")
                    return False
                elif response.status in [200, 302]:
                    logger.info(f"用户 {uid} 存在")
                    return True
                else:
                    logger.warning(f"检查用户存在性时收到状态码: {response.status}")
                    return False
        except Exception as e:
            logger.error(f"检查用户存在性时发生异常: {e}")
            return False
    
    async def get_bilibili_user_info(self, uid: str) -> Optional[Dict[str, Any]]:
        """
        获取B站用户信息
        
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
        if USE_WBI_AUTH:
            # 使用WBI鉴权的API
            url = "https://api.bilibili.com/x/space/wbi/acc/info"
            wbi_keys = await self.get_wbi_keys()
            if wbi_keys:
                img_key, sub_key = wbi_keys
                params = {'mid': uid}
                signed_params = self.encode_wbi(params, img_key, sub_key)
            else:
                logger.error("获取WBI密钥失败，回退到普通API")
                url = "https://api.bilibili.com/x/space/acc/info"
                signed_params = {'mid': uid}
        else:
            # 使用普通API
            url = "https://api.bilibili.com/x/space/acc/info"
            signed_params = {'mid': uid}
        
        try:
            headers = self._get_headers()
            async with self.session.get(url, params=signed_params, headers=headers, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('code') == 0:
                        user_data = data.get('data', {})
                        logger.info(f"成功获取UID {uid} 的用户信息: {user_data.get('name', 'Unknown')}")
                        return user_data
                    else:
                        logger.warning(f"B站API返回错误: {data.get('message', 'Unknown error')}")
                        return None
                else:
                    logger.error(f"HTTP请求失败: {response.status}")
                    return None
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
    
    def _get_bilibili_headers(self) -> dict:
        """获取B站API请求头"""
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Referer': 'https://www.bilibili.com/',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-site'
        }
        
        # 如果启用WBI鉴权，添加Cookie
        if USE_WBI_AUTH and BILIBILI_SESSDATA:
            cookies = []
            if BILIBILI_SESSDATA:
                cookies.append(f"SESSDATA={BILIBILI_SESSDATA}")
            if BILIBILI_BILI_JCT:
                cookies.append(f"bili_jct={BILIBILI_BILI_JCT}")
            if BILIBILI_BUVID3:
                cookies.append(f"buvid3={BILIBILI_BUVID3}")
            if cookies:
                headers['Cookie'] = '; '.join(cookies)
        
        return headers
    
    async def get_wbi_keys(self) -> Optional[tuple]:
        """获取WBI签名所需的密钥"""
        try:
            url = "https://api.bilibili.com/x/web-interface/nav"
            headers = self._get_bilibili_headers()
            
            async with self.session.get(url, headers=headers, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('code') == 0:
                        wbi_img = data.get('data', {}).get('wbi_img', {})
                        img_url = wbi_img.get('img_url', '')
                        sub_url = wbi_img.get('sub_url', '')
                        
                        # 提取密钥
                        img_key = img_url.split('/')[-1].split('.')[0] if img_url else ''
                        sub_key = sub_url.split('/')[-1].split('.')[0] if sub_url else ''
                        
                        if img_key and sub_key:
                            logger.info("成功获取WBI密钥")
                            return (img_key, sub_key)
                        else:
                            logger.warning("WBI密钥格式异常")
                            return None
                    else:
                        logger.warning(f"获取WBI密钥失败: {data.get('message', 'Unknown error')}")
                        return None
                else:
                    logger.error(f"获取WBI密钥HTTP请求失败: {response.status}")
                    return None
        except Exception as e:
            logger.error(f"获取WBI密钥时发生异常: {e}")
            return None
    
    def encode_wbi(self, params: dict, img_key: str, sub_key: str) -> dict:
        """WBI签名编码"""
        # 混合密钥
        mixin_key_enc_tab = [
            46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
            33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
            61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
            36, 20, 34, 44, 52
        ]
        
        # 对 img_key 和 sub_key 进行字符顺序打乱编码
        def getMixinKey(orig: str) -> str:
            return ''.join([orig[i] for i in mixin_key_enc_tab])[:32]
        
        mixin_key = getMixinKey(img_key + sub_key)
        curr_time = round(time.time())
        
        # 添加时间戳
        params['wts'] = curr_time
        
        # 按照 key 重新排序参数
        sorted_params = dict(sorted(params.items()))
        
        # 序列化参数
        query = urllib.parse.urlencode(sorted_params)
        
        # 计算签名
        wbi_sign = hashlib.md5((query + mixin_key).encode()).hexdigest()
        
        # 添加签名到参数
        sorted_params['w_rid'] = wbi_sign
        
        return sorted_params
    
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
        try:
            logger.info(f"正在连接WebSocket: {WS_URL}")
            # 注意：由于Python 3.13与websockets库的兼容性问题，暂时不支持extra_headers
            # 如果需要认证，请在NapCat配置中设置相应的访问控制
            if WS_ACCESS_TOKEN:
                logger.warning("检测到WebSocket访问令牌，但由于兼容性问题暂时无法使用")
            
            async with websockets.connect(WS_URL) as websocket:
                logger.info("WebSocket连接成功，开始监听事件...")
                
                async for message in websocket:
                    try:
                        event = json.loads(message)
                        await self.handle_event(event)
                    except json.JSONDecodeError as e:
                        logger.error(f"解析WebSocket消息失败: {e}")
                    except Exception as e:
                        logger.error(f"处理WebSocket事件时发生异常: {e}")
                        
        except websockets.exceptions.ConnectionClosed:
            logger.warning("WebSocket连接已关闭")
            raise
        except Exception as e:
            logger.error(f"WebSocket连接失败: {e}")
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
        
        while True:
            try:
                await self.connect_websocket()
            except Exception as e:
                logger.error(f"WebSocket连接失败: {e}")
                logger.info(f"将在{POLL_INTERVAL}秒后重试...")
                await asyncio.sleep(POLL_INTERVAL)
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