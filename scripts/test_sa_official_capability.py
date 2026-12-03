# -*- coding: utf-8 -*-
"""官方能力判据：模型名合规 + 思考模式接线 + Vision 接线。

防回退：有人把模型名改回旧别名、或删掉 thinking/Vision 支持时会红。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

IMPLS = (ROOT / "dgtf_super_agent" / "src" / "backend_impls.py").read_text(encoding="utf-8")
LLM = (ROOT / "dgtf_super_agent" / "src" / "llm.py").read_text(encoding="utf-8")
EXEC = (ROOT / "dgtf_super_agent" / "src" / "executor_port.py").read_text(encoding="utf-8")


def test_official_model_name():
    """必须用官方模型名 deepseek-flash，不得只剩旧别名 deepseek-chat。"""
    assert 'model="deepseek-flash"' in IMPLS, "对话未用官方模型名"
    assert 'model: str = "deepseek-flash"' in EXEC, "执行器未用官方模型名"
    # 旧别名只允许出现在注释里
    for line in IMPLS.splitlines():
        if "deepseek-chat" in line:
            assert line.strip().startswith("#") or "#" in line, \
                "deepseek-chat 出现在代码行（应改官方名）：" + line.strip()[:80]


def test_thinking_mode_wired():
    """思考模式必须接线：请求体带 thinking，effort 只用官方枚举。"""
    assert 'body["thinking"] = {"type": _thinking}' in LLM, "未构造 thinking 参数"
    assert '"low", "high", "max"' in LLM, "effort 未用官方枚举 low/high/max"
    assert "reasoning_content" in LLM, "未接收 reasoning_content"
    # 思考模式不支持 temperature，必须移除
    assert 'body.pop("temperature", None)' in LLM, "思考模式未剔除 temperature"
    # 自适应档位
    assert "_think = \"enabled\" if" in IMPLS, "缺思考档位自适应"


def test_vision_wired():
    """图像理解必须可调（content blocks + image_url + base64）。"""
    assert "def vision(" in LLM, "缺 vision 方法"
    assert '"image_url"' in LLM, "未构造 image_url 块"
    assert "base64.b64encode" in LLM, "未支持本地图片 base64"
    assert '"detail"' in LLM, "缺 detail 档位"


def test_no_temperature_in_thinking_body():
    """结构性检查：thinking=enabled 时请求体不得带 temperature 键。"""
    import inspect
    from dgtf_engine.sa.llm import OpenAICompatibleClient
    src = inspect.getsource(OpenAICompatibleClient.chat)
    i_think = src.find('body["thinking"]')
    i_pop = src.find('body.pop("temperature"')
    assert i_think > -1 and i_pop > i_think, "temperature 剔除必须在 thinking 之后"


if __name__ == "__main__":
    for fn in (test_official_model_name, test_thinking_mode_wired,
               test_vision_wired, test_no_temperature_in_thinking_body):
        fn()
    print("SA official capability: PASS")
