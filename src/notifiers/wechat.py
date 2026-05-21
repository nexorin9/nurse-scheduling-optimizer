"""WeChat Work notifier (企业微信机器人通知)."""
import json
import logging
from typing import Optional

import requests

from src.notifiers.base import BaseNotifier, NotificationResult

logger = logging.getLogger(__name__)


class WechatNotifier(BaseNotifier):
    """Notifier for WeChat Work (企业微信) webhooks."""

    def __init__(self, webhook_url: str, mention_list: Optional[list[str]] = None):
        """Initialize WeChat Work notifier.

        Args:
            webhook_url: WeChat Work webhook URL
            mention_list: List of user IDs to mention (optional)
        """
        self.webhook_url = webhook_url
        self.mention_list = mention_list or []

    def validate_config(self) -> bool:
        """Validate WeChat Work webhook configuration.

        Returns:
            True if webhook_url is set, False otherwise
        """
        return bool(self.webhook_url and self.webhook_url.startswith("https://"))

    def send(self, title: str, content: str, **kwargs) -> NotificationResult:
        """Send notification via WeChat Work webhook.

        Args:
            title: Notification title (used as a prefix in the message)
            content: Notification content
            **kwargs: Additional parameters (mention mobiles, etc.)

        Returns:
            NotificationResult indicating success or failure
        """
        if not self.validate_config():
            return NotificationResult(
                success=False,
                message="WeChat Work webhook未配置",
                error="webhook_url未设置或格式无效",
            )

        try:
            # Build markdown message
            message_parts = [f"**{title}**", "", content]

            # Add mentioned user list
            if self.mention_list or kwargs.get("mention_mobiles"):
                mention_str = " ".join(
                    f"<@{mobile}>" for mobile in (self.mention_list or kwargs.get("mention_mobiles", []))
                )
                message_parts.append("", f"提醒: {mention_str}")

            message = {
                "msgtype": "markdown",
                "markdown": {
                    "content": "\n".join(message_parts)
                }
            }

            response = requests.post(
                self.webhook_url,
                headers={"Content-Type": "application/json"},
                data=json.dumps(message),
                timeout=10,
            )

            result = response.json()

            if response.status_code == 200 and result.get("errcode") == 0:
                return NotificationResult(
                    success=True,
                    message="企业微信通知发送成功",
                )
            else:
                return NotificationResult(
                    success=False,
                    message="企业微信通知发送失败",
                    error=result.get("errmsg", "未知错误"),
                )

        except requests.Timeout:
            return NotificationResult(
                success=False,
                message="企业微信通知发送超时",
                error="请求超时（10秒）",
            )
        except requests.RequestException as e:
            logger.warning(f"WeChat Work notification failed: {e}")
            return NotificationResult(
                success=False,
                message="企业微信通知发送失败",
                error=str(e),
            )
        except Exception as e:
            logger.exception("Unexpected error sending WeChat notification")
            return NotificationResult(
                success=False,
                message="企业微信通知发送失败",
                error=str(e),
            )