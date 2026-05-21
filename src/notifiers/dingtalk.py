"""DingTalk notifier (钉钉机器人通知)."""
import json
import logging
from typing import Optional

import requests

from src.notifiers.base import BaseNotifier, NotificationResult

logger = logging.getLogger(__name__)


class DingtalkNotifier(BaseNotifier):
    """Notifier for DingTalk (钉钉) webhooks."""

    def __init__(self, webhook_url: str, secret: Optional[str] = None):
        """Initialize DingTalk notifier.

        Args:
            webhook_url: DingTalk webhook URL
            secret: DingTalk secret for signature (optional)
        """
        self.webhook_url = webhook_url
        self.secret = secret

    def validate_config(self) -> bool:
        """Validate DingTalk webhook configuration.

        Returns:
            True if webhook_url is set, False otherwise
        """
        return bool(self.webhook_url and self.webhook_url.startswith("https://"))

    def _generate_signature(self) -> Optional[str]:
        """Generate DingTalk signature for security webhook.

        Returns:
            Signature string or None if secret is not set
        """
        if not self.secret:
            return None

        try:
            import hashlib
            import hmac
            import time
            import base64
            import urllib.parse

            timestamp = str(round(time.time() * 1000))
            secret_enc = self.secret.encode("utf-8")
            string_to_sign = f"{timestamp}\n{self.secret}"
            string_to_sign_enc = string_to_sign.encode("utf-8")
            hmac_code = hmac.new(secret_enc, string_to_sign_enc, digestmod=hashlib.sha256).digest()
            sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))

            return f"timestamp={timestamp}&sign={sign}"
        except Exception as e:
            logger.warning(f"Failed to generate DingTalk signature: {e}")
            return None

    def send(self, title: str, content: str, **kwargs) -> NotificationResult:
        """Send notification via DingTalk webhook.

        Args:
            title: Notification title
            content: Notification content
            **kwargs: Additional parameters

        Returns:
            NotificationResult indicating success or failure
        """
        if not self.validate_config():
            return NotificationResult(
                success=False,
                message="钉钉 webhook 未配置",
                error="webhook_url 未设置或格式无效",
            )

        try:
            # Build message
            message = {
                "msgtype": "markdown",
                "markdown": {
                    "title": title,
                    "text": f"**{title}**\n\n{content}"
                }
            }

            # Prepare URL with signature if secret is set
            url = self.webhook_url
            signature = self._generate_signature()
            if signature:
                url = f"{self.webhook_url}&{signature}"

            response = requests.post(
                url,
                headers={"Content-Type": "application/json"},
                data=json.dumps(message),
                timeout=10,
            )

            result = response.json()

            if response.status_code == 200 and result.get("errcode") == 0:
                return NotificationResult(
                    success=True,
                    message="钉钉通知发送成功",
                )
            else:
                return NotificationResult(
                    success=False,
                    message="钉钉通知发送失败",
                    error=result.get("errmsg", "未知错误"),
                )

        except requests.Timeout:
            return NotificationResult(
                success=False,
                message="钉钉通知发送超时",
                error="请求超时（10秒）",
            )
        except requests.RequestException as e:
            logger.warning(f"DingTalk notification failed: {e}")
            return NotificationResult(
                success=False,
                message="钉钉通知发送失败",
                error=str(e),
            )
        except Exception as e:
            logger.exception("Unexpected error sending DingTalk notification")
            return NotificationResult(
                success=False,
                message="钉钉通知发送失败",
                error=str(e),
            )