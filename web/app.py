"""简单 Python 后端：托管前端页面，并把聊天请求转发给 LangGraph Agent Server。

架构（相比纯静态 HTML 的简化点）：
    浏览器(8080)  --POST /api/chat-->  本服务  --REST-->  langgraph dev(2024)
    - 页面和接口同源，浏览器没有跨域问题；
    - thread_id、assistant、interrupt/resume 等协议细节都在这处理，
      前端 JS 只剩"发消息、显示回复、新会话"三件事。

用法：
    终端 1（启动 AI 大脑）：
        cd 项目目录
        source .venv/bin/activate
        langgraph dev
    终端 2（启动页面 + 聊天接口）：
        python3 web/app.py
    浏览器打开：http://127.0.0.1:8080

环境变量（也可写在项目根 .env 里）：
    LANGGRAPH_URL   LangGraph Agent Server 地址，默认 http://127.0.0.1:2024
    CHAT_USER_ID    用户 ID，默认 lk
"""

from __future__ import annotations

import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent
PROJECT_DIR = WEB_DIR.parent
RUN_TIMEOUT = 180  # 一次对话最多等待秒数（联网搜索可能较慢）


def _env(key: str, default: str) -> str:
    """优先读进程环境变量，其次读项目根 .env，最后用默认值。"""
    value = os.getenv(key)
    if value:
        return value.strip()
    try:
        for line in (PROJECT_DIR / ".env").read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return default


LANGGRAPH_URL = _env("LANGGRAPH_URL", "http://127.0.0.1:2024").rstrip("/")
ASSISTANT_ID = "customer_service"  # langgraph.json 里注册的主图名
USER_ID = _env("CHAT_USER_ID", "lk")
PORT = int(_env("PORT", "8080"))
DEBUG_GRAPH = os.getenv("DEBUG_GRAPH", "1") != "0"  # 图执行调试日志开关


def _log(*parts: object) -> None:
    """图执行调试日志；DEBUG_GRAPH=0 时静默。"""
    if DEBUG_GRAPH:
        print(*parts, flush=True)


