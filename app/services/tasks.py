from celery import Celery
from app.config.config import Config
from app.utils.logger import logger

# 初始化Celery
celery = Celery(__name__, broker=Config.CELERY_BROKER_URL, backend=Config.CELERY_RESULT_BACKEND)

# 定时任务
@celery.task
def send_reminder_email(user_id, message):
    """发送提醒邮件"""
    try:
        from app.models.user import User
        from app.services.email import send_email
        
        user = User.query.get(user_id)
        if user:
            send_email(user.email, '提醒', message)
            logger.info(f'提醒邮件已发送给用户 {user_id}')
    except Exception as e:
        logger.error(f'发送提醒邮件失败: {str(e)}')

@celery.task
def clean_up_expired_tokens():
    """清理过期的Token"""
    try:
        # 这里可以实现清理过期Token的逻辑
        logger.info('清理过期Token')
    except Exception as e:
        logger.error(f'清理过期Token失败: {str(e)}')
