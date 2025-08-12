#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试bilibili-api库的基本功能
用于验证库是否正确安装和配置
"""

import asyncio
from bilibili_api import user, Credential

async def test_bilibili_api():
    """
    测试bilibili-api库的基本功能
    """
    print("开始测试bilibili-api库...")
    
    # 测试用户ID（这是一个公开的测试用户）
    test_uid = "1"
    
    try:
        # 创建用户对象（匿名访问）
        u = user.User(uid=int(test_uid))
        
        # 获取用户基本信息
        user_info = await u.get_user_info()
        
        print(f"✅ 成功获取用户信息:")
        print(f"   用户名: {user_info.get('name', 'Unknown')}")
        print(f"   UID: {user_info.get('mid', 'Unknown')}")
        print(f"   等级: {user_info.get('level', 'Unknown')}")
        print(f"   签名: {user_info.get('sign', 'Unknown')}")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False

async def test_with_credential():
    """
    测试带认证的bilibili-api功能
    需要在config.py中配置SESSDATA等信息
    """
    try:
        from config import BILIBILI_SESSDATA, BILIBILI_BILI_JCT, BILIBILI_BUVID3
        
        if BILIBILI_SESSDATA and BILIBILI_BILI_JCT and BILIBILI_BUVID3:
            print("\n开始测试带认证的bilibili-api...")
            
            # 创建认证对象
            credential = Credential(
                sessdata=BILIBILI_SESSDATA,
                bili_jct=BILIBILI_BILI_JCT,
                buvid3=BILIBILI_BUVID3
            )
            
            # 测试认证是否有效
            test_uid = "1"
            u = user.User(uid=int(test_uid), credential=credential)
            user_info = await u.get_user_info()
            
            print(f"✅ 带认证的API调用成功")
            print(f"   用户名: {user_info.get('name', 'Unknown')}")
            return True
        else:
            print("\n⚠️  未配置认证信息，跳过认证测试")
            return True
            
    except ImportError:
        print("\n⚠️  未找到config.py文件，跳过认证测试")
        return True
    except Exception as e:
        print(f"\n❌ 认证测试失败: {e}")
        return False

async def main():
    """
    主测试函数
    """
    print("=" * 50)
    print("bilibili-api库功能测试")
    print("=" * 50)
    
    # 基本功能测试
    basic_test = await test_bilibili_api()
    
    # 认证功能测试
    auth_test = await test_with_credential()
    
    print("\n" + "=" * 50)
    if basic_test and auth_test:
        print("✅ 所有测试通过！bilibili-api库工作正常")
    else:
        print("❌ 部分测试失败，请检查配置")
    print("=" * 50)

if __name__ == "__main__":
    asyncio.run(main())