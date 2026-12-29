import math
import textwrap
import matplotlib.patches as patches
import numpy as np

def fit_text_in_box(
    ax,
    x,
    y,
    text,
    max_width_mm,
    base_fontsize=8.0,
    min_fontsize=4.5,
    max_lines=3,
    ha="left",
    va="center",
    fontweight="normal",
    style="normal",
):
  if not text:
    return
  clean_text = " ".join(str(text).split())
  safe_w = max(2.0, float(max_width_mm) - 1.2)

  for fs in np.arange(base_fontsize, min_fontsize - 0.1, -0.5):
    char_w_mm = fs * 0.235
    max_chars = max(4, int(safe_w / char_w_mm))
    if max_lines == 1:
      if len(clean_text) <= max_chars:
        ax.text(
            x, y, clean_text, ha=ha, va=va,
            fontsize=float(fs), fontweight=fontweight, style=style,
        )
        return
    else:
      wrapped = textwrap.wrap(
          clean_text, width=max_chars, break_long_words=True, break_on_hyphens=True
      )
      if len(wrapped) <= max_lines:
        ax.text(
            x, y, "\n".join(wrapped), ha=ha, va=va,
            fontsize=float(fs), fontweight=fontweight, style=style, linespacing=1.08,
        )
        return

  char_w_mm = min_fontsize * 0.235
  max_chars = max(4, int(safe_w / char_w_mm))
  if max_lines == 1:
    final_str = textwrap.shorten(clean_text, width=max_chars, placeholder="..")
  else:
    wrapped = textwrap.wrap(
        clean_text, width=max_chars, break_long_words=True, break_on_hyphens=True
    )
    if len(wrapped) > max_lines:
      wrapped = wrapped[:max_lines]
      wrapped[-1] = wrapped[-1][: max(1, max_chars - 2)] + ".."
    final_str = "\n".join(wrapped)
  ax.text(
      x, y, final_str, ha=ha, va=va,
      fontsize=float(min_fontsize), fontweight=fontweight, style=style, linespacing=1.08,
  )


