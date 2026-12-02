"""Render thesis engineering figures and calculate statistics from recorded runs."""
from collections import defaultdict
import csv
from datetime import datetime
from math import ceil
from pathlib import Path
from statistics import mean, median

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/diagrams/png"
RESULTS = ROOT / "benchmark/results"
BLUE, EDGE, INK, MUTED, LIGHT = "#7CC4FA", "#2B6CB0", "#162D45", "#49647F", "#EDF5FC"
SERIES = ("#2852AE", "#087F70")
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "savefig.facecolor": "white"})

SEQUENCES = {
    "sequence_sync_vp": (
        "Đồng bộ qua REST", ("Dashboard", "Academic", "Finance", "finance_db"),
        (
            (0, 1, "POST /api/academic/tuitions/sync", False),
            (1, 1, "Ghi lần gửi và sent_at", False),
            (1, 2, "POST /api/finance/tuitions", False),
            (2, 3, "Ghi hóa đơn và audit trong giao dịch", False),
            (3, 2, "Commit thành công", True),
            (2, 1, "201 Created", True),
            (1, 1, "Ghi COMPLETED và response_at", False),
            (1, 0, "201 Created", True),
            (1, 1, "Gặp lỗi I/O khi gọi Finance", False),
            (1, 1, "Ghi FAILED và HTTP 503", False),
            (1, 0, "503 · Chưa có hóa đơn trong phép thử", True),
        ),
        (3, 8, 10, "Finance hoạt động, ID mới", "Finance dừng, không kết nối được"),
        ((0, 0, 10), (1, 0, 10), (2, 2, 5), (3, 3, 4)),
    ),
    "sequence_async_main_vp": (
        "Bất đồng bộ qua RabbitMQ · luồng chính", ("Dashboard", "Academic", "RabbitMQ", "Finance", "finance_db"),
        (
            (0, 1, "POST /api/academic/tuitions/async", False),
            (1, 1, "Ghi lần gửi và sent_at", False),
            (1, 2, "Publish persistent · tuition.create", False),
            (2, 2, "Định tuyến vào tuition.queue", False),
            (2, 1, "Publisher confirm", True),
            (1, 0, "Ghi QUEUED, trả 202", True),
            (2, 3, "Giao thông điệp · prefetch = 1", False),
            (3, 4, "Ghi hóa đơn và audit", False),
            (4, 3, "Commit thành công", True),
            (3, 2, "Manual ACK", True),
            (2, 2, "Restart broker, giữ tin đã lưu", False),
            (2, 3, "Finance chạy lại và nhận delivery", False),
            (3, 4, "Ghi hóa đơn và audit", False),
            (4, 3, "Commit thành công", True),
            (3, 2, "Manual ACK sau phục hồi", True),
        ),
        (6, 10, 14, "Finance đang hoạt động", "Finance dừng, RabbitMQ restart và Finance phục hồi"),
        ((0, 0, 5), (1, 0, 5), (2, 2, 14), (3, 6, 9), (3, 11, 14), (4, 7, 8), (4, 12, 13)),
    ),
    "sequence_async_exception_vp": (
        "Bất đồng bộ qua RabbitMQ · nhánh ngoại lệ", ("tuition.queue", "Finance", "finance_db", "tuition.dlx", "tuition.dlq"),
        (
            (0, 1, "Giao thông điệp", False),
            (1, 1, "Đọc JSON, kiểm tra ràng buộc", False),
            (1, 2, "Ghi REJECTED_DLQ", False),
            (2, 1, "Commit audit", True),
            (1, 0, "NACK · requeue=false", True),
            (0, 3, "Dead-letter routing key tuition.dlq", False),
            (3, 4, "Chuyển vào queue lỗi", False),
            (1, 2, "Tra cứu cùng request_id", False),
            (2, 1, "Hóa đơn gốc, khóa UNIQUE", True),
            (1, 2, "Ghi DUPLICATE_IGNORED", False),
            (2, 1, "Commit audit", True),
            (1, 0, "Manual ACK", True),
        ),
        (2, 7, 11, "Không hợp lệ: amount ≤ 0", "Hợp lệ nhưng trùng request_id"),
        ((0, 0, 6), (1, 0, 11), (2, 2, 3), (2, 7, 10), (3, 5, 6), (4, 6, 6)),
    ),
}


