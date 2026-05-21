"""Tests for notifiers."""
from unittest.mock import patch, MagicMock

from src.notifiers.wechat import WechatNotifier
from src.notifiers.dingtalk import DingtalkNotifier


class TestBaseNotifier:
    """Tests for BaseNotifier."""

    def test_format_schedule_message(self):
        """Test formatting schedule data into message."""
        notifier = WechatNotifier(webhook_url="https://example.com")

        schedule_data = {
            "total_assignments": 50,
            "day_shifts": 30,
            "night_shifts": 20,
            "uncovered_shifts": 2,
        }

        title, content = notifier.format_schedule_message(schedule_data)

        assert title == "排班结果已生成"
        assert "总排班数: 50" in content
        assert "白班: 30" in content
        assert "夜班: 20" in content
        assert "未覆盖: 2" in content


class TestWechatNotifier:
    """Tests for WechatNotifier."""

    def test_validate_config_valid(self):
        """Test validate_config with valid URL."""
        notifier = WechatNotifier(webhook_url="https://qyapi.weixin.qq.com/webhook/send")
        assert notifier.validate_config() is True

    def test_validate_config_invalid(self):
        """Test validate_config with invalid URL."""
        notifier = WechatNotifier(webhook_url="")
        assert notifier.validate_config() is False

        notifier2 = WechatNotifier(webhook_url="not_a_url")
        assert notifier2.validate_config() is False

    def test_validate_config_none(self):
        """Test validate_config with None."""
        notifier = WechatNotifier(webhook_url=None)
        assert notifier.validate_config() is False

    @patch("src.notifiers.wechat.requests.post")
    def test_send_success(self, mock_post):
        """Test successful send."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"errcode": 0, "errmsg": "ok"}
        mock_post.return_value = mock_response

        notifier = WechatNotifier(webhook_url="https://qyapi.weixin.qq.com/webhook/send")
        result = notifier.send("测试标题", "测试内容")

        assert result.success is True
        assert "成功" in result.message

    @patch("src.notifiers.wechat.requests.post")
    def test_send_failure(self, mock_post):
        """Test failed send."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"errcode": 40003, "errmsg": "invalid agentid"}
        mock_post.return_value = mock_response

        notifier = WechatNotifier(webhook_url="https://qyapi.weixin.qq.com/webhook/send")
        result = notifier.send("测试标题", "测试内容")

        assert result.success is False
        assert "失败" in result.message

    @patch("src.notifiers.wechat.requests.post")
    def test_send_timeout(self, mock_post):
        """Test timeout handling."""
        import requests
        mock_post.side_effect = requests.Timeout()

        notifier = WechatNotifier(webhook_url="https://qyapi.weixin.qq.com/webhook/send")
        result = notifier.send("测试标题", "测试内容")

        assert result.success is False
        assert "超时" in result.message

    def test_send_not_configured(self):
        """Test send when not configured."""
        notifier = WechatNotifier(webhook_url="")
        result = notifier.send("测试标题", "测试内容")

        assert result.success is False
        assert "未配置" in result.message


class TestDingtalkNotifier:
    """Tests for DingtalkNotifier."""

    def test_validate_config_valid(self):
        """Test validate_config with valid URL."""
        notifier = DingtalkNotifier(webhook_url="https://oapi.dingtalk.com/robot/send")
        assert notifier.validate_config() is True

    def test_validate_config_invalid(self):
        """Test validate_config with invalid URL."""
        notifier = DingtalkNotifier(webhook_url="")
        assert notifier.validate_config() is False

    def test_validate_config_none(self):
        """Test validate_config with None."""
        notifier = DingtalkNotifier(webhook_url=None)
        assert notifier.validate_config() is False

    @patch("src.notifiers.dingtalk.requests.post")
    def test_send_success(self, mock_post):
        """Test successful send."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"errcode": 0, "errmsg": "ok"}
        mock_post.return_value = mock_response

        notifier = DingtalkNotifier(webhook_url="https://oapi.dingtalk.com/robot/send")
        result = notifier.send("测试标题", "测试内容")

        assert result.success is True
        assert "成功" in result.message

    @patch("src.notifiers.dingtalk.requests.post")
    def test_send_failure(self, mock_post):
        """Test failed send."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"errcode": 1002, "errmsg": "invalid token"}
        mock_post.return_value = mock_response

        notifier = DingtalkNotifier(webhook_url="https://oapi.dingtalk.com/robot/send")
        result = notifier.send("测试标题", "测试内容")

        assert result.success is False
        assert "失败" in result.message

    @patch("src.notifiers.dingtalk.requests.post")
    def test_send_timeout(self, mock_post):
        """Test timeout handling."""
        import requests
        mock_post.side_effect = requests.Timeout()

        notifier = DingtalkNotifier(webhook_url="https://oapi.dingtalk.com/robot/send")
        result = notifier.send("测试标题", "测试内容")

        assert result.success is False
        assert "超时" in result.message

    def test_send_not_configured(self):
        """Test send when not configured."""
        notifier = DingtalkNotifier(webhook_url="")
        result = notifier.send("测试标题", "测试内容")

        assert result.success is False
        assert "未配置" in result.message

    def test_generate_signature(self):
        """Test signature generation with secret."""
        notifier = DingtalkNotifier(
            webhook_url="https://oapi.dingtalk.com/robot/send",
            secret="test_secret"
        )
        signature = notifier._generate_signature()

        assert signature is not None
        assert "timestamp=" in signature
        assert "sign=" in signature

    def test_generate_signature_no_secret(self):
        """Test signature generation without secret."""
        notifier = DingtalkNotifier(webhook_url="https://oapi.dingtalk.com/robot/send")
        signature = notifier._generate_signature()

        assert signature is None