def draw_skeleton_and_lengths(ax, nodes, segments, cable_mark, mode="skeleton"):
  """
  Рисует векторную схему трассы:
  mode='skeleton' -> ВОЛС-ПТ-3 (Скелетная схема)
  mode='lengths_pt' -> ВОЛС-ПТ-4 (Строительные длины и муфты)
  mode='lengths_pte' -> ВОЛС-ПТЭ-4 (Строительные длины на магистрали)
  """
  if not nodes:
    nodes = ["Узел А (Опора / Коммутатор)", "Узел Б (Кросс клиента)"]
  if not segments:
    segments = [{"length_m": 170, "opt_length_m": 172, "drum": "1"}]

  n_count = len(nodes)
  x_start, x_end = 45.0, 252.0
  xs = np.linspace(x_start, x_end, max(2, n_count))
  y_line = 125.0

  for i in range(len(xs) - 1):
    x1, x2 = float(xs[i]), float(xs[i + 1])
    ax.plot([x1 + 5, x2 - 5], [y_line, y_line], color="black", linewidth=1.3)
    seg = segments[i] if i < len(segments) else segments[-1]
    phys_l = seg.get("length_m", 170)
    opt_l = seg.get("opt_length_m", phys_l)
    mid_x = (x1 + x2) / 2.0

    if mode == "skeleton":
      ax.text(mid_x, y_line + 3.5, cable_mark, ha="center", va="bottom", fontsize=8.5, style="italic")
      ax.plot([x1 + 5, x1 + 5], [y_line + 14, y_line + 19], color="black", linewidth=0.9)
      ax.plot([x2 - 5, x2 - 5], [y_line + 14, y_line + 19], color="black", linewidth=0.9)
      ax.annotate("", xy=(x2 - 5, y_line + 16.5), xytext=(x1 + 5, y_line + 16.5),
                  arrowprops=dict(arrowstyle="<->", lw=0.9, color="black"))
      ax.text(mid_x, y_line + 18, f"L каб={phys_l} м", ha="center", va="bottom", fontsize=8.5, style="italic")

      ax.plot([x1 + 5, x1 + 5], [y_line - 12, y_line - 17], color="black", linewidth=0.9)
      ax.plot([x2 - 5, x2 - 5], [y_line - 12, y_line - 17], color="black", linewidth=0.9)
      ax.annotate("", xy=(x2 - 5, y_line - 14.5), xytext=(x1 + 5, y_line - 14.5),
                  arrowprops=dict(arrowstyle="<->", lw=0.9, color="black"))
      ax.text(mid_x, y_line - 13.5, f"L опт={opt_l} м", ha="center", va="bottom", fontsize=8.5, style="italic")
    else:
      lbl = f"строит. длина {i + 1}" if mode == "lengths_pte" else f"{phys_l}"
      ax.text(mid_x, y_line + 3.5, f"{phys_l}", ha="center", va="bottom", fontsize=8.5, style="italic")
      ax.plot([x1 + 5, x1 + 5], [y_line + 14, y_line + 19], color="black", linewidth=0.9)
      ax.plot([x2 - 5, x2 - 5], [y_line + 14, y_line + 19], color="black", linewidth=0.9)
      ax.annotate("", xy=(x2 - 5, y_line + 16.5), xytext=(x1 + 5, y_line + 16.5),
                  arrowprops=dict(arrowstyle="<->", lw=0.9, color="black"))
      ax.text(mid_x, y_line + 18, lbl, ha="center", va="bottom", fontsize=8.5, style="italic")

  for idx, x in enumerate(xs):
    node_name = nodes[idx] if idx < len(nodes) else f"Точка {idx + 1}"
    if idx == 0:
      ax.add_patch(patches.Circle((x, y_line), 3.5, fill=False, edgecolor="black", linewidth=1.1))
      ax.add_patch(patches.Circle((x, y_line), 1.6, fill=True, facecolor="black"))
      fit_text_in_box(ax, x, y_line + 9.5, node_name, max_width_mm=55, base_fontsize=8.0, max_lines=3, ha="center")
    elif idx == len(xs) - 1:
      ax.add_patch(patches.Rectangle((x - 5, y_line - 2.5), 14, 5, fill=False, edgecolor="black", linewidth=1.1))
      fit_text_in_box(ax, x + 2, y_line + 9.5, node_name, max_width_mm=60, base_fontsize=8.0, max_lines=3, ha="center")
    else:
      ax.add_patch(patches.Rectangle((x - 4, y_line - 2.5), 8, 5, fill=True, facecolor="#dddddd", edgecolor="black", linewidth=1.1))
      fit_text_in_box(ax, x, y_line + 9.5, node_name, max_width_mm=50, base_fontsize=8.0, max_lines=3, ha="center")


FIBER_COLOR_HEX = {
    "синий": "#1d4ed8",
    "оранжевый": "#f97316",
    "зеленый": "#16a34a",
    "зелёный": "#16a34a",
    "коричневый": "#78350f",
    "серый": "#6b7280",
    "белый": "#f8fafc",
    "красный": "#dc2626",
    "черный": "#111827",
    "чёрный": "#111827",
    "желтый": "#eab308",
    "жёлтый": "#eab308",
    "фиолетовый": "#7e22ce",
    "розовый": "#ec4899",
    "бирюзовый": "#06b6d4",
    "натурал": "#e2e8f0",
    "натуральный": "#e2e8f0",
}

def resolve_fiber_hex(color_name: str) -> str:
  c = str(color_name or "").strip().lower()
  for k, hex_val in FIBER_COLOR_HEX.items():
    if k in c:
      return hex_val
  return "#475569"

def _draw_colored_fiber_line(ax, x1, x2, y, hex_color, lw=1.9):
  ax.plot([x1, x2], [y, y], color="#1e293b", linewidth=lw + 0.7, solid_capstyle="butt", zorder=3)
  ax.plot([x1, x2], [y, y], color=hex_color, linewidth=lw, solid_capstyle="butt", zorder=4)
