import os
from unittest import mock
import importlib
import vdiagent.i18n
import pytest

def test_get_i18n_text_default_en_us():
    with mock.patch.dict(os.environ, {"DEFAULT_LANGUAGE": "en_US"}):
        importlib.reload(vdiagent.i18n)
        assert vdiagent.i18n.get_i18n_text("web_placeholder") == "Type a message..."

def test_get_i18n_text_zh_cn():
    with mock.patch.dict(os.environ, {"DEFAULT_LANGUAGE": "zh_CN"}):
        importlib.reload(vdiagent.i18n)
        assert vdiagent.i18n.get_i18n_text("web_placeholder") == "请输入消息..."

def test_get_i18n_text_invalid_key():
    # Should return the key itself if not found
    assert vdiagent.i18n.get_i18n_text("non_existent_key") == "non_existent_key"

def test_get_all_translations():
    with mock.patch.dict(os.environ, {"DEFAULT_LANGUAGE": "en_US"}):
        importlib.reload(vdiagent.i18n)
        translations = vdiagent.i18n.get_all_translations()
        assert "web_placeholder" in translations
        assert translations["web_placeholder"] == "Type a message..."

def test_web_i18n_keys_present():
    with mock.patch.dict(os.environ, {"DEFAULT_LANGUAGE": "en_US"}):
        importlib.reload(vdiagent.i18n)
        translations = vdiagent.i18n.get_all_translations()
        assert translations["web_mode2_title"] == "Full-page chat workspace"
        assert translations["web_open_chat"] == "Open chat"
        assert translations["web_send"] == "Send"
        assert translations["web_thread_label"] == "Thread"
        assert translations["web_not_selected"] == "Not selected"
        assert translations["web_portal_empty_desc"] == "This workspace is framed like a product surface: cleaner, lighter, and better suited for long-running operational conversations."
        assert translations["web_language_switcher_label"] == "Language"
        assert translations["web_language_zh"] == "中文"
        assert translations["web_language_en"] == "English"