def read_benchmark():
    with (RESULTS / "benchmark_summary.csv").open(encoding="utf-8", newline="") as file:
        summary = {(r["Experiment"], r["Mode"]): r for r in csv.DictReader(file)}
    with (RESULTS / "benchmark_details.csv").open(encoding="utf-8", newline="") as file:
        details = defaultdict(list)
        for row in csv.DictReader(file):
            details[row["experiment"], row["mode"]].append(row)
    return summary, details


def duration(start, stop):
    return (datetime.fromisoformat(stop.replace("Z", "+00:00")) -
            datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds()


def benchmark_stats(summary, details):
    result = {}
    for key, rows in details.items():
        response = sorted(float(r["academic_response_ms"]) for r in rows)
        invoices = [r for r in rows if r["finance_processed"].lower() == "true"]
        n = len(response)
        processing_rate = len(invoices) / duration(
            min(r["sent_at"] for r in rows), max(r["processed_at"] for r in invoices)
        ) if invoices else None
        dispatch_rate = n / duration(min(r["sent_at"] for r in rows), max(r["response_at"] for r in rows))
        result[key] = {
            "total": n, "invoices": len(invoices), "min": response[0], "mean": mean(response),
            "median": median(response), "p95": response[ceil(.95 * n) - 1],
            "p99": response[ceil(.99 * n) - 1], "max": response[-1],
            "dispatch": dispatch_rate, "throughput": processing_rate,
            "queue": mean(float(r["queue_wait_ms"]) for r in invoices) if invoices else None,
            "end": mean(float(r["end_to_end_ms"]) for r in invoices) if invoices else None,
        }
        saved = summary[key]
        assert n == int(saved["Total Requests"])
        assert float(saved["Success Rate %"]) == 100 * sum(r["dispatch_success"].lower() == "true" for r in rows) / n
        assert float(saved["Data Loss %"]) == 100 * (n - len(invoices)) / n
        for actual, expected in (("mean", "Avg Academic Response ms"), ("p95", "P95 Academic Response ms"),
                                 ("max", "Max Academic Response ms"), ("queue", "Avg Queue Wait ms"),
                                 ("end", "Avg End-to-End ms")):
            value = result[key][actual]
            assert saved[expected] == (f"{value:.2f}" if value is not None else "")
    return result


def sheet(title, subtitle, size=(11.2, 6.5)):
    fig = plt.figure(figsize=size, facecolor="white")
    fig.text(.055, .956, title, fontsize=21, weight="bold", va="top")
    fig.text(.055, .9, subtitle, fontsize=10.5, color=MUTED, va="top")
    return fig


def save(fig, name, source):
    fig.savefig(OUT / f"{name}.png", dpi=300, metadata={"Source": source})
    plt.close(fig)


def base_canvas(fig, ymax=100):
    ax = fig.add_axes([.045, .04, .91, .80])
    ax.set(xlim=(0, 100), ylim=(ymax, 0))
    ax.axis("off")
    return ax


def box(ax, x, y, w, h, text, *, face=LIGHT, edge=EDGE, size=11, bold=True):
    ax.add_patch(Rectangle((x, y), w, h, linewidth=1, edgecolor=edge, facecolor=face, zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
            weight="bold" if bold else "normal", linespacing=1.45, zorder=3)


def arrow(ax, a, b, dashed=False):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->" if dashed else "-|>", mutation_scale=12,
                                linestyle=(0, (4, 3)) if dashed else "-", lw=1,
                                color=INK, shrinkA=0, shrinkB=0, zorder=4))