def draw_fiber_distribution(ax, nodes, fibers, cable_mark, cross_cfg=None):
  """Форма ВОЛС-ПТ-6: Цветная схема разварки начальной разветвительной муфты и конечного кросса."""
  cross_cfg = cross_cfg or {}
  start_node = nodes[0] if nodes else "Разветвительная муфта МТОК (Начало трассы)"
  end_node = nodes[-1] if len(nodes) > 1 else f"Оптический кросс {cross_cfg.get('name', 'КРС-16/8')}"

  # Проверяем, является ли начальный узел разветвительной муфтой
  is_start_closure = any(k in start_node.lower() for k in ("муфт", "мток", "мог", "разветв", "оз"))

  # Левый блок: Начальная разветвительная муфта (или Узел А)
  fit_text_in_box(ax, 54, 175, start_node, max_width_mm=78, base_fontsize=8.5, max_lines=2, ha="center", fontweight="bold")
  ax.add_patch(patches.FancyBboxPatch(
      (14, 40), 80, 127, boxstyle="round,pad=1.5", fill=True,
      facecolor="#eff6ff" if is_start_closure else "#f8fafc",
      edgecolor="#1d4ed8" if is_start_closure else "#334155", linewidth=1.1, linestyle="--"
  ))
  if is_start_closure:
    ax.text(54, 163, "Сплайс-кассета разветвительной муфты (КДЗС)", ha="center", va="top", fontsize=6.2, color="#1e40af", style="italic")

  # Центральный блок: Кабель трассы от муфты до кросса
  ax.add_patch(patches.Rectangle((112, 88), 58, 34, fill=True, facecolor="#1e293b", edgecolor="black", linewidth=1.1, zorder=5))
  ax.text(141, 105, cable_mark, ha="center", va="center", fontsize=8.0, color="white", fontweight="bold", style="italic", zorder=6)
  ax.plot([94, 112], [105, 105], color="#0f172a", linewidth=2.4)
  ax.plot([170, 190], [105, 105], color="#0f172a", linewidth=2.4)

  # Правый блок: Конечный оптический кросс
  cross_title = f"{end_node} ({cross_cfg.get('port_type', 'SC/APC')})"
  fit_text_in_box(ax, 237, 175, cross_title, max_width_mm=92, base_fontsize=8.5, max_lines=2, ha="center", fontweight="bold")
  ax.add_patch(patches.FancyBboxPatch(
      (190, 40), 94, 127, boxstyle="round,pad=1.5", fill=True,
      facecolor="#f0fdf4", edgecolor="#15803d", linewidth=1.1, linestyle="--"
  ))
  ax.text(237, 163, "Сплайс-кассета кросса  |  Пигтейлы  |  Розетки", ha="center", va="top", fontsize=6.2, color="#166534", style="italic")

  show_fibers = fibers[:24]
  n_fib = max(1, len(show_fibers))
  y_top = 154.0
  step_y = min(4.6, 108.0 / n_fib)
  port_type = cross_cfg.get("port_type", "SC/APC")

  for idx, fib in enumerate(show_fibers):
    fy = y_top - idx * step_y
    num_str = str(fib.get("num", idx + 1))
    mod_col = fib.get("module_color", "синий")
    fib_col = fib.get("fiber_color", "синий")
    port_b = str(fib.get("port_b", num_str))
    note = str(fib.get("note", ""))

    mod_hex = resolve_fiber_hex(mod_col)
    fib_hex = resolve_fiber_hex(fib_col)

    # 1. ЛЕВАЯ ЧАСТЬ: Начальная разветвительная муфта
    # Ввод магистрального модуля и волокна
    ax.add_patch(patches.Rectangle((17, fy - 1.4), 8, 2.8, fill=True, facecolor=mod_hex, edgecolor="black", linewidth=0.5))
    _draw_colored_fiber_line(ax, 25, 90, fy, fib_hex, lw=1.8)

    if is_start_closure:
      if "транзит" in note.lower():
        # Транзитная укладка без разрыва
        ax.add_patch(patches.Circle((54, fy), 1.3, fill=False, edgecolor="#1d4ed8", linewidth=0.9, zorder=6))
      else:
        # Гильза КДЗС в начальной муфте
        ax.add_patch(patches.Rectangle((50.5, fy - 1.1), 7.0, 2.2, fill=True, facecolor="#fde047", edgecolor="black", linewidth=0.6, zorder=6))
      # Если волокно уходит в другой отвод (не в этот кросс)
      if "отвод" in note.lower():
        ax.annotate("", xy=(91, fy - 1.8), xytext=(58, fy), arrowprops=dict(arrowstyle="->", lw=0.8, color="#dc2626"))
    ax.text(37, fy + 0.6, f"ОВ {num_str}", ha="center", va="bottom", fontsize=5.5, fontweight="bold")
    ax.text(74, fy + 0.6, fib_col[:7], ha="center", va="bottom", fontsize=5.3)

    # 2. ПРАВАЯ ЧАСТЬ: Конечный оптический кросс
    is_other_branch = "отвод" in note.lower() and "кросс" not in note.lower()
    if is_other_branch:
      # Волокно ушло в отвод в начальной муфте — в конечный кросс не заходит
      ax.text(237, fy, f"← Ушло в отвод в нач. муфте ({note[:22]})", ha="center", va="center", fontsize=5.4, color="#64748b", style="italic")
    else:
      # Ввод кабеля -> Гильза КДЗС -> Цветной пигтейл -> Розетка
      _draw_colored_fiber_line(ax, 194, 254, fy, fib_hex, lw=1.8)
      ax.add_patch(patches.Rectangle((218, fy - 1.1), 7.0, 2.2, fill=True, facecolor="#e2e8f0", edgecolor="black", linewidth=0.6, zorder=6))
      ax.text(206, fy + 0.6, f"ОВ {num_str} ({fib_col[:5]})", ha="center", va="bottom", fontsize=5.3)
      ax.text(239, fy + 0.6, "пигтейл", ha="center", va="bottom", fontsize=5.0, color="#475569", style="italic")

      is_active = "резерв" not in note.lower()
      adapter_col = "#22c55e" if ("apc" in port_type.lower() and is_active) else ("#3b82f6" if is_active else "#cbd5e1")
      ax.add_patch(patches.Rectangle((254, fy - 1.5), 11, 3.0, fill=True, facecolor=adapter_col, edgecolor="black", linewidth=0.6, zorder=5))
      ax.text(259.5, fy, f"P{port_b}", ha="center", va="center", fontsize=5.2, color="white" if is_active else "black", fontweight="bold", zorder=6)
      ax.text(267, fy, note[:12], ha="left", va="center", fontsize=5.1, color="#334155")

  # Легенда внизу листа
  ax.add_patch(patches.Rectangle((14, 27), 6, 2.5, fill=True, facecolor="#fde047", edgecolor="black", linewidth=0.6))
  ax.text(22, 28.2, "— Гильза КДЗС (разварка в нач. муфте)", ha="left", va="center", fontsize=7.0)

  ax.add_patch(patches.Rectangle((98, 27), 6, 2.5, fill=True, facecolor="#e2e8f0", edgecolor="black", linewidth=0.6))
  ax.text(106, 28.2, "— Гильза КДЗС (сварка пигтейла в кроссе)", ha="left", va="center", fontsize=7.0)

  ax.add_patch(patches.Rectangle((190, 27), 6, 2.5, fill=True, facecolor="#22c55e", edgecolor="black", linewidth=0.6))
  ax.text(198, 28.2, f"— Активный порт кросса ({port_type})", ha="left", va="center", fontsize=7.0)


