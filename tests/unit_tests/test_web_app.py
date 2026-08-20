"""Web 聊天后端的中断响应测试。"""

from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
import unittest
from unittest.mock import patch

from web import app


INDEX_PATH = Path(__file__).parents[2] / "web" / "index.html"


class WebChatInterruptTests(unittest.TestCase):
    def test_current_interrupt_prompt_has_priority_over_old_ai_message(
        self,
    ) -> None:
        """本轮中断提示不能被线程中的上一轮 AI 回复覆盖。"""

        states = [
            {"values": {"messages": []}, "interrupts": []},
            {
                "values": {
                    "messages": [
                        {"type": "ai", "content": "上一轮的旧答案"},
                        {"type": "human", "content": "给我推荐房子"},
                    ]
                },
                "interrupts": [
                    {
                        "id": "interrupt-1",
                        "value": {
                            "type": "confirm_rental_preferences",
                            "message": "是否按这些条件继续推荐？",
                        },
                    }
                ],
            },
        ]

        with (
            patch.object(app, "get_json", side_effect=states),
            patch.object(app, "_stream_run"),
        ):
            result = app.chat("给我推荐房子", "thread-1")

        self.assertTrue(result["interrupted"])
        self.assertEqual(result["reply"], "是否按这些条件继续推荐？")

    def test_interrupted_thread_sends_top_level_resume_command(self) -> None:
        """恢复中断必须使用 Agent Server 的顶层 command 字段。"""

        interrupted_state = {
            "values": {"messages": []},
            "interrupts": [
                {
                    "id": "interrupt-1",
                    "value": {"message": "是否继续？"},
                }
            ],
        }
        payloads = []

        with (
            patch.object(app, "get_json", return_value=interrupted_state),
            patch.object(
                app,
                "_stream_run",
                side_effect=lambda _url, payload: payloads.append(payload),
            ),
        ):
            app.chat("继续", "thread-1")

        self.assertEqual(payloads[0]["command"], {"resume": "继续"})
        self.assertNotIn("input", payloads[0])

    def test_active_thread_sends_human_message_as_input(self) -> None:
        """没有中断时仍应从图入口提交普通 Human 消息。"""

        active_state = {
            "values": {
                "messages": [{"type": "ai", "content": "正常回答"}]
            },
            "interrupts": [],
        }
        payloads = []

        with (
            patch.object(app, "get_json", return_value=active_state),
            patch.object(
                app,
                "_stream_run",
                side_effect=lambda _url, payload: payloads.append(payload),
            ),
        ):
            app.chat("新的问题", "thread-1")

        self.assertEqual(
            payloads[0]["input"],
            {"messages": [{"role": "human", "content": "新的问题"}]},
        )
        self.assertNotIn("command", payloads[0])
        self.assertTrue(payloads[0]["stream_subgraphs"])

    def test_sse_updates_print_nested_node_path(self) -> None:
        """标准 SSE event/data 应打印子图命名空间和当前节点。"""

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return None

            def __iter__(self):
                return iter(
                    [
                        b"event: updates|recommend_rental:task-1\n",
                        b'data: {"prepare_house_query_request":{"query_status":"pending"}}\n',
                        b"\n",
                    ]
                )

        output = io.StringIO()
        with (
            patch.object(app.urllib.request, "urlopen", return_value=FakeResponse()),
            patch.object(app, "DEBUG_GRAPH", True),
            redirect_stdout(output),
        ):
            app._stream_run("http://agent/runs/stream", {})

        terminal = output.getvalue()
        self.assertIn(
            "recommend_rental / prepare_house_query_request",
            terminal,
        )
        self.assertIn('"query_status": "pending"', terminal)

    def test_interrupt_message_is_not_truncated(self) -> None:
        """中断需要用户响应，因此提示内容必须完整打印。"""

        message = "请补充必要信息。" * 40
        raw = app.json.dumps(
            {"__interrupt__": [{"value": {"message": message}}]},
            ensure_ascii=False,
        )
        output = io.StringIO()

        with patch.object(app, "DEBUG_GRAPH", True), redirect_stdout(output):
            app._handle_stream_event(
                "updates|recommend_rental:task-1",
                raw,
            )

        self.assertIn(message, output.getvalue())


class WebSessionLifecycleTests(unittest.TestCase):
    def test_browser_refresh_does_not_restore_active_thread(self) -> None:
        """当前线程只保存在页面内存中，刷新后必须从新线程开始。"""

        html = INDEX_PATH.read_text(encoding="utf-8")

        self.assertIn("localStorage.removeItem('cw_thread');", html)
        self.assertIn("let threadId = null;", html)
        self.assertNotIn("localStorage.getItem('cw_thread')", html)
        self.assertNotIn("localStorage.setItem('cw_thread'", html)


if __name__ == "__main__":
    unittest.main()
