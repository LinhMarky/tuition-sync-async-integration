"""Render all 13 thesis visual assets (2 Chapter 1 conceptual diagrams,
3 Chapter 2 architecture/deployment/ERD diagrams, 5 Visual Paradigm UML
Sequence diagrams + matching .puml files, and 3 Chapter 3 empirical charts).

Run from repository root:
    .venv\\windows\\Scripts\\python.exe scripts/render_thesis_visuals.py
"""
from __future__ import annotations

from collections import defaultdict
import csv
from datetime import datetime
import html
from math import ceil
import os
from pathlib import Path
from statistics import mean, median
import subprocess
import tempfile

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/diagrams/png"
PUML_OUT = ROOT / "docs/diagrams/plantuml"
RESULTS = ROOT / "benchmark/results"

INK = "#111111"
SLATE = "#334155"
GRID = "#CBD5E1"
SPINE = "#475569"
SERIES = ("#2B5B84", "#3D7A6E")

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": SLATE,
    "savefig.facecolor": "white",
})


def find_browser() -> str | None:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


# ==============================================================================
# 1. PLANTUML SOURCE FILES (docs/diagrams/plantuml/seq_01..05.puml)
# ==============================================================================
PUML_FILES = {
    "seq_01_sync_rest.puml": """@startuml
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam style strictuml
skinparam defaultFontName "Segoe UI"
skinparam defaultFontSize 13
skinparam sequence {
  ParticipantBackgroundColor #C8E4FB
  ParticipantBorderColor #2B5B84
  LifeLineBorderColor #444444
  LifeLineBackgroundColor #8EC5F0
  ArrowColor #111111
  GroupBorderColor #333333
  GroupBackgroundColor #FFFFFF
}

participant "Dashboard / Postman" as Client
participant "Academic Service\\n(8081)" as Academic
participant "Finance Service\\n(8082)" as Finance
participant "Finance DB\\n(MySQL)" as DB

Client -> Academic : 1: POST /api/academic/tuitions/sync
activate Client
activate Academic
Academic -> Academic : 2: Lưu lần gửi và sent_at (academic_db)
alt Finance hoạt động, mã yêu cầu mới
  Academic -> Finance : 3: POST /api/finance/tuitions (timeout 2s / 5s)
  activate Finance
  Finance -> DB : 4: Xác thực, lưu hóa đơn và audit PROCESSED
  activate DB
  DB --> Finance : 5: Xác nhận commit giao dịch
  deactivate DB
  Finance --> Academic : 6: 201 Created (dữ liệu hóa đơn)
  deactivate Finance
  Academic --> Client : 7: Cập nhật COMPLETED, trả 201 Created
else Finance đang dừng hoặc lỗi kết nối
  Academic -x Finance : 3': Gọi REST thất bại (ngoại lệ I/O)
  Academic --> Client : 4': Cập nhật FAILED, trả 503 (0 hóa đơn)
end
deactivate Academic
deactivate Client
@enduml
""",
    "seq_02_async_normal.puml": """@startuml
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam style strictuml
skinparam defaultFontName "Segoe UI"
skinparam defaultFontSize 13
skinparam sequence {
  ParticipantBackgroundColor #C8E4FB
  ParticipantBorderColor #2B5B84
  LifeLineBorderColor #444444
  LifeLineBackgroundColor #8EC5F0
  ArrowColor #111111
}

participant "Dashboard / Postman" as Client
participant "Academic Service\\n(Producer)" as Academic
participant "RabbitMQ\\n(tuition.queue)" as Broker
participant "Finance Service & DB\\n(Consumer)" as Finance

Client -> Academic : 1: POST /api/academic/tuitions/async
activate Client
activate Academic
Academic -> Academic : 2: Lưu lần gửi và sent_at (academic_db)
Academic ->> Broker : 3: Publish Persistent (tuition.create)
activate Broker
Broker --> Academic : 4: Publisher Confirm (ACK, không trả về)
Academic --> Client : 5: Ghi QUEUED, trả ngay 202 Accepted
deactivate Academic
deactivate Client
Broker ->> Finance : 6: Giao thông điệp (prefetch = 1)
activate Finance
Finance -> Finance : 7: Lưu hóa đơn và audit (commit)
Finance --> Broker : 8: Gửi Manual ACK (xóa tin khỏi hàng đợi)
deactivate Finance
deactivate Broker
@enduml
""",
    "seq_03_async_recovery.puml": """@startuml
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam style strictuml
skinparam defaultFontName "Segoe UI"
skinparam defaultFontSize 13
skinparam sequence {
  ParticipantBackgroundColor #C8E4FB
  ParticipantBorderColor #2B5B84
  LifeLineBorderColor #444444
  LifeLineBackgroundColor #8EC5F0
  ArrowColor #111111
  NoteBackgroundColor #FFFFFF
  NoteBorderColor #444444
}

participant "Dashboard / Postman" as Client
participant "Academic Service\\n(8081)" as Academic
participant "RabbitMQ\\n(Durable Queue)" as Broker
participant "Finance Service & DB\\n(8082)" as Finance

== Giai đoạn 1: Finance dừng (stop finance-service) ==
Client -> Academic : 1: Gửi lô 5 yêu cầu ASYNC
activate Client
activate Academic
Academic ->> Broker : 2: Publish 5 tin Persistent vào tuition.queue
activate Broker
Broker --> Academic : 3: Publisher Confirm (Ready = 5, Consumers = 0)
Academic --> Client : 4: Ghi QUEUED, trả 202 Accepted (5/5)
deactivate Academic
deactivate Client
deactivate Broker

== Giai đoạn 2: Khởi động lại RabbitMQ (restart rabbitmq) ==
note over Broker : Durable Queue + Persistent Message + volume rabbitmq_data\\ngiữ nguyên 5/5 thông điệp trên đĩa qua lần khởi động lại

== Giai đoạn 3: Finance phục hồi (start finance-service) ==
Finance ->> Broker : 5: Consumer kết nối lại tuition.queue
activate Finance
activate Broker
Broker ->> Finance : 6: Lần lượt giao 5 tin tồn đọng (prefetch = 1)
Finance -> Finance : 7: Lưu 5/5 hóa đơn và audit (commit)
Finance --> Broker : 8: Gửi Manual ACK sau mỗi tin (Ready = 0)
deactivate Finance
deactivate Broker
@enduml
""",
    "seq_04_async_idempotency.puml": """@startuml
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam style strictuml
skinparam defaultFontName "Segoe UI"
skinparam defaultFontSize 13
skinparam sequence {
  ParticipantBackgroundColor #C8E4FB
  ParticipantBorderColor #2B5B84
  LifeLineBorderColor #444444
  LifeLineBackgroundColor #8EC5F0
  ArrowColor #111111
  NoteBackgroundColor #FFFFFF
  NoteBorderColor #444444
}

participant "RabbitMQ\\n(tuition.queue)" as Broker
participant "Finance Consumer\\n(TuitionService)" as Finance
participant "Finance DB\\n(UNIQUE request_id)" as DB

Broker ->> Finance : 1: Giao tin mang request_id đã tồn tại
activate Broker
activate Finance
Finance -> DB : 2: Kiểm tra existsByRequestId() và khóa UNIQUE
activate DB
DB --> Finance : 3: Xác nhận hóa đơn gốc đã tồn tại
deactivate DB
Finance -> DB : 4: Ghi nhật ký DUPLICATE_IGNORED (commit)
activate DB
DB --> Finance : 5: Xác nhận lưu nhật ký thành công
deactivate DB
Finance --> Broker : 6: Gửi Manual ACK để kết thúc bản tin trùng
deactivate Finance
deactivate Broker
@enduml
""",
    "seq_05_async_dlq.puml": """@startuml
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam style strictuml
skinparam defaultFontName "Segoe UI"
skinparam defaultFontSize 13
skinparam sequence {
  ParticipantBackgroundColor #C8E4FB
  ParticipantBorderColor #2B5B84
  LifeLineBorderColor #444444
  LifeLineBackgroundColor #8EC5F0
  ArrowColor #111111
  NoteBackgroundColor #FFFFFF
  NoteBorderColor #444444
}

participant "Finance DB\\n(message_audit_logs)" as DB
participant "Finance Consumer\\n(TuitionConsumer)" as Consumer
participant "RabbitMQ\\n(tuition.queue)" as Queue
participant "Dead-Letter\\n(tuition.dlx -> tuition.dlq)" as DLQ

Queue ->> Consumer : 1: Giao thông điệp lỗi (amount <= 0 hoặc sai JSON)
activate Queue
activate Consumer
Consumer -> Consumer : 2: Kiểm tra @Positive -> Vi phạm ràng buộc
Consumer -> DB : 3: Ghi sự kiện REJECTED_DLQ kèm lỗi (commit)
activate DB
DB --> Consumer : 4: Xác nhận lưu nhật ký lỗi
deactivate DB
Consumer --> Queue : 5: basicNack(deliveryTag, requeue = false)
deactivate Consumer
Queue ->> DLQ : 6: Chuyển hướng sang tuition.dlq (Ready +1)
activate DLQ
deactivate DLQ
deactivate Queue
@enduml
""",
}


