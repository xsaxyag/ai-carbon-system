"""全局限流器（单一实例，供入口和认证路由共用）。"""
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