def sequence(name, title, actors, steps, frame, activations):
    first, other, last, condition, alternative = frame
    height = len(steps) + 4.4
    fig = sheet(title, "Sơ đồ tuần tự UML · triển khai Chủ đề 06", (12.5, 5.9 + len(steps) * .19))
    ax = base_canvas(fig, height)
    xs = [9 + j * 82 / (len(actors) - 1) for j in range(len(actors))]
    y = [3.0 + j + .6 * ((j >= first) + (j >= other)) for j in range(len(steps))]
    for x, actor in zip(xs, actors):
        ax.plot((x, x), (1.45, height - .2), linestyle=(0, (4, 3)), color="#8191A0", lw=.75)
        box(ax, x - 7.5, .05, 15, 1.37, actor, face=BLUE, size=10.5)
    top, bottom = y[first] - 1.12, y[last] + .49
    ax.add_patch(Rectangle((.35, top), 99.2, bottom - top, fill=False, edgecolor=EDGE, lw=.95))
    ax.add_patch(Polygon(((.35, top), (6, top), (6, top + .18), (4.85, top + .42),
                          (.35, top + .42)), closed=True, fc=LIGHT, ec=EDGE, lw=.75))
    ax.text(1.27, top + .23, "alt", va="center", fontsize=8.5, weight="bold")
    ax.text(10.3, top + .26, f"[{condition}]", va="center", fontsize=9, color=EDGE,
            bbox={"fc": "white", "ec": "none", "pad": 2}, zorder=5)
    divider = y[other] - 1.12
    ax.plot((.35, 99.55), (divider, divider), color=EDGE, ls=(0, (4, 3)), lw=.65)
    ax.text(10.3, divider + .26, f"else [{alternative}]", va="center", fontsize=9,
            color=EDGE, bbox={"fc": "white", "ec": "none", "pad": 1}, zorder=5)
    for actor, begin, end in activations:
        ax.add_patch(Rectangle((xs[actor] - .45, y[begin] - .19), .9, y[end] - y[begin] + .47,
                               fc=BLUE, ec=EDGE, lw=.65, zorder=3))
    for i, (a, b, label, is_reply) in enumerate(steps):
        x, end, line_y = xs[a], xs[b], y[i]
        if a == b:
            ax.plot((x + .45, x + 3.4, x + 3.4), (line_y, line_y, line_y + .34),
                    color=INK, lw=1, zorder=4)
            arrow(ax, (x + 3.4, line_y + .34), (x + .45, line_y + .34))
            ax.text(x + 1, line_y - .13, f"{i + 1}: {label}", ha="left", va="bottom",
                    fontsize=9, bbox={"fc": "white", "ec": "none", "pad": .7}, zorder=5)
        else:
            offset = .5 if end > x else -.5
            arrow(ax, (x + offset, line_y), (end - offset, line_y), is_reply)
            ax.text((x + end) / 2, line_y - .13, f"{i + 1}: {label}", ha="center", va="bottom",
                    fontsize=9, bbox={"fc": "white", "ec": "none", "pad": .7}, zorder=5)
    save(fig, name, "AcademicController, TuitionProducer, FinanceController, TuitionConsumer, TuitionService")


def architecture():
    fig = sheet("Kiến trúc tích hợp Academic – Finance", "Hai luồng xử lý dùng cùng hợp đồng nghiệp vụ")
    ax = base_canvas(fig)
    box(ax, 2, 10, 22, 13, "Mini Dashboard\nPostman")
    box(ax, 31, 10, 29, 13, "academic-service:8081")
    box(ax, 71, 10, 26, 13, "academic_db", face="#E7F6EF")
    arrow(ax, (24, 16.5), (31, 16.5))
    arrow(ax, (60, 16.5), (71, 16.5))
    box(ax, 31, 35, 29, 16, "tuition.exchange → tuition.queue\nDirect, durable · tuition.create\nThông điệp persistent", size=9.5)
    box(ax, 3, 37, 19, 12, "Sync · REST", face="white")
    arrow(ax, (45.5, 23), (45.5, 35))
    ax.text(47, 30, "Async · AMQP", fontsize=10)
    ax.plot([31, 28, 28, 12.5, 12.5], [21, 21, 30, 30, 37], color=INK, lw=1)
    arrow(ax, (12.5, 36), (12.5, 37))
    box(ax, 31, 72, 29, 13, "finance-service:8082")
    box(ax, 71, 72, 26, 13, "finance_db", face="#E7F6EF")
    ax.plot([12.5, 12.5, 30], [49, 78.5, 78.5], color=INK, lw=1)
    arrow(ax, (30, 78.5), (31, 78.5))
    arrow(ax, (45.5, 51), (45.5, 72))
    arrow(ax, (39.5, 72), (39.5, 51), True)
    ax.text(47, 60, "Giao tin", fontsize=9)
    ax.text(37.6, 65, "ACK sau commit", fontsize=9, ha="right")
    arrow(ax, (60, 78.5), (71, 78.5))
    box(ax, 71, 37, 26, 12, "tuition.dlx → tuition.dlq", face="#FFF7E8", size=10)
    arrow(ax, (60, 43), (71, 43))
    ax.text(65.5, 39.5, "NACK", ha="center", fontsize=9)
    ax.text(65.5, 47.5, "requeue=false", ha="center", fontsize=7.5)
    save(fig, "diagram_architecture", "docker-compose.yml; RabbitConfig.java; AcademicController.java")