# ==============================================================================
# 2. SVG DIAGRAM BUILDERS (CLASSIC VISUAL PARADIGM & DRAW.IO STYLE)
# ==============================================================================
VP_STYLE = """
  text { font-family: 'Segoe UI', Arial, sans-serif; fill: #111111; }
  .actor-box { fill: #C8E4FB; stroke: #2B5B84; stroke-width: 1.4; }
  .actor-title { font-size: 15px; font-weight: 700; text-anchor: middle; }
  .actor-sub { font-size: 12.5px; font-weight: 400; fill: #1E293B; text-anchor: middle; }
  .lifeline { stroke: #444444; stroke-width: 1.15; stroke-dasharray: 6,5; }
  .act-bar { fill: #8EC5F0; stroke: #2B5B84; stroke-width: 1.2; }
  .msg-solid { stroke: #111111; stroke-width: 1.5; fill: none; }
  .msg-dash { stroke: #111111; stroke-width: 1.4; stroke-dasharray: 6,4; fill: none; }
  .msg-label {
    font-size: 13.5px; font-weight: 500; fill: #111111;
    paint-order: stroke fill; stroke: #FFFFFF; stroke-width: 5px; stroke-linejoin: round;
  }
  .frame-box { fill: none; stroke: #333333; stroke-width: 1.3; }
  .frame-tab { fill: #E8F1FA; stroke: #333333; stroke-width: 1.3; }
  .frame-tag { font-size: 13px; font-weight: 700; fill: #111111; }
  .frame-cond {
    font-size: 13px; font-weight: 600; fill: #111111;
    paint-order: stroke fill; stroke: #FFFFFF; stroke-width: 5px;
  }
  .phase-line { stroke: #333333; stroke-width: 1.2; stroke-dasharray: 7,5; }
  .phase-pill { fill: #FFFFFF; stroke: #333333; stroke-width: 1.1; }
  .phase-text { font-size: 13.5px; font-weight: 700; text-anchor: middle; fill: #111111; }
  .uml-note { fill: #FFFFFF; stroke: #444444; stroke-width: 1.2; }
  .note-text { font-size: 13px; fill: #111111; text-anchor: middle; }
"""

TECH_STYLE = """
  .panel { fill: #FFFFFF; stroke: #94A3B8; stroke-width: 1.2; }
  .panel-title { font-size: 15px; font-weight: 700; fill: #111111; }
  .node-box { fill: #FFFFFF; stroke: #1E293B; stroke-width: 1.5; }
  .node-hdr { fill: #EDF4FA; stroke: #1E293B; stroke-width: 1.5; }
  .broker-box { fill: #F8FAFC; stroke: #2B5B84; stroke-width: 1.5; stroke-dasharray: 7,5; }
  .mw-box { fill: #EDF4FA; stroke: #2B5B84; stroke-width: 1.5; }
  .node-title { font-size: 14.5px; font-weight: 700; fill: #111111; text-anchor: middle; }
  .node-sub { font-size: 12.5px; fill: #334155; text-anchor: middle; }
  .node-item { font-size: 12.5px; fill: #1E293B; }
  .arr-solid { stroke: #1E293B; stroke-width: 1.6; fill: none; }
  .arr-dash { stroke: #1E293B; stroke-width: 1.4; stroke-dasharray: 6,4; fill: none; }
  .arr-lbl {
    font-size: 13px; font-weight: 600; fill: #111111; text-anchor: middle;
    paint-order: stroke fill; stroke: #FFFFFF; stroke-width: 4px;
  }
  .caption-note { font-size: 13px; font-style: italic; fill: #334155; }
"""

SVG_DEFS = """
  <defs>
    <marker id="sync-head" viewBox="0 0 10 10" refX="9.2" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#111111"/>
    </marker>
    <marker id="open-head" viewBox="0 0 10 10" refX="9.2" refY="5" markerWidth="8.5" markerHeight="8.5" orient="auto">
      <path d="M 0.8 1.2 L 9.2 5 L 0.8 8.8" fill="none" stroke="#111111" stroke-width="1.5"/>
    </marker>
    <marker id="tech-head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.5" markerHeight="7.5" orient="auto">
      <path d="M 0 1.2 L 9.5 5 L 0 8.8 z" fill="#1E293B"/>
    </marker>
    <marker id="tech-open" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 1 1.5 L 9 5 L 1 8.5" fill="none" stroke="#1E293B" stroke-width="1.5"/>
    </marker>
  </defs>
"""


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def vp_header_and_lifelines(actors: list[tuple[str, str]], xs: list[float], bottom_y: float, box_w: float = 210) -> str:
    parts = []
    hdr_y, hdr_h = 20, 54
    for (title, sub), x in zip(actors, xs):
        parts.append(f'<line class="lifeline" x1="{x}" y1="{hdr_y + hdr_h}" x2="{x}" y2="{bottom_y}"/>')
        parts.append(f'<rect class="actor-box" x="{x - box_w/2}" y="{hdr_y}" width="{box_w}" height="{hdr_h}" rx="2"/>')
        if sub:
            parts.append(f'<text class="actor-title" x="{x}" y="{hdr_y + 23}">{esc(title)}</text>')
            parts.append(f'<text class="actor-sub" x="{x}" y="{hdr_y + 42}">{esc(sub)}</text>')
        else:
            parts.append(f'<text class="actor-title" x="{x}" y="{hdr_y + 33}">{esc(title)}</text>')
    return "\n".join(parts)


def vp_act(x: float, y1: float, y2: float) -> str:
    return f'<rect class="act-bar" x="{x - 6}" y="{y1}" width="12" height="{y2 - y1}"/>'


