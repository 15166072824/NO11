from flask_mail import Mail, Message
from app import app

mail = Mail(app)

def send_email(to, subject, body):
    """发送邮件"""
    try:
        msg = Message(subject, recipients=[to], body=body)
        mail.send(msg)
        return True
    except Exception as e:
        from app.utils.logger import logger
        logger.error(f'发送邮件失败: {str(e)}')
        return False