def deployment():
    fig = sheet("Triển khai bằng Docker Compose", "Cổng máy chủ chỉ lắng nghe trên 127.0.0.1")
    ax = base_canvas(fig)
    box(ax, 12, 2, 76, 14, "Máy chủ · Dashboard, Postman, RabbitMQ Management và MySQL client")
    ax.add_patch(Rectangle((3, 21), 94, 59, ec=EDGE, fc="none", linestyle=(0, (4, 3)), lw=1))
    ax.text(50, 59, "Mạng bridge mặc định của dự án Compose", weight="bold", fontsize=10, ha="center")
    nodes = [(6, "academic-service\n8081 → 8081"), (30, "finance-service\n8082 → 8082"),
             (54, "rabbitmq\n5672 → 5672\n15672 → 15672"), (78, "mysql\n3307 → 3306")]
    for x, label in nodes:
        box(ax, x, 34, 17, 19, label, size=9)
        arrow(ax, (x + 8.5, 16), (x + 8.5, 34))
    ax.text(50, 65, "Academic → Finance: HTTP 8082    ·    Hai ứng dụng → RabbitMQ: AMQP 5672",
            ha="center", fontsize=10)
    ax.text(50, 73, "Hai ứng dụng → mysql:3306    ·    depends_on: service_healthy cho MySQL và RabbitMQ",
            ha="center", fontsize=9.5)
    for x, label in ((54, "rabbitmq_data"), (78, "mysql_data")):
        box(ax, x, 86, 17, 10, label, face="#E7F6EF", size=9)
        arrow(ax, (x + 8.5, 80), (x + 8.5, 86))
    save(fig, "diagram_deployment_docker", "docker-compose.yml")


def erd():
    fig = sheet("Hai schema dữ liệu độc lập", "Liên hệ logic qua request_id và academic_attempt_id")
    ax = base_canvas(fig)
    groups = (
        (2, 10, 30, 42, "academic_db.tuition_requests",
         ("PK · id", "IX · request_id (không UNIQUE)", "sent_at · response_at", "academic_response_ms")),
        (37, 10, 30, 42, "finance_db.tuition_invoices",
         ("PK · id", "UQ · request_id", "sent_at · received_at · processed_at", "queue_wait_ms · end_to_end_ms")),
        (71, 10, 27, 42, "finance_db.message_audit_logs",
         ("PK · id", "request_id · academic_attempt_id", "event_type · detail", "created_at")),
    )
    for x, y, w, h, title, fields in groups:
        box(ax, x, y, w, h, "", face="white")
        box(ax, x, y, w, 11, title, size=9)
        for i, label in enumerate(fields):
            ax.text(x + 1.4, y + 16.7 + 6 * i, label, fontsize=8.6, va="center")
    for x, end, level, label in ((17, 52, 64, "request_id → hóa đơn"), (17, 84, 79, "id → academic_attempt_id")):
        ax.plot([x, x, end], [52, level, level], color=EDGE, ls=(0, (4, 3)), lw=1)
        arrow(ax, (end, level), (end, 52), True)
        ax.text((x + end) / 2, level - 2.7, label, ha="center", fontsize=10)
    ax.text(50, 92, "Nét đứt biểu thị quan hệ đối chiếu ở ứng dụng.", ha="center", fontsize=10, color=MUTED)
    save(fig, "diagram_database_erd", "academic-service/schema.sql; finance-service/schema.sql")

def localized(value, digits=2):
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def bars(fig, rect, heading, groups, limit, unit, ticks):
    ax = fig.add_axes(rect)
    ax.set_title(heading, loc="left", fontsize=12, weight="bold", pad=11)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#DFE8F0", lw=.75)
    ax.set_ylim(0, limit)
    ax.set_yticks(ticks)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: localized(x, 0) + unit))
    ax.set_xticks(range(len(groups)), [group[0] for group in groups], fontsize=9)
    ax.tick_params(length=0, pad=7)
    for j, ink in enumerate(SERIES):
        places = [i + (-.16, .16)[j] for i in range(len(groups))]
        values = [group[1][j] for group in groups]
        ax.bar(places, values, width=.27, color=ink, label=("Sync · REST", "Async · RabbitMQ")[j])
        for x, value in zip(places, values):
            if value == 0:
                ax.plot((x - .13, x + .13), (0, 0), color=ink, lw=2, clip_on=False)
            ax.annotate(localized(value, 0 if unit == "%" else 2) + unit, (x, value),
                        xytext=(0, 5), textcoords="offset points", ha="center",
                        fontsize=9, color=ink, weight="bold")
    return ax