def vp_msg(x1: float, x2: float, y: float, label: str, kind: str = "sync") -> str:
    dx = 6 if x2 > x1 else -6
    sx, ex = x1 + dx, x2 - dx
    cls = "msg-dash" if kind == "return" else "msg-solid"
    marker = "sync-head" if kind == "sync" else "open-head"
    return (
        f'<line class="{cls}" x1="{sx}" y1="{y}" x2="{ex}" y2="{y}" marker-end="url(#{marker})"/>\n'
        f'<text class="msg-label" x="{(sx + ex)/2}" y="{y - 8}" text-anchor="middle">{esc(label)}</text>'
    )


def vp_lost_msg(x1: float, x2: float, y: float, label: str) -> str:
    sx, ex = x1 + 6, x2 - 26
    return (
        f'<line class="msg-solid" x1="{sx}" y1="{y}" x2="{ex}" y2="{y}" marker-end="url(#sync-head)"/>\n'
        f'<line x1="{ex + 5}" y1="{y - 6}" x2="{ex + 17}" y2="{y + 6}" stroke="#111111" stroke-width="2"/>\n'
        f'<line x1="{ex + 17}" y1="{y - 6}" x2="{ex + 5}" y2="{y + 6}" stroke="#111111" stroke-width="2"/>\n'
        f'<text class="msg-label" x="{(sx + ex)/2}" y="{y - 8}" text-anchor="middle">{esc(label)}</text>'
    )


def vp_self(x: float, y: float, label: str) -> str:
    sx, loop_w, loop_h = x + 6, 40, 24
    return (
        f'<path class="msg-solid" d="M {sx} {y} L {sx + loop_w} {y} L {sx + loop_w} {y + loop_h} L {sx + 2} {y + loop_h}" marker-end="url(#sync-head)"/>\n'
        f'<text class="msg-label" x="{sx + loop_w + 8}" y="{y + 16}" text-anchor="start">{esc(label)}</text>'
    )


def vp_self_left(x: float, y: float, label: str) -> str:
    sx, loop_w, loop_h = x - 6, 36, 24
    return (
        f'<path class="msg-solid" d="M {sx} {y} L {sx - loop_w} {y} L {sx - loop_w} {y + loop_h} L {sx - 2} {y + loop_h}" marker-end="url(#sync-head)"/>\n'
        f'<text class="msg-label" x="{sx - loop_w - 8}" y="{y + 16}" text-anchor="end">{esc(label)}</text>'
    )


def vp_note(cx: float, y: float, w: float, h: float, lines: list[str]) -> str:
    x, fold = cx - w / 2, 12
    poly = f"{x},{y} {x + w - fold},{y} {x + w},{y + fold} {x + w},{y + h} {x},{y + h}"
    corner = f"M {x + w - fold} {y} L {x + w - fold} {y + fold} L {x + w} {y + fold}"
    start_y = y + (h - (len(lines) - 1) * 19) / 2 + 4
    txt = [f'<text class="note-text" x="{cx}" y="{start_y + i * 19}">{esc(ln)}</text>' for i, ln in enumerate(lines)]
    return f'<polygon class="uml-note" points="{poly}"/>\n<path d="{corner}" fill="none" stroke="#444444" stroke-width="1.2"/>\n' + "\n".join(txt)


def titled_box(x: float, y: float, w: float, h: float, title: str, sub: str = "", items: list[str] | None = None) -> str:
    hdr_h = 34 if not sub else 48
    out = [
        f'<rect class="node-box" x="{x}" y="{y}" width="{w}" height="{h}" rx="3"/>',
        f'<rect class="node-hdr" x="{x}" y="{y}" width="{w}" height="{hdr_h}" rx="3"/>',
    ]
    if sub:
        out.append(f'<text class="node-title" x="{x + w/2}" y="{y + 21}">{esc(title)}</text>')
        out.append(f'<text class="node-sub" x="{x + w/2}" y="{y + 40}">{esc(sub)}</text>')
    else:
        out.append(f'<text class="node-title" x="{x + w/2}" y="{y + 22}">{esc(title)}</text>')
    if items:
        for i, it in enumerate(items):
            out.append(f'<text class="node-item" x="{x + 14}" y="{y + hdr_h + 22 + i * 21}">{esc(it)}</text>')
    return "\n".join(out)


