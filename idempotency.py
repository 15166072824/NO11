import json
import hashlib
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import redis
from config import settings

class IdempotencyManager:
    def __init__(self):
        self.redis_client = redis.from_url(settings.REDIS_URL)
        self.key_prefix = "idempotency:"
        self.expire_seconds = settings.IDEMPOTENCY_KEY_EXPIRE
    
    def _generate_key(self, idempotency_key: str, request_hash: str) -> str:
        """生成幂等键的Redis键名"""
        combined = f"{idempotency_key}:{request_hash}"
        return f"{self.key_prefix}{hashlib.sha256(combined.encode()).hexdigest()}"
    
    def _hash_request(self, request_data: Dict[str, Any]) -> str:
        """对请求数据进行哈希处理"""
        sorted_data = json.dumps(request_data, sort_keys=True)
        return hashlib.sha256(sorted_data.encode()).hexdigest()
    
    def check_and_set(self, idempotency_key: str, request_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        检查幂等键是否存在，如果存在则返回之前的结果，否则设置新的幂等键
        
        Args:
            idempotency_key: 客户端提供的幂等键
            request_data: 请求数据
            
        Returns:
            如果幂等键存在且请求数据匹配，返回之前的结果；否则返回None
        """
        request_hash = self._hash_request(request_data)
        key = self._generate_key(idempotency_key, request_hash)
        
        # 检查是否存在
        existing = self.redis_client.get(key)
        if existing:
            return json.loads(existing)
        
        # 设置占位符，表示正在处理
        placeholder = {
            "status": "processing",
            "created_at": datetime.utcnow().isoformat()
        }
        self.redis_client.setex(
            key,
            timedelta(seconds=self.expire_seconds),
            json.dumps(placeholder)
        )
        
        return None
    
    def set_result(self, idempotency_key: str, request_data: Dict[str, Any], result: Dict[str, Any]) -> None:
        """
        设置幂等键的结果
        
        Args:
            idempotency_key: 客户端提供的幂等键
            request_data: 请求数据
            result: 要存储的结果
        """
        request_hash = self._hash_request(request_data)
        key = self._generate_key(idempotency_key, request_hash)
        
        result_data = {
            "status": "completed",
            "result": result,
            "created_at": datetime.utcnow().isoformat()
        }
        
        self.redis_client.setex(
            key,
            timedelta(seconds=self.expire_seconds),
            json.dumps(result_data)
        )
    
    def set_error(self, idempotency_key: str, request_data: Dict[str, Any], error: str) -> None:
        """
        设置幂等键的错误结果
        
        Args:
            idempotency_key: 客户端提供的幂等键
            request_data: 请求数据
            error: 错误信息
        """
        request_hash = self._hash_request(request_data)
        key = self._generate_key(idempotency_key, request_hash)
        
        error_data = {
            "status": "failed",
            "error": error,
            "created_at": datetime.utcnow().isoformat()
        }
        
        self.redis_client.setex(
            key,
            timedelta(seconds=self.expire_seconds),
            json.dumps(error_data)
        )
    
    def clear(self, idempotency_key: str, request_data: Dict[str, Any]) -> None:
        """
        清除幂等键
        
        Args:
            idempotency_key: 客户端提供的幂等键
            request_data: 请求数据
        """
        request_hash = self._hash_request(request_data)
        key = self._generate_key(idempotency_key, request_hash)
        self.redis_client.delete(key)

idempotency_manager = IdempotencyManager()