def charts(summary, details, stats):
    load = [stats["Load", mode] for mode in ("SYNC", "ASYNC")]
    fig = sheet("Độ trễ phản hồi và thời gian đầu cuối", "50 yêu cầu mỗi chế độ · tối đa 20 worker · Finance delay 300 ms")
    lead = bars(fig, [.1, .19, .50, .56], "Phản hồi tại Academic (ms)",
                [(label, [r[key] for r in load]) for label, key in
                 (("Trung bình", "mean"), ("P95", "p95"), ("Lớn nhất", "max"))],
                1180, "", [0, 250, 500, 750, 1000])
    bars(fig, [.70, .19, .23, .56], "Đầu cuối (ms)", [("Trung bình", [r["end"] for r in load])],
         8400, "", [0, 2000, 4000, 6000, 8000])
    fig.legend(*lead.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(.052, .867), ncol=2, frameon=False)
    fig.text(.055, .052, "Nguồn · benchmark/results/benchmark_summary.csv, phép thử Load. Hai ô dùng thang riêng.",
             fontsize=9, color=MUTED)
    save(fig, "chart_response_latency", "benchmark/results/benchmark_summary.csv")

    outage = [summary["Outage", mode] for mode in ("SYNC", "ASYNC")]
    fig = sheet("Kết quả khi Finance gián đoạn", "5 yêu cầu mỗi chế độ · RabbitMQ restart trong khi Finance vẫn dừng")
    lead = bars(fig, [.12, .19, .81, .56], "Tỷ lệ quan sát (%)", [
        ("Gửi thành công", [float(r["Success Rate %"]) for r in outage]),
        ("Thiếu hóa đơn", [float(r["Data Loss %"]) for r in outage]),
    ], 118, "%", [0, 25, 50, 75, 100])
    fig.legend(*lead.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(.052, .867), ncol=2, frameon=False)
    fig.text(.055, .052, "Nguồn · benchmark_summary.csv, phép thử Outage. Thiếu hóa đơn tính ở cuối cửa sổ quan sát.",
             fontsize=9, color=MUTED)
    save(fig, "chart_fault_tolerance", "benchmark/results/benchmark_summary.csv")

    fig = sheet("Thời điểm phản hồi và xử lý của 100 yêu cầu",
                "Hai lượt riêng, mỗi lượt 50 yêu cầu xếp theo thời điểm gửi · chung thang thời gian")
    end_limit = ceil(max(duration(min(r["sent_at"] for r in details["Load", mode]),
                                  max(r["processed_at"] for r in details["Load", mode]))
                         for mode in ("SYNC", "ASYNC")) / 2) * 2
    for i, mode in enumerate(("SYNC", "ASYNC")):
        ax = fig.add_axes([.105 + .46*i, .20, .36, .54])
        rows = sorted(details["Load", mode], key=lambda r: (r["sent_at"], r["request_id"]))
        first = rows[0]["sent_at"]
        for key, label, color, symbol in (
            ("response_at", "Academic phản hồi", "#2852AE", "o"),
            ("received_at", "Finance nhận", "#D47820", "^"),
            ("processed_at", "Finance xử lý", "#087F70", "s"),
        ):
            ax.scatter(range(1, 51), [duration(first, r[key]) for r in rows], s=17,
                       c=color, marker=symbol, label=label, alpha=.9, linewidths=0)
        ax.set_title(("Sync · REST", "Async · RabbitMQ")[i], loc="left", fontsize=13, weight="bold", pad=10)
        ax.set(xlim=(0, 51), ylim=(0, end_limit), xlabel="Thứ tự theo sent_at",
               xticks=(1, 10, 20, 30, 40, 50))
        if i == 0:
            ax.set_ylabel("Giây từ yêu cầu đầu tiên")
            legend = ax.get_legend_handles_labels()
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#DFE8F0")
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.legend(*legend, loc="upper left", bbox_to_anchor=(.052, .867), ncol=3, frameon=False)
    fig.text(.055, .052, "Nguồn · benchmark_details.csv, phép thử Load. Dấu chồng nhau khi các mốc gần trùng.",
             fontsize=9, color=MUTED)
    save(fig, "chart_latency_breakdown", "benchmark/results/benchmark_details.csv")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary, details = read_benchmark()
    stats = benchmark_stats(summary, details)
    for name, parameters in SEQUENCES.items():
        sequence(name, *parameters)
    architecture()
    deployment()
    erd()
    charts(summary, details, stats)
    for key, values in stats.items():
        print(key, values)


if __name__ == "__main__":
    main()