def wrap_svg(w: int, h: int, body: str, extra_style: str = "") -> str:
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html, body {{ width: {w}px; height: {h}px; background: #FFFFFF; overflow: hidden; }}
</style></head>
<body>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <style>{VP_STYLE}\n{extra_style}</style>
  <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
  {SVG_DEFS}
  {body}
</svg>
</body></html>"""


def build_fig_1_1() -> tuple[str, int, int]:
    w, h = 1280, 540
    parts = [
        '<rect class="panel" x="24" y="18" width="1232" height="232" rx="4"/>',
        '<text class="panel-title" x="46" y="48">a) Mô hình tích hợp đồng bộ (HTTP REST – Request/Response)</text>',
        titled_box(80, 74, 260, 116, "Dịch vụ Academic", "Bên gọi (HTTP Client)", ["Giữ luồng thực thi trong", "suốt thời gian chờ phản hồi"]),
        titled_box(900, 74, 260, 116, "Dịch vụ Finance", "Bên nhận (REST API)", ["Xác thực, lập hóa đơn", "và ghi cơ sở dữ liệu"]),
        '<line class="arr-solid" x1="340" y1="112" x2="898" y2="112" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="620" y="102">1. Gửi yêu cầu HTTP POST (chờ trực tiếp kết quả xử lý)</text>',
        '<line class="arr-dash" x1="900" y1="156" x2="342" y2="156" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="620" y="147">2. Phản hồi HTTP (201 Created khi thành công / 503 khi dịch vụ dừng)</text>',
        '<text class="caption-note" x="80" y="226">Đặc điểm: Hai dịch vụ phải cùng sẵn sàng tại thời điểm gọi; nếu Finance dừng, yêu cầu thất bại ngay.</text>',
        '<rect class="panel" x="24" y="274" width="1232" height="248" rx="4"/>',
        '<text class="panel-title" x="46" y="304">b) Mô hình tích hợp bất đồng bộ qua Middleware (MOM / RabbitMQ)</text>',
        titled_box(60, 330, 235, 122, "Dịch vụ Academic", "Producer (Bên phát tin)", ["Phát thông điệp và giải", "phóng sớm luồng xử lý"]),
        '<rect class="mw-box" x="480" y="330" width="310" height="122" rx="3"/>',
        '<text class="node-title" x="635" y="355">Message Broker (RabbitMQ)</text>',
        '<text class="node-sub" x="635" y="375">Định tuyến Exchange &amp; lưu giữ bền vững</text>',
        '<rect x="525" y="392" width="220" height="40" fill="#FFFFFF" stroke="#2B5B84" stroke-width="1.3"/>',
        '<line x1="570" y1="392" x2="570" y2="432" stroke="#2B5B84" stroke-width="1.1"/>',
        '<line x1="615" y1="392" x2="615" y2="432" stroke="#2B5B84" stroke-width="1.1"/>',
        '<line x1="660" y1="392" x2="660" y2="432" stroke="#2B5B84" stroke-width="1.1"/>',
        '<text class="node-sub" x="547" y="417">M3</text>',
        '<text class="node-sub" x="592" y="417">M2</text>',
        '<text class="node-sub" x="637" y="417">M1</text>',
        '<text class="node-sub" x="702" y="417">Queue</text>',
        titled_box(975, 330, 235, 122, "Dịch vụ Finance", "Consumer (Bên tiêu thụ)", ["Đọc tin theo năng lực,", "xử lý nền và gửi ACK"]),
        '<line class="arr-solid" x1="295" y1="368" x2="478" y2="368" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="387" y="358">1. Publish tin</text>',
        '<line class="arr-dash" x1="480" y1="414" x2="297" y2="414" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="387" y="405">2. Confirm (202)</text>',
        '<line class="arr-solid" x1="790" y1="368" x2="973" y2="368" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="882" y="358">3. Giao thông điệp</text>',
        '<line class="arr-dash" x1="975" y1="414" x2="792" y2="414" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="882" y="405">4. Manual ACK</text>',
        '<text class="caption-note" x="60" y="496">Đặc điểm: Tách rời thời điểm gửi và thời điểm lập hóa đơn; bảo toàn thông điệp khi Finance tạm thời gián đoạn.</text>',
    ]
    return wrap_svg(w, h, "\n".join(parts), TECH_STYLE), w, h


def build_fig_1_2() -> tuple[str, int, int]:
    w, h = 1280, 480
    parts = [
        '<rect class="broker-box" x="285" y="24" width="665" height="430" rx="5"/>',
        '<text class="panel-title" x="305" y="52">RabbitMQ Broker (Volume lưu trữ bền vững: rabbitmq_data)</text>',
        titled_box(28, 96, 205, 122, "Producer (Academic)", "TuitionProducer", ["delivery_mode = 2", "(Persistent)", "mandatory = true"]),
        '<rect class="mw-box" x="320" y="106" width="215" height="102" rx="3"/>',
        '<text class="node-title" x="427" y="138">Direct Exchange</text>',
        '<text class="node-sub" x="427" y="160">tuition.exchange</text>',
        '<text class="node-sub" x="427" y="182">(Durable = true)</text>',
        '<rect class="mw-box" x="685" y="106" width="230" height="102" rx="3"/>',
        '<text class="node-title" x="800" y="138">Queue chính</text>',
        '<text class="node-sub" x="800" y="160">tuition.queue (Durable)</text>',
        '<text class="node-sub" x="800" y="182">x-dead-letter-exchange</text>',
        titled_box(1035, 96, 218, 122, "Consumer (Finance)", "TuitionConsumer", ["prefetch = 1", "Commit finance_db", "trước khi gửi ACK"]),
        '<line class="arr-solid" x1="233" y1="134" x2="318" y2="134" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="259" y="122">Publish</text>',
        '<line class="arr-dash" x1="320" y1="180" x2="235" y2="180" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="259" y="198">Confirm</text>',
        '<line class="arr-solid" x1="535" y1="157" x2="683" y2="157" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="609" y="146">Binding: tuition.create</text>',
        '<line class="arr-solid" x1="915" y1="132" x2="1033" y2="132" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="992" y="120">Giao tin</text>',
        '<line class="arr-dash" x1="1035" y1="176" x2="917" y2="176" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="992" y="194">basicAck</text>',
        '<path class="arr-dash" d="M 1144 218 L 1144 264 L 835 264 L 835 210" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="1008" y="255">Từ chối tin lỗi: basicNack (requeue = false)</text>',
        '<rect class="node-box" x="345" y="318" width="225" height="96" rx="3"/>',
        '<rect class="node-hdr" x="345" y="318" width="225" height="34" rx="3"/>',
        '<text class="node-title" x="457" y="340">Dead-Letter Exchange</text>',
        '<text class="node-sub" x="457" y="368">tuition.dlx (Direct, Durable)</text>',
        '<text class="node-sub" x="457" y="392">Nhận bản tin bị loại bỏ</text>',
        '<rect class="node-box" x="690" y="318" width="225" height="96" rx="3"/>',
        '<rect class="node-hdr" x="690" y="318" width="225" height="34" rx="3"/>',
        '<text class="node-title" x="802" y="340">Dead-Letter Queue</text>',
        '<text class="node-sub" x="802" y="368">tuition.dlq (Durable)</text>',
        '<text class="node-sub" x="802" y="392">Cách ly để kiểm toán lỗi</text>',
        '<path class="arr-solid" d="M 765 208 L 765 282 L 457 282 L 457 316" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="605" y="274">Chuyển hướng dead-letter tự động</text>',
        '<line class="arr-solid" x1="570" y1="366" x2="688" y2="366" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="629" y="355">Key: tuition.dlq</text>',
    ]
    return wrap_svg(w, h, "\n".join(parts), TECH_STYLE), w, h


def build_arch() -> tuple[str, int, int]:
    """Hình 2.1: Publish/Confirm and Giao tin/ACK/NACK cleanly clear of dashed broker border."""
    w, h = 1280, 560
    parts = [
        titled_box(20, 195, 192, 140, "Trình khách & UI", "HTTP Client", ["Mini Dashboard (:8081)", "Postman Collection", "Python Benchmark"]),
        titled_box(262, 165, 248, 200, "academic-service", "Spring Boot (Cổng 8081)", [
            "AcademicController",
            "FinanceClient (RestClient)",
            "TuitionProducer (AMQP)",
            "TuitionRequests (JDBC)",
        ]),
        titled_box(271, 26, 230, 92, "academic_db (MySQL)", "Bảng tuition_requests", ["Lưu mọi lần gửi & sent_at"]),
        '<line class="arr-solid" x1="386" y1="165" x2="386" y2="120" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="430" y="148">JDBC</text>',
        '<line class="arr-solid" x1="212" y1="265" x2="260" y2="265" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="236" y="253">HTTP</text>',
        # Path 1: Sync REST
        '<path class="arr-solid" d="M 510 205 L 964 205" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="738" y="194">Luồng 1 (Đồng bộ): POST /api/finance/tuitions (REST)</text>',
        '<path class="arr-dash" d="M 966 236 L 512 236" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="738" y="228">Phản hồi trực tiếp: 201 / 200 / 400 / 503</text>',
        # Path 2: Async RabbitMQ (dashed broker x=592..884 -> 82px clear corridors on left & right!)
        '<rect class="broker-box" x="592" y="286" width="292" height="248" rx="4"/>',
        '<text class="panel-title" x="610" y="312">RabbitMQ Broker (AMQP 5672)</text>',
        '<rect class="mw-box" x="610" y="330" width="256" height="76" rx="3"/>',
        '<text class="node-title" x="738" y="356">tuition.exchange -> tuition.queue</text>',
        '<text class="node-sub" x="738" y="378">Direct, Durable, Persistent</text>',
        '<text class="node-sub" x="738" y="396">Routing key: tuition.create</text>',
        '<rect class="node-box" x="610" y="444" width="256" height="68" rx="3"/>',
        '<rect class="node-hdr" x="610" y="444" width="256" height="30" rx="3"/>',
        '<text class="node-title" x="738" y="465">tuition.dlx -> tuition.dlq</text>',
        '<text class="node-sub" x="738" y="496">Hàng đợi cách ly thông điệp lỗi</text>',
        # Left corridor (x=510..592, center=550 -> 100% clear of x=592 dashed line!)
        '<path class="arr-solid" d="M 510 332 L 608 332" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="550" y="322">Publish</text>',
        '<path class="arr-dash" d="M 610 364 L 512 364" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="550" y="383">Confirm</text>',
        # Right corridor (x=884..966, center=925 -> 100% clear of x=884 dashed line!)
        '<line class="arr-solid" x1="866" y1="350" x2="964" y2="350" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="925" y="339">Giao tin</text>',
        '<line class="arr-dash" x1="966" y1="385" x2="868" y2="385" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="925" y="404">ACK/NACK</text>',
        '<line class="arr-solid" x1="738" y1="406" x2="738" y2="442" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="804" y="430">NACK (requeue=false)</text>',
        # Finance Service
        titled_box(966, 165, 294, 235, "finance-service", "Spring Boot (Cổng 8082)", [
            "FinanceController (REST API)",
            "TuitionConsumer (Manual ACK)",
            "TuitionService (Nghiệp vụ chung)",
            "Spring Data JPA + Transaction",
        ]),
        titled_box(972, 26, 282, 98, "finance_db (MySQL)", "Lưu trữ hóa đơn & kiểm toán", [
            "tuition_invoices (UNIQUE request_id)",
            "message_audit_logs",
        ]),
        '<line class="arr-solid" x1="1113" y1="165" x2="1113" y2="126" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="1156" y="150">JPA / SQL</text>',
    ]
    return wrap_svg(w, h, "\n".join(parts), TECH_STYLE), w, h


def build_deployment() -> tuple[str, int, int]:
    w, h = 1280, 520
    parts = [
        titled_box(140, 20, 1000, 74, "Máy chủ thực nghiệm cục bộ (Host Loopback 127.0.0.1)", "", [
            "Trình duyệt Mini Dashboard (localhost:8081)   |   Postman & Python Benchmark   |   RabbitMQ UI (localhost:15672)   |   MySQL Client (localhost:3307)"
        ]),
        '<rect class="broker-box" x="36" y="132" width="1208" height="256" rx="5"/>',
        '<text class="panel-title" x="58" y="160">Mạng cầu nối nội bộ Docker Compose (bridge network)</text>',
    ]
    containers = [
        (68, "academic-service", "Java 17 / Spring Boot", ["Cổng host: 127.0.0.1:8081", "Nội bộ: academic-service:8081", "Chờ healthy: mysql, rabbitmq"]),
        (366, "finance-service", "Java 17 / Spring Boot", ["Cổng host: 127.0.0.1:8082", "Nội bộ: finance-service:8082", "Chờ healthy: mysql, rabbitmq"]),
        (664, "rabbitmq", "rabbitmq:3-management", ["AMQP: 127.0.0.1:5672", "Quản trị: 127.0.0.1:15672", "Healthcheck: port_connectivity"]),
        (962, "mysql", "mysql:8.0", ["Cổng host: 127.0.0.1:3307", "Nội bộ: mysql:3306", "Healthcheck: SELECT 1"]),
    ]
    for x, title, sub, items in containers:
        parts.append(titled_box(x, 182, 250, 146, title, sub, items))
        cx = x + 125
        parts.append(f'<line class="arr-solid" x1="{cx}" y1="94" x2="{cx}" y2="180" marker-end="url(#tech-head)"/>')

    parts.extend([
        '<line class="arr-solid" x1="318" y1="255" x2="364" y2="255" marker-end="url(#tech-head)"/>',
        '<text class="arr-lbl" x="341" y="244">HTTP</text>',
        '<text class="caption-note" x="68" y="366">Kết nối nội bộ: academic-service và finance-service giao tiếp với rabbitmq:5672 (AMQP) và mysql:3306 (JDBC).</text>',
        titled_box(664, 418, 250, 80, "Volume: rabbitmq_data", "/var/lib/rabbitmq", ["Lưu bền vững queue & message"]),
        titled_box(962, 418, 250, 80, "Volume: mysql_data", "/var/lib/mysql", ["Lưu academic_db & finance_db"]),
        '<line class="arr-solid" x1="789" y1="328" x2="789" y2="416" marker-end="url(#tech-head)"/>',
        '<line class="arr-solid" x1="1087" y1="328" x2="1087" y2="416" marker-end="url(#tech-head)"/>',
    ])
    return wrap_svg(w, h, "\n".join(parts), TECH_STYLE), w, h


def erd_entity(x: float, y: float, w: float, title: str, rows: list[tuple[str, str, str]]) -> str:
    row_h, hdr_h = 24, 36
    h = hdr_h + len(rows) * row_h + 10
    out = [
        f'<rect class="node-box" x="{x}" y="{y}" width="{w}" height="{h}" rx="2"/>',
        f'<rect class="node-hdr" x="{x}" y="{y}" width="{w}" height="{hdr_h}" rx="2"/>',
        f'<text class="node-title" x="{x + w/2}" y="{y + 23}">{esc(title)}</text>',
        f'<line x1="{x + 54}" y1="{y + hdr_h}" x2="{x + 54}" y2="{y + h}" stroke="#CBD5E1" stroke-width="1"/>',
    ]
    for i, (key, col, typ) in enumerate(rows):
        ry = y + hdr_h + 19 + i * row_h
        if key:
            out.append(f'<text x="{x + 27}" y="{ry}" font-size="11.5" font-weight="700" text-anchor="middle" fill="#2B5B84">{esc(key)}</text>')
        out.append(f'<text x="{x + 64}" y="{ry}" font-size="12.5" font-weight="600" fill="#111111">{esc(col)}</text>')
        out.append(f'<text x="{x + w - 12}" y="{ry}" font-size="11.5" text-anchor="end" fill="#475569">{esc(typ)}</text>')
    return "\n".join(out)


def build_erd() -> tuple[str, int, int]:
    """Hình 2.3: request_id (N:1) centered in wide 126px corridor between x=430 and x=556."""
    w, h = 1280, 540
    parts = [
        '<rect class="broker-box" x="24" y="20" width="406" height="496" rx="4"/>',
        '<text class="panel-title" x="40" y="48">Lược đồ academic_db (Dịch vụ Academic)</text>',
        erd_entity(40, 66, 374, "tuition_requests", [
            ("PK", "id", "BIGINT AUTO_INC"),
            ("IX", "request_id", "VARCHAR(64) BIN"),
            ("", "student_code", "VARCHAR(64)"),
            ("", "student_name", "VARCHAR(255)"),
            ("", "course_code", "VARCHAR(64)"),
            ("", "credits", "INT"),
            ("", "amount", "DECIMAL(12,2)"),
            ("", "mode", "ENUM(SYNC,ASYNC)"),
            ("", "academic_status", "ENUM(...)"),
            ("", "http_status", "INT"),
            ("", "sent_at", "DATETIME(3)"),
            ("", "response_at", "DATETIME(3)"),
            ("", "academic_response_ms", "BIGINT"),
            ("", "error_message", "VARCHAR(500)"),
        ]),
        '<rect class="broker-box" x="556" y="20" width="700" height="496" rx="4"/>',
        '<text class="panel-title" x="574" y="48">Lược đồ finance_db (Dịch vụ Finance – tách biệt hoàn toàn khóa ngoại vật lý)</text>',
        erd_entity(574, 66, 336, "tuition_invoices", [
            ("PK", "id", "BIGINT AUTO_INC"),
            ("UQ", "request_id", "VARCHAR(64) UNIQUE"),
            ("", "student_code", "VARCHAR(64)"),
            ("", "student_name", "VARCHAR(255)"),
            ("", "course_code", "VARCHAR(64)"),
            ("", "credits", "INT"),
            ("", "amount", "DECIMAL(12,2)"),
            ("", "source_mode", "ENUM(SYNC,ASYNC)"),
            ("", "status", "ENUM(PROCESSED)"),
            ("", "sent_at", "DATETIME(3)"),
            ("", "received_at", "DATETIME(3)"),
            ("", "processed_at", "DATETIME(3)"),
            ("", "queue_wait_ms", "BIGINT"),
            ("", "end_to_end_ms", "BIGINT"),
        ]),
        erd_entity(926, 66, 314, "message_audit_logs", [
            ("PK", "id", "BIGINT AUTO_INC"),
            ("IX", "request_id", "VARCHAR(64) BIN"),
            ("IX", "academic_attempt_id", "BIGINT"),
            ("", "source_mode", "ENUM(SYNC,ASYNC)"),
            ("", "event_type", "ENUM(3 loại)"),
            ("", "detail", "VARCHAR(500)"),
            ("", "created_at", "DATETIME(3)"),
        ]),
        # Logical correlation dashed lines (open corridor x=442..556, label centered at x=500!)
        '<path class="arr-dash" d="M 414 138 L 572 138" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="500" y="126">request_id (N:1)</text>',
        '<path class="arr-dash" d="M 414 114 L 442 114 L 442 468 L 1083 468 L 1083 284" marker-end="url(#tech-open)"/>',
        '<text class="arr-lbl" x="1083" y="458">tuition_requests.id -> academic_attempt_id</text>',
        '<text class="caption-note" x="574" y="502">Ghi chú: Nét đứt biểu thị quan hệ đối chiếu logic ở tầng ứng dụng (không dùng khóa ngoại xuyên lược đồ).</text>',
    ]
    return wrap_svg(w, h, "\n".join(parts), TECH_STYLE), w, h


def build_seq_01() -> tuple[str, int, int]:
    w, h = 1280, 540
    xs = [150, 470, 810, 1120]
    actors = [
        ("Dashboard / Postman", "Trình khách HTTP"),
        ("Academic Service", "(Cổng 8081)"),
        ("Finance Service", "(Cổng 8082)"),
        ("Finance DB", "(MySQL finance_db)"),
    ]
    parts = [
        vp_header_and_lifelines(actors, xs, 515),
        vp_act(xs[0], 112, 488),
        vp_act(xs[1], 112, 488),
        vp_act(xs[2], 218, 326),
        vp_act(xs[3], 256, 290),
        '<rect class="frame-box" x="45" y="182" width="1190" height="318"/>',
        '<polygon class="frame-tab" points="45,182 102,182 102,196 90,206 45,206"/>',
        '<text class="frame-tag" x="62" y="199">alt</text>',
        '<text class="frame-cond" x="116" y="199">[Finance hoạt động, mã yêu cầu mới]</text>',
        '<line class="phase-line" x1="45" y1="392" x2="1235" y2="392"/>',
        '<text class="frame-cond" x="62" y="413">[else: Finance đang dừng hoặc lỗi kết nối]</text>',
        vp_msg(xs[0], xs[1], 118, "1: POST /api/academic/tuitions/sync", "sync"),
        vp_self(xs[1], 144, "2: Lưu lần gửi và mốc sent_at (academic_db)"),
        vp_msg(xs[1], xs[2], 224, "3: POST /api/finance/tuitions (timeout 2s / 5s)", "sync"),
        vp_msg(xs[2], xs[3], 260, "4: Xác thực, lưu hóa đơn và audit PROCESSED", "sync"),
        vp_msg(xs[3], xs[2], 288, "5: Commit giao dịch thành công", "return"),
        vp_msg(xs[2], xs[1], 322, "6: 201 Created (hóa đơn và mốc thời gian)", "return"),
        vp_msg(xs[1], xs[0], 362, "7: Cập nhật COMPLETED, trả 201 Created", "return"),
        vp_lost_msg(xs[1], xs[2], 442, "3': Gọi REST thất bại (ngoại lệ I/O)"),
        vp_msg(xs[1], xs[0], 480, "4': Cập nhật FAILED, trả 503 (0 hóa đơn)", "return"),
    ]
    return wrap_svg(w, h, "\n".join(parts)), w, h


def build_seq_02() -> tuple[str, int, int]:
    """Hình 2.5: Wide 355px span between RabbitMQ (780) & Finance (1135) so step 7 clears RabbitMQ bar by >95px."""
    w, h = 1280, 520
    xs = [145, 455, 780, 1135]
    actors = [
        ("Dashboard / Postman", "Trình khách HTTP"),
        ("Academic Service", "(Producer - 8081)"),
        ("RabbitMQ Broker", "(tuition.queue)"),
        ("Finance Service & DB", "(Consumer - 8082)"),
    ]
    parts = [
        vp_header_and_lifelines(actors, xs, 495),
        vp_act(xs[0], 112, 294),
        vp_act(xs[1], 112, 294),
        vp_act(xs[2], 210, 470),
        vp_act(xs[3], 366, 470),
        vp_msg(xs[0], xs[1], 118, "1: POST /api/academic/tuitions/async", "sync"),
        vp_self(xs[1], 146, "2: Lưu lần gửi và mốc sent_at (academic_db)"),
        vp_msg(xs[1], xs[2], 214, "3: Publish Persistent (routing key: tuition.create)", "async"),
        vp_msg(xs[2], xs[1], 252, "4: Publisher Confirm (ACK, không bị trả về)", "return"),
        vp_msg(xs[1], xs[0], 288, "5: Ghi QUEUED, trả ngay 202 Accepted", "return"),
        '<line class="phase-line" x1="60" y1="328" x2="1220" y2="328"/>',
        '<rect class="phase-pill" x="455" y="315" width="370" height="26" rx="2"/>',
        '<text class="phase-text" x="640" y="333">Xử lý nền bất đồng bộ tại dịch vụ Finance</text>',
        vp_msg(xs[2], xs[3], 372, "6: Giao thông điệp (prefetch = 1)", "async"),
        vp_self_left(xs[3], 402, "7: Lưu hóa đơn & audit (commit)"),
        vp_msg(xs[3], xs[2], 464, "8: Gửi Manual ACK (xóa tin khỏi hàng đợi)", "return"),
    ]
    return wrap_svg(w, h, "\n".join(parts)), w, h


def build_seq_03() -> tuple[str, int, int]:
    w, h = 1280, 620
    xs = [145, 455, 780, 1135]
    actors = [
        ("Dashboard / Postman", "Trình khách HTTP"),
        ("Academic Service", "(Producer - 8081)"),
        ("RabbitMQ Broker", "(Durable / Persistent)"),
        ("Finance Service & DB", "(Consumer - 8082)"),
    ]
    parts = [
        vp_header_and_lifelines(actors, xs, 595),
        vp_act(xs[0], 138, 266),
        vp_act(xs[1], 138, 266),
        vp_act(xs[2], 174, 274),
        vp_act(xs[2], 426, 574),
        vp_act(xs[3], 426, 574),
        '<line class="phase-line" x1="55" y1="104" x2="1225" y2="104"/>',
        '<rect class="phase-pill" x="430" y="91" width="420" height="26" rx="2"/>',
        '<text class="phase-text" x="640" y="109">Giai đoạn 1: Finance dừng (stop finance-service)</text>',
        vp_msg(xs[0], xs[1], 144, "1: Gửi lô 5 yêu cầu ASYNC", "sync"),
        vp_msg(xs[1], xs[2], 182, "2: Publish 5 tin Persistent vào tuition.queue", "async"),
        vp_msg(xs[2], xs[1], 222, "3: Publisher Confirm (Ready = 5, Consumers = 0)", "return"),
        vp_msg(xs[1], xs[0], 260, "4: Ghi QUEUED, trả 202 Accepted (5/5)", "return"),
        '<line class="phase-line" x1="55" y1="306" x2="1225" y2="306"/>',
        '<rect class="phase-pill" x="415" y="293" width="450" height="26" rx="2"/>',
        '<text class="phase-text" x="640" y="311">Giai đoạn 2: Khởi động lại RabbitMQ (restart rabbitmq)</text>',
        vp_note(xs[2], 330, 500, 48, [
            "Durable Queue + Persistent Message + volume rabbitmq_data",
            "giữ nguyên 5/5 thông điệp trên đĩa (Ready = 5)",
        ]),
        '<line class="phase-line" x1="55" y1="398" x2="1225" y2="398"/>',
        '<rect class="phase-pill" x="425" y="385" width="430" height="26" rx="2"/>',
        '<text class="phase-text" x="640" y="403">Giai đoạn 3: Finance phục hồi (start finance-service)</text>',
        vp_msg(xs[3], xs[2], 434, "5: Consumer tự động kết nối lại tuition.queue", "async"),
        vp_msg(xs[2], xs[3], 474, "6: Lần lượt giao 5 tin tồn đọng (prefetch = 1)", "async"),
        vp_self_left(xs[3], 504, "7: Lưu 5/5 hóa đơn & audit (commit)"),
        vp_msg(xs[3], xs[2], 568, "8: Gửi Manual ACK sau mỗi tin (Ready = 0)", "return"),
    ]
    return wrap_svg(w, h, "\n".join(parts)), w, h


def build_seq_04() -> tuple[str, int, int]:
    w, h = 1280, 460
    xs = [220, 640, 1060]
    actors = [
        ("RabbitMQ Broker", "(tuition.queue)"),
        ("Finance Consumer", "(TuitionService)"),
        ("Finance DB", "(UNIQUE request_id)"),
    ]
    parts = [
        vp_header_and_lifelines(actors, xs, 438, box_w=230),
        vp_act(xs[0], 112, 344),
        vp_act(xs[1], 112, 344),
        vp_act(xs[2], 156, 202),
        vp_act(xs[2], 246, 292),
        vp_msg(xs[0], xs[1], 118, "1: Giao thông điệp mang request_id đã tồn tại", "async"),
        vp_msg(xs[1], xs[2], 162, "2: Kiểm tra existsByRequestId() (khóa UNIQUE)", "sync"),
        vp_msg(xs[2], xs[1], 198, "3: Xác nhận hóa đơn gốc đã tồn tại", "return"),
        vp_msg(xs[1], xs[2], 252, "4: Ghi nhật ký DUPLICATE_IGNORED (commit)", "sync"),
        vp_msg(xs[2], xs[1], 288, "5: Xác nhận lưu nhật ký thành công", "return"),
        vp_msg(xs[1], xs[0], 338, "6: Gửi Manual ACK để kết thúc bản tin trùng", "return"),
        vp_note(640, 368, 690, 48, [
            "Giữ nguyên hóa đơn gốc duy nhất; cùng cơ chế áp dụng cho cả tranh chấp",
            "đồng thời REST/AMQP và tình huống sập tiến trình trước khi kịp gửi ACK.",
        ]),
    ]
    return wrap_svg(w, h, "\n".join(parts)), w, h


def build_seq_05() -> tuple[str, int, int]:
    w, h = 1280, 470
    xs = [155, 480, 815, 1125]
    actors = [
        ("Finance DB", "(message_audit_logs)"),
        ("Finance Consumer", "(TuitionConsumer)"),
        ("RabbitMQ Queue chính", "(tuition.queue)"),
        ("Dead-Letter Queue", "(tuition.dlx -> tuition.dlq)"),
    ]
    parts = [
        vp_header_and_lifelines(actors, xs, 448, box_w=220),
        vp_act(xs[2], 112, 368),
        vp_act(xs[1], 112, 322),
        vp_act(xs[0], 224, 272),
        vp_act(xs[3], 356, 382),
        vp_msg(xs[2], xs[1], 118, "1: Giao tin lỗi (amount <= 0 hoặc JSON hỏng)", "async"),
        vp_self(xs[1], 154, "2: Kiểm tra @Positive -> Vi phạm ràng buộc"),
        vp_msg(xs[1], xs[0], 230, "3: Ghi sự kiện REJECTED_DLQ kèm lỗi (commit)", "sync"),
        vp_msg(xs[0], xs[1], 268, "4: Xác nhận commit nhật ký lỗi", "return"),
        vp_msg(xs[1], xs[2], 316, "5: basicNack(deliveryTag, requeue = false)", "return"),
        vp_msg(xs[2], xs[3], 362, "6: Định tuyến sang tuition.dlq (Ready +1)", "async"),
        vp_note(640, 396, 660, 36, [
            "Tham số requeue = false ngăn bản tin lỗi lặp vô hạn và giữ nguyên mẫu lỗi tại tuition.dlq.",
        ]),
    ]
    return wrap_svg(w, h, "\n".join(parts)), w, h


def render_svg_diagrams():
    PUML_OUT.mkdir(parents=True, exist_ok=True)
    for name, content in PUML_FILES.items():
        (PUML_OUT / name).write_text(content.strip() + "\n", encoding="utf-8")

    browser = find_browser()
    if not browser:
        print("Warning: Chrome/Edge not found; skipping SVG->PNG rasterization.")
        return

    jobs = {
        "fig_1_1_sync_vs_async.png": build_fig_1_1,
        "fig_1_2_rabbitmq_mechanism.png": build_fig_1_2,
        "diagram_architecture.png": build_arch,
        "diagram_deployment_docker.png": build_deployment,
        "diagram_database_erd.png": build_erd,
        "seq_01_sync_rest.png": build_seq_01,
        "seq_02_async_normal.png": build_seq_02,
        "seq_03_async_recovery.png": build_seq_03,
        "seq_04_async_idempotency.png": build_seq_04,
        "seq_05_async_dlq.png": build_seq_05,
    }
    with tempfile.TemporaryDirectory(prefix="vp_svg_") as tmp:
        tmp_dir = Path(tmp)
        user_dir = tmp_dir / "profile"
        user_dir.mkdir()
        for png_name, builder in jobs.items():
            html_str, w, h = builder()
            html_file = tmp_dir / (Path(png_name).stem + ".html")
            html_file.write_text(html_str, encoding="utf-8")
            cmd = [
                browser,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--user-data-dir={user_dir}",
                "--force-device-scale-factor=2",
                f"--window-size={w},{h}",
                f"--screenshot={OUT / png_name}",
                html_file.resolve().as_uri(),
            ]
            subprocess.run(cmd, check=True, capture_output=True)


# ==============================================================================
# 3. BENCHMARK EMPIRICAL CHARTS (Hình 3.8, 3.9, 3.10)
# ==============================================================================
def read_benchmark():
    with (RESULTS / "benchmark_summary.csv").open(encoding="utf-8", newline="") as file:
        summary = {(r["Experiment"], r["Mode"]): r for r in csv.DictReader(file)}
    with (RESULTS / "benchmark_details.csv").open(encoding="utf-8", newline="") as file:
        details = defaultdict(list)
        for row in csv.DictReader(file):
            details[row["experiment"], row["mode"]].append(row)
    return summary, details


def duration(start: str, stop: str) -> float:
    return (
        datetime.fromisoformat(stop.replace("Z", "+00:00"))
        - datetime.fromisoformat(start.replace("Z", "+00:00"))
    ).total_seconds()


def benchmark_stats(summary, details):
    result = {}
    for key, rows in details.items():
        response = sorted(float(r["academic_response_ms"]) for r in rows)
        invoices = [r for r in rows if r["finance_processed"].lower() == "true"]
        n = len(response)
        processing_rate = (
            len(invoices) / duration(min(r["sent_at"] for r in rows), max(r["processed_at"] for r in invoices))
            if invoices
            else None
        )
        dispatch_rate = n / duration(min(r["sent_at"] for r in rows), max(r["response_at"] for r in rows))
        result[key] = {
            "total": n,
            "invoices": len(invoices),
            "min": response[0],
            "mean": mean(response),
            "median": median(response),
            "p95": response[ceil(0.95 * n) - 1],
            "p99": response[ceil(0.99 * n) - 1],
            "max": response[-1],
            "dispatch": dispatch_rate,
            "throughput": processing_rate,
            "queue": mean(float(r["queue_wait_ms"]) for r in invoices) if invoices else None,
            "end": mean(float(r["end_to_end_ms"]) for r in invoices) if invoices else None,
        }
        saved = summary[key]
        assert n == int(saved["Total Requests"])
        assert float(saved["Success Rate %"]) == 100 * sum(r["dispatch_success"].lower() == "true" for r in rows) / n
        assert float(saved["Data Loss %"]) == 100 * (n - len(invoices)) / n
    return result


def localized(value: float, digits: int = 2) -> str:
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def style_axes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(SPINE)
    ax.spines["bottom"].set_color(SPINE)
    ax.spines["left"].set_linewidth(0.9)
    ax.spines["bottom"].set_linewidth(0.9)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.75)


def grouped_bars(ax, heading: str, groups, limit: float, unit: str, ticks):
    style_axes(ax)
    if heading:
        ax.set_title(heading, loc="center", fontsize=11.5, fontweight="bold", pad=12, color=INK)
    ax.set_ylim(0, limit)
    ax.set_yticks(ticks)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: localized(x, 0) + unit))
    ax.set_xticks(range(len(groups)), [g[0] for g in groups], fontsize=10.5)
    ax.tick_params(axis="both", length=3, color=SPINE, labelsize=10)

    labels = ("Đồng bộ (HTTP REST)", "Bất đồng bộ (RabbitMQ)")
    for j, color in enumerate(SERIES):
        places = [i + (-0.17, 0.17)[j] for i in range(len(groups))]
        values = [g[1][j] for g in groups]
        ax.bar(places, values, width=0.29, color=color, edgecolor="#1E293B", linewidth=0.6, label=labels[j])
        for x, value in zip(places, values):
            if value == 0:
                ax.plot((x - 0.14, x + 0.14), (0, 0), color=color, lw=2.0, clip_on=False)
            txt = localized(value, 0 if unit == "%" else 2) + unit
            ax.annotate(
                txt,
                (x, value),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center",
                fontsize=9.5,
                color=INK,
                fontweight="bold",
            )


def render_charts(summary, details, stats):
    load = [stats["Load", mode] for mode in ("SYNC", "ASYNC")]
    fig = plt.figure(figsize=(10.6, 4.8), facecolor="white")
    ax1 = fig.add_axes([0.08, 0.14, 0.54, 0.68])
    ax2 = fig.add_axes([0.71, 0.14, 0.25, 0.68])
    grouped_bars(
        ax1,
        "a) Thời gian phản hồi tại Academic (ms)",
        [(lbl, [r[k] for r in load]) for lbl, k in (("Trung bình", "mean"), ("Phân vị P95", "p95"), ("Lớn nhất", "max"))],
        1150,
        "",
        [0, 250, 500, 750, 1000],
    )
    grouped_bars(
        ax2,
        "b) Thời gian đầu cuối (ms)",
        [("Trung bình", [r["end"] for r in load])],
        8400,
        "",
        [0, 2000, 4000, 6000, 8000],
    )
    fig.legend(
        *ax1.get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.98),
        ncol=2,
        frameon=True,
        edgecolor=GRID,
        facecolor="white",
        fontsize=10.5,
    )
    fig.savefig(OUT / "chart_response_latency.png", dpi=300)
    plt.close(fig)

    outage = [summary["Outage", mode] for mode in ("SYNC", "ASYNC")]
    fig = plt.figure(figsize=(9.6, 4.3), facecolor="white")
    ax = fig.add_axes([0.11, 0.15, 0.84, 0.69])
    grouped_bars(
        ax,
        "",
        [
            ("Tiếp nhận thành công (5 yêu cầu)", [float(r["Success Rate %"]) for r in outage]),
            ("Thiếu hóa đơn sau phục hồi", [float(r["Data Loss %"]) for r in outage]),
        ],
        118,
        "%",
        [0, 25, 50, 75, 100],
    )
    ax.set_ylabel("Tỷ lệ quan sát (%)", fontsize=10.5)
    fig.legend(
        *ax.get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.98),
        ncol=2,
        frameon=True,
        edgecolor=GRID,
        facecolor="white",
        fontsize=10.5,
    )
    fig.savefig(OUT / "chart_fault_tolerance.png", dpi=300)
    plt.close(fig)

    fig = plt.figure(figsize=(10.6, 4.8), facecolor="white")
    end_limit = ceil(
        max(
            duration(
                min(r["sent_at"] for r in details["Load", mode]),
                max(r["processed_at"] for r in details["Load", mode]),
            )
            for mode in ("SYNC", "ASYNC")
        ) / 2
    ) * 2
    titles = ("a) Luồng đồng bộ (HTTP REST – 50 yêu cầu)", "b) Luồng bất đồng bộ (RabbitMQ – 50 yêu cầu)")
    legend_data = None
    for i, mode in enumerate(("SYNC", "ASYNC")):
        ax = fig.add_axes([0.08 + 0.47 * i, 0.15, 0.40, 0.66])
        style_axes(ax)
        rows = sorted(details["Load", mode], key=lambda r: (r["sent_at"], r["request_id"]))
        first = rows[0]["sent_at"]
        for key, label, color, marker in (
            ("response_at", "Academic phản hồi", "#2B5B84", "o"),
            ("received_at", "Finance tiếp nhận", "#B85D19", "^"),
            ("processed_at", "Finance hoàn tất hóa đơn", "#3D7A6E", "s"),
        ):
            ax.scatter(
                range(1, 51),
                [duration(first, r[key]) for r in rows],
                s=22,
                c=color,
                marker=marker,
                label=label,
                alpha=0.9,
                linewidths=0,
            )
        ax.set_title(titles[i], loc="center", fontsize=11, fontweight="bold", pad=10, color=INK)
        ax.set(xlim=(0, 51), ylim=(0, end_limit), xticks=(1, 10, 20, 30, 40, 50))
        ax.set_xlabel("Thứ tự yêu cầu theo mốc gửi (sent_at)", fontsize=10)
        if i == 0:
            ax.set_ylabel("Thời gian tính từ yêu cầu đầu tiên (giây)", fontsize=10)
            legend_data = ax.get_legend_handles_labels()
        ax.tick_params(axis="both", length=3, color=SPINE, labelsize=9.5)

    fig.legend(
        *legend_data,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.98),
        ncol=3,
        frameon=True,
        edgecolor=GRID,
        facecolor="white",
        fontsize=10,
    )
    fig.savefig(OUT / "chart_latency_breakdown.png", dpi=300)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    render_svg_diagrams()
    summary, details = read_benchmark()
    stats = benchmark_stats(summary, details)
    render_charts(summary, details, stats)
    print("Rendered all 13 thesis visual assets and 5 PlantUML files.")


if __name__ == "__main__":
    main()