def post_json(url: str, payload: dict, timeout: int = 30) -> dict | list:
    """向 LangGraph Agent Server 发送 POST 并解析 JSON。"""
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_json(url: str, timeout: int = 30) -> dict:
    """向 LangGraph Agent Server 发送 GET 并解析 JSON。"""
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _summarize(obj: object, limit: int = 300) -> str:
    """把节点输出转成可读文本并截断，避免刷屏。"""
    try:
        text = json.dumps(obj, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        text = str(obj)
    if len(text) > limit:
        return text[:limit] + f"…（共 {len(text)} 字符）"
    return text


def _handle_stream_event(event_name: str, raw: str) -> None:
    """解析一个 SSE 事件，并打印主图或子图的当前节点。"""

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return

    # 开启 stream_subgraphs 后，event 名称形如
    # updates|recommend_rental:任务ID|database_query:任务ID。
    parts = event_name.split("|") if event_name else ["message"]
    event_type = parts[0]
    namespace = [part.split(":", 1)[0] for part in parts[1:] if part]

    if event_type == "metadata" and isinstance(data, dict):
        _log(f"[图] 运行: {str(data.get('run_id', ''))[:8]}")
    elif event_type == "updates" and isinstance(data, dict):
        for node, output in data.items():
            if node == "__interrupt__":
                for item in output or []:
                    value = item.get("value") if isinstance(item, dict) else item
                    # 中断内容需要完整展示，不能使用 300 字摘要。
                    detail = json.dumps(value, ensure_ascii=False, default=str)
                    _log(f"[图]   ◀── 中断: {detail}")
                continue

            node_path = " / ".join([*namespace, node])
            _log(f"[图] ──▶ {node_path}")
            _log(f"[图]     输出: {_summarize(output)}")
    elif event_type == "error":
        _log(f"[图] 执行错误: {_summarize(data)}")


def _stream_run(url: str, payload: dict, timeout: int = RUN_TIMEOUT) -> None:
    """用 updates 模式的流式接口运行主图，并在终端逐节点打印日志。

    SSE 事件（stream_mode=["updates"]）：
      - updates  : 每个节点执行完的输出，键是节点名（子图节点带前缀）；
                   节点中断时以 __interrupt__ 键携带中断数据
      - 其余元信息（run 状态等）通过后续 GET 线程状态接口获取
    """
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    _log("[客服] 开始运行主图 …")
    event_name = "message"
    data_lines: list[str] = []

    def dispatch_event() -> None:
        nonlocal event_name, data_lines
        if data_lines:
            _handle_stream_event(event_name, "\n".join(data_lines))
        event_name = "message"
        data_lines = []

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
            if line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
            elif not line:
                dispatch_event()
        # 兼容最后一个事件没有以空行结束的响应。
        dispatch_event()


def _thread_interrupts(state: dict) -> list:
    """从线程状态响应里提取中断列表。

    新版 Agent Server：中断数据在响应顶层 `interrupts`（元素是
    {id, value, resumable, ns, when}，value 才是业务 payload）；
    旧版/部分接口：在 `values.__interrupt__`。两种都兼容。
    """
    values = state.get("values") or {}
    return (
        state.get("interrupts")
        or values.get("__interrupt__")
        or state.get("__interrupt__")
        or []
    )


def chat(message: str, thread_id: str | None) -> dict:
    """把一条用户消息交给主图，返回回复内容与线程信息（含 interrupt 结构化数据）。"""
    # 1) 没有线程就创建一个
    if not thread_id:
        thread_id = post_json(f"{LANGGRAPH_URL}/threads", {})["thread_id"]

    # 2) 上一轮若被 interrupt（如预订信息收集），这轮用 Command.resume 继续；
    #    否则作为新消息发送。多轮上下文由服务端 PostgreSQL checkpoint 保存。
    state = get_json(f"{LANGGRAPH_URL}/threads/{thread_id}/state")
    if _thread_interrupts(state):
        # Agent Server REST 协议要求 command 与 input 同为请求顶层字段。
        # 把 Command 塞进 input 会被当作普通图状态，无法恢复 interrupt。
        run_data = {"command": {"resume": message}}
    else:
        run_data = {
            "input": {
                "messages": [{"role": "human", "content": message}]
            }
        }

    # 3) 运行主图：updates 模式流式接口，终端逐节点打印日志。
    #    注意：Agent Server 的 stream_mode 只接受 values/messages/updates/
    #    events/debug/tasks/checkpoints/custom/messages-tuple，没有
    #    "interrupt" 和 "metadata"（传了会 422）；中断数据会以
    #    __interrupt__ 键出现在 updates 事件里，且 GET 线程状态时也能读到。
    #    configurable 必须嵌套在 config 下，顶层会被静默忽略。
    _stream_run(
        f"{LANGGRAPH_URL}/threads/{thread_id}/runs/stream",
        {
            "assistant_id": ASSISTANT_ID,
            **run_data,
            "config": {"configurable": {"user_id": USER_ID}},
            "stream_mode": ["updates"],
            "stream_subgraphs": True,
        },
    )

    # 4) 取最新状态：当前中断提示优先，其次才是最后一条 AI 消息。
    # 中断本身不写入 messages；如果先读取历史 AI 消息，会把上一轮答案
    # 错当成本轮提示，导致用户看不到当前需要确认或补充的内容。
    state = get_json(f"{LANGGRAPH_URL}/threads/{thread_id}/state")
    values = state.get("values") or {}
    messages = values.get("messages") or []

    # 中断数据在响应顶层 interrupts（兼容旧格式 values.__interrupt__）。
    interrupts = _thread_interrupts(state)
    interrupted = bool(interrupts)
    interrupt_data = None
    if interrupted and isinstance(interrupts[0], dict):
        entry = interrupts[0]
        # entry 是 {id, value, ...} 时取 value；个别接口直接给 payload 时就用 entry
        interrupt_data = entry["value"] if "value" in entry else entry

    reply = ""
    if interrupted:
        if isinstance(interrupt_data, dict):
            reply = interrupt_data.get("message") or str(interrupt_data)
        elif interrupt_data is not None:
            reply = str(interrupt_data)

    if not reply:
        # 没有中断提示时，读取本轮正常生成的最后一条 AI 消息。
        for msg in reversed(messages):
            content = msg.get("content")
            if (
                msg.get("type") == "ai"
                and isinstance(content, str)
                and content.strip()
            ):
                reply = content
                break

    if not reply:
        # 兜底 1：信息收集未完成（例如 resume 后仍缺字段且达到调用上限，
        # 图以 incomplete 结束），把缺少的字段翻译成中文提示。
        missing = None
        if isinstance(interrupt_data, dict):
            missing = interrupt_data.get("missing_required_fields")
        if not missing:
            missing = values.get("missing_required_fields") or []
        if missing:
            labels = {
                "city": "租房城市",
                "budget_min": "最低预算",
                "budget_max": "最高预算",
                "districts": "区域",
                "room_types": "房型",
                "rental_mode": "租赁方式",
                "phone": "手机号",
                "house_title": "房源名称",
                "check_in_date": "入住日期",
                "check_out_date": "退房日期",
            }
            names = "、".join(labels.get(field, str(field)) for field in missing)
            reply = f"信息收集还未完成，还需要：{names}。请直接告诉我。"
        # 兜底 2：图正常结束但没有任何文字输出，给一个可读提示而非空回复
        if not reply:
            reply = "已收到您的消息，但没有生成回复。请换个说法再试一次，或直接告诉我您的需求。"
    return {
        "reply": reply,
        "thread_id": thread_id,
        "interrupted": interrupted,
        "interrupt": interrupt_data,
    }


def list_sessions(limit: int = 50) -> list[dict]:
    """返回最近的会话列表（按更新时间倒序），带最后一条消息预览。"""
    try:
        # extract 直接让 Agent Server 从每个线程里取出最后一条消息，避免拉全量状态
        threads = post_json(
            f"{LANGGRAPH_URL}/threads/search",
            {"limit": limit, "offset": 0, "extract": {"last_msg": "values.messages[-1]"}},
        )
    except Exception:
        # 个别版本不支持 extract 时降级：只返回线程基本信息
        threads = post_json(f"{LANGGRAPH_URL}/threads/search", {"limit": limit, "offset": 0})

    sessions = []
    for thread in threads or []:
        if not isinstance(thread, dict):
            continue
        thread_id = thread.get("thread_id")
        if not thread_id:
            continue
        last_msg = (thread.get("extracted") or {}).get("last_msg")
        last_message = None
        if isinstance(last_msg, dict) and isinstance(last_msg.get("content"), str):
            last_message = last_msg["content"][:80]
        sessions.append({
            "thread_id": thread_id,
            "updated_at": thread.get("updated_at"),
            "last_message": last_message,
        })
    sessions.sort(key=lambda s: s.get("updated_at") or "", reverse=True)
    return sessions


def session_messages(thread_id: str) -> list[dict]:
    """返回某个线程的人类/AI 消息历史，用于恢复会话时回显。"""
    state = get_json(f"{LANGGRAPH_URL}/threads/{thread_id}/state")
    values = state.get("values") or {}
    messages = []
    for msg in values.get("messages") or []:
        role = msg.get("type")
        content = msg.get("content")
        if role in ("human", "ai") and isinstance(content, str) and content.strip():
            messages.append({"role": role, "content": content})
    # 线程停在中断点且历史里没有对应文字时，把中断的提示补成一条 AI 消息，
    # 恢复会话时能看到"系统刚才在问什么"
    interrupts = _thread_interrupts(state)
    if interrupts and isinstance(interrupts[0], dict):
        entry = interrupts[0]
        payload = entry.get("value") or entry
        if isinstance(payload, dict) and payload.get("message"):
            messages.append({"role": "ai", "content": payload["message"]})
    return messages


MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, obj, status: int = 200) -> None:
        self._send(
            status,
            json.dumps(obj, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self._send(200, (WEB_DIR / "index.html").read_bytes(),
                       "text/html; charset=utf-8")
            return
        if path == "/api/sessions":
            try:
                self._send_json({"sessions": list_sessions()})
            except Exception as exc:  # noqa: BLE001 —— 前端需要可读的错误信息
                self._send_json({"error": f"{type(exc).__name__}: {exc}"}, status=500)
            return
        if path.startswith("/api/sessions/") and path.endswith("/messages"):
            thread_id = path[len("/api/sessions/"):-len("/messages")]
            try:
                self._send_json({"messages": session_messages(thread_id)})
            except Exception as exc:  # noqa: BLE001 —— 前端需要可读的错误信息
                self._send_json({"error": f"{type(exc).__name__}: {exc}"}, status=500)
            return
        # 静态资源（如 /images/house-1.jpg），限制只能访问 web 目录内文件
        file = (WEB_DIR / path.lstrip("/")).resolve()
        if file.is_relative_to(WEB_DIR) and file.is_file():
            self._send(200, file.read_bytes(),
                       MIME_TYPES.get(file.suffix.lower(), "application/octet-stream"))
            return
        self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        if self.path != "/api/chat":
            self.send_error(404, "Not Found")
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(length).decode("utf-8"))
            message = (req.get("message") or "").strip()
            if not message:
                self._send_json({"error": "message 不能为空"}, status=400)
                return
            result = chat(message, req.get("thread_id") or None)
            self._send_json(result)
        except Exception as exc:  # noqa: BLE001 —— 前端需要可读的错误信息
            self._send_json({"error": f"{type(exc).__name__}: {exc}"}, status=500)

    def log_message(self, fmt, *args) -> None:  # 精简默认日志
        super().log_message(fmt, *args)


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"客服页面:     http://127.0.0.1:{PORT}")
    print(f"AI 大脑(LangGraph Agent Server): {LANGGRAPH_URL}")
    print(f"用户 ID:      {USER_ID}")
    print("按 Ctrl+C 停止")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