def draw_splice_closure_detail(ax, closure_name: str, trunk_cable: str, fibers: list, cross_name: str = "Кросс Б"):
  """Форма ВОЛС-ПТ-6А: Детальная цветная схема разварки разветвительной муфты (МТОК / МОГ)."""
  fit_text_in_box(
      ax, 148.5, 194,
      f"Схема разварки волокон в разветвительной муфте: {closure_name}",
      max_width_mm=210, base_fontsize=9.5, min_fontsize=7.0, max_lines=2,
      ha="center", fontweight="bold", style="italic",
  )

  # Корпус муфты и сплайс-кассета
  ax.add_patch(patches.FancyBboxPatch((98, 22), 96, 160, boxstyle="round,pad=2", fill=True, facecolor="#f1f5f9", edgecolor="#0f172a", linewidth=1.3))
  ax.text(146, 179, "Сплайс-кассета №1 (КДЗС 45/60 мм)", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#1e3a8a")

  # Ввод магистрального кабеля слева
  ax.add_patch(patches.Rectangle((12, 88), 42, 26, fill=True, facecolor="#1e293b", edgecolor="black", linewidth=1.1))
  ax.text(33, 101, f"Ввод (Магистраль):\n{trunk_cable}", ha="center", va="center", fontsize=6.5, color="white", fontweight="bold")

  show_fibers = fibers[:24]
  n_fib = max(1, len(show_fibers))
  y_top = 166.0
  # Динамический шаг: для 8 ОВ будет ~14 мм между строками, для 24 ОВ — ~5.8 мм
  step_y = min(14.0, 136.0 / n_fib)

  # Группируем волокна по исходящим отводам, сохраняя порядок следования
  branch_spans = []
  for idx, fib in enumerate(show_fibers):
    note = str(fib.get("note", "")).strip()
    b_lbl = note.split(":", 1)[0].strip() if ":" in note else f"Направление 1: {cross_name}"
    if branch_spans and branch_spans[-1][0] == b_lbl:
      branch_spans[-1][2] = idx
    else:
      branch_spans.append([b_lbl, idx, idx])

  # Рисуем блоки отводов справа строго напротив своих волокон
  for b_i, (b_name, i_start, i_end) in enumerate(branch_spans):
    by_max = y_top - i_start * step_y + min(5.5, step_y * 0.45)
    by_min = y_top - i_end * step_y - min(4.5, step_y * 0.40)
    bh = max(8.0, by_max - by_min)
    bg = "#ecfdf5" if b_i % 2 == 0 else "#eff6ff"
    ec = "#047857" if b_i % 2 == 0 else "#1d4ed8"
    ax.add_patch(patches.FancyBboxPatch((228, by_min), 56, bh, boxstyle="round,pad=0.8", fill=True, facecolor=bg, edgecolor=ec, linewidth=1.0))
    fit_text_in_box(ax, 256, by_max - 2.2, b_name, max_width_mm=53, base_fontsize=6.8, min_fontsize=5.0, max_lines=1, ha="center", fontweight="bold")

  for idx, fib in enumerate(show_fibers):
    fy = y_top - idx * step_y
    num_str = str(fib.get("num", idx + 1))
    mod_col = fib.get("module_color", "синий")
    fib_col = fib.get("fiber_color", "синий")
    port_b = str(fib.get("port_b", num_str))
    note = str(fib.get("note", ""))
    status_short = note.split(":", 1)[1].strip() if ":" in note else note

    mod_hex = resolve_fiber_hex(mod_col)
    fib_hex = resolve_fiber_hex(fib_col)

    # Модуль и входящее волокно слева
    ax.add_patch(patches.Rectangle((56, fy - 1.5), 10, 3.0, fill=True, facecolor=mod_hex, edgecolor="black", linewidth=0.5))
    _draw_colored_fiber_line(ax, 66, 139, fy, fib_hex, lw=1.9)
    ax.text(82, fy + 1.0, f"М:{mod_col[:4]}. / ОВ {num_str} ({fib_col})", ha="center", va="bottom", fontsize=5.3)

    # Гильза КДЗС (или транзитная петля) в центре кассеты
    if "транзит" in note.lower():
      ax.add_patch(patches.Circle((146, fy), 1.8, fill=False, edgecolor="#1d4ed8", linewidth=1.0, zorder=6))
      ax.text(146, fy + 2.2, "Транзит", ha="center", va="bottom", fontsize=4.8, color="#1d4ed8", fontweight="bold")
    else:
      ax.add_patch(patches.Rectangle((139, fy - 1.4), 14, 2.8, fill=True, facecolor="#fde047", edgecolor="black", linewidth=0.7, zorder=6))
      ax.text(146, fy, f"КДЗС-{num_str}", ha="center", va="center", fontsize=4.7, fontweight="bold", zorder=7)

    # Выходящее волокно в отвод справа
    _draw_colored_fiber_line(ax, 153, 226, fy, fib_hex, lw=1.9)
    ax.text(209, fy + 1.0, f"ОВ {num_str} -> П.{port_b}", ha="center", va="bottom", fontsize=5.3, fontweight="bold")
    ax.text(231, fy - 1.2, status_short[:20], ha="left", va="center", fontsize=5.2, color="#1e293b")

def draw_cross_facade(
    ax, cross_title, port_type, total_ports, used_ports, target_desc
):
  """Форма ВОЛС-ПТ-7 (лист 2): Схема расположения розеток на оптическом кроссе."""
  ax.text(
      105,
      245,
      "Схема расположения розеток на оптическом кроссе",
      ha="center",
      va="center",
      fontsize=12,
      fontweight="bold",
      style="italic",
  )
  ax.text(
      105,
      237,
      cross_title,
      ha="center",
      va="center",
      fontsize=10.5,
      style="italic",
  )
  ax.text(
      105,
      230,
      f"Тип разъемов {port_type}",
      ha="center",
      va="center",
      fontsize=10.5,
      style="italic",
  )

  bx, by, bw, bh = 35.0, 200.0, 140.0, 16.0
  ax.add_patch(
      patches.Rectangle(
          (bx, by), bw, bh, fill=False, edgecolor="black", linewidth=1.1
      )
  )

  cols = min(24, max(8, int(total_ports)))
  port_w = 3.2
  port_h = 4.6
  gap = min(2.2, (82.0 - cols * port_w) / max(1, cols))
  start_x = bx + 6.0
  py = by + (bh - port_h) / 2.0

  for p in range(1, cols + 1):
    px = start_x + (p - 1) * (port_w + gap)
    is_used = p in used_ports
    ax.add_patch(
        patches.Rectangle(
            (px, py),
            port_w,
            port_h,
            fill=is_used,
            facecolor="#00e600" if is_used else "white",
            edgecolor="black",
            linewidth=0.8,
        )
    )
    ax.text(
        px + port_w / 2.0,
        py + port_h + 1.5,
        str(p),
        ha="center",
        va="bottom",
        fontsize=6.5,
        style="italic",
    )

  label_x = start_x + cols * (port_w + gap) + 4.0
  if label_x + 12 < bx + bw:
    ax.add_patch(
        patches.Rectangle(
            (label_x, py),
            bx + bw - label_x - 6.0,
            port_h,
            fill=False,
            edgecolor="black",
            linewidth=0.8,
        )
    )

  if used_ports:
    p_min, p_max = min(used_ports), max(used_ports)
    p_str = (
        f"Порты {p_min}–{p_max}" if p_min != p_max else f"Порт {p_min}"
    )
    ax.text(
        bx,
        by - 15,
        f"{p_str} — {target_desc}",
        ha="left",
        va="center",
        fontsize=9.5,
        style="italic",
    )


def draw_rack_facade(ax, total_u, rack_items, rack_title="Телекоммуникационный шкаф 19\""):
  """Отрисовка фасада 19" стойки по юнитам (настраиваемый лист)."""
  ax.text(
      105,
      268,
      f"Схема размещения оборудования в стойке ({rack_title}, {total_u}U)",
      ha="center",
      va="center",
      fontsize=11.5,
      fontweight="bold",
      style="italic",
  )

  total_u = max(6, min(42, int(total_u)))
  rx, ry_top, rw = 48.0, 252.0, 92.0
  u_h_mm = min(8.5, 195.0 / total_u)
  rh = total_u * u_h_mm

  ax.add_patch(
      patches.Rectangle(
          (rx - 4, ry_top - rh - 4),
          rw + 8,
          rh + 8,
          fill=False,
          edgecolor="black",
          linewidth=1.4,
      )
  )
  ax.add_patch(
      patches.Rectangle(
          (rx, ry_top - rh),
          rw,
          rh,
          fill=False,
          edgecolor="black",
          linewidth=0.9,
      )
  )

  for u in range(1, total_u + 1):
    uy = ry_top - u * u_h_mm
    ax.plot(
        [rx, rx + rw],
        [uy, uy],
        color="#cccccc",
        linewidth=0.4,
        linestyle=":",
    )
    ax.text(
        rx - 6,
        uy + u_h_mm / 2.0,
        f"{u}U",
        ha="right",
        va="center",
        fontsize=6.5,
        color="#444444",
    )

  for item in rack_items:
    u_s = max(1, min(total_u, int(item.get("u_start", 1))))
    u_cnt = max(1, min(total_u - u_s + 1, int(item.get("u_height", 1))))
    name = item.get("name", "Оборудование")
    hl = bool(item.get("highlight", False))

    by = ry_top - (u_s + u_cnt - 1) * u_h_mm
    bh = u_cnt * u_h_mm
    ax.add_patch(
        patches.Rectangle(
            (rx, by),
            rw,
            bh,
            fill=True,
            facecolor="#d9f2d9" if hl else "#f2f2f2",
            edgecolor="#cc0000" if hl else "black",
            linewidth=1.2 if hl else 0.8,
        )
    )
    fit_text_in_box(
        ax,
        rx + rw / 2.0,
        by + bh / 2.0,
        name,
        max_width_mm=rw - 4,
        base_fontsize=7.5,
        min_fontsize=5.5,
        max_lines=2,
        ha="center",
        fontweight="bold" if hl else "normal",
    )


def draw_sks_patch_panels_facade(
    ax, total_ports: int, ports_per_panel: int, used_ports_set: set, cat_label: str = "Cat.5e"
):
  """Отрисовка фасада медных патч-панелей RJ-45 (по 24/48 портов, для СКС)."""
  ax.text(
      105,
      270,
      f"Схема расположения портов на коммутационных патч-панелях СКС ({cat_label})",
      ha="center",
      va="center",
      fontsize=11.0,
      fontweight="bold",
      style="italic",
  )

  total_ports = max(1, int(total_ports))
  ports_per_panel = 48 if int(ports_per_panel) >= 48 else 24
  panel_count = math.ceil(total_ports / ports_per_panel)

  y_top = 252.0
  panel_gap = 28.0 if ports_per_panel == 24 else 38.0

  for p_idx in range(panel_count):
    if y_top < 35.0:
      break
    p_num = p_idx + 1
    rows_in_panel = 2 if ports_per_panel == 48 else 1
    bh = 15.0 * rows_in_panel
    bx, bw = 18.0, 174.0
    by = y_top - bh

    ax.text(
        bx,
        y_top + 2.5,
        f"Патч-панель ПП-{p_num} ({ports_per_panel} портов RJ-45, {cat_label})",
        ha="left",
        va="bottom",
        fontsize=8.5,
        fontweight="bold",
        style="italic",
    )
    ax.add_patch(
        patches.Rectangle(
            (bx, by), bw, bh, fill=False, edgecolor="black", linewidth=1.1
        )
    )

    cols = 24
    pw, ph = 5.0, 5.2
    gap = (bw - 12.0 - cols * pw) / max(1, cols - 1)
    start_x = bx + 6.0

    for r in range(rows_in_panel):
      py = y_top - 9.5 - r * 14.0
      for c in range(cols):
        local_port = r * 24 + c + 1
        global_port = p_idx * ports_per_panel + local_port
        if global_port > total_ports:
          break
        px = start_x + c * (pw + gap)
        is_used = global_port in used_ports_set
        ax.add_patch(
            patches.Rectangle(
                (px, py),
                pw,
                ph,
                fill=is_used,
                facecolor="#38bdf8" if is_used else "white",
                edgecolor="black",
                linewidth=0.7,
            )
        )
        ax.text(
            px + pw / 2.0,
            py + ph + 1.0,
            f"{local_port:02d}",
            ha="center",
            va="bottom",
            fontsize=5.2,
        )

    y_top = by - (panel_gap - bh)


def draw_rack_image_page(ax, pil_img, rack_title: str = "Фасад телекоммуникационной стойки 19\""):
  """Вставляет загруженную картинку/скриншот стойки на лист ИД."""
  ax.text(
      105,
      270,
      rack_title,
      ha="center",
      va="center",
      fontsize=11.5,
      fontweight="bold",
      style="italic",
  )
  if pil_img is None:
    ax.text(105, 150, "Изображение стойки не загружено", ha="center", va="center", fontsize=10)
    return

  arr = np.asarray(pil_img)
  ih, iw = arr.shape[:2]
  box_x, box_y, box_w, box_h = 18.0, 24.0, 174.0, 236.0
  sc = min(box_w / iw, box_h / ih)
  dw, dh = iw * sc, ih * sc
  x0 = box_x + (box_w - dw) / 2.0
  y0 = box_y + (box_h - dh) / 2.0
  ax.imshow(arr, extent=list((x0, x0 + dw, y0, y0 + dh)), aspect="auto")
