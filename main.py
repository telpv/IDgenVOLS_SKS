from datetime import datetime
import json
import os
import re
import subprocess
from tkinter import Menu, filedialog, messagebox
import customtkinter as ctk
from PIL import Image, ImageGrab

from pdf_builder import build_executive_pdf
from scheme_editor import SchemeEditorFrame
from sks_engine import (
    SKS_CABLE_LIBRARY,
    generate_fluke_test_results,
    generate_sks_journal,
)
from sor_and_calc import (
    CABLE_DB_PATH,
    CABLE_LIBRARY,
    generate_theoretical_otdr,
    get_fiber_color_scheme,
    import_rack_from_file,
    load_cable_library,
    parse_cable_mark,
    parse_sor_file,
)

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

def sanitize_filename(text: str, max_len: int = 45) -> str:
  cleaned = re.sub(r'[\\/*?:"<>|«»]', "", text).strip()
  cleaned = re.sub(r"\s+", "_", cleaned)
  return cleaned[:max_len].rstrip("_") if len(cleaned) > max_len else cleaned

class ExecutiveDocApp(ctk.CTk):

  def __init__(self):
    super().__init__()
    self.title("Генератор Исполнительной Документации: ВОЛС + СКС (ПАО «МТС»)")
    self.geometry("1240x820")

    self.otdr_1310 = []
    self.otdr_1550 = []
    self.node_entries = []
    self.seg_rows = []
    self.fiber_rows = []
    self.rack_rows = []
    self.rack_image_path = ""
    self.sks_rows = []
    self.att_rows = []

    self._build_top_bar()

    self.tabview = ctk.CTkTabview(self)
    self.tabview.pack(fill="both", expand=True, padx=10, pady=6)

    self.tab_info = self.tabview.add("1. Общие данные")
    self.tab_route = self.tabview.add("2. ВОЛС: Трасса и Барабаны")
    self.tab_fibers = self.tabview.add("3. ВОЛС: Разварка и OTDR")
    self.tab_sks = self.tabview.add("4. СКС: Журнал и Панели")
    self.tab_rack = self.tabview.add("5. Стойка 19\" и Кросс")
    self.tab_schemes = self.tabview.add("6. Схемы зданий и Фото")
    self.tab_attach = self.tabview.add("7. Приложения (СРО / Паспорта)")

    self._setup_info_tab()
    self._setup_route_tab()
    self._setup_fibers_tab()
    self._setup_sks_tab()
    self._setup_rack_tab()
    self._setup_schemes_tab()
    self._setup_attach_tab()

    self.btn_build = ctk.CTkButton(
        self,
        text="🚀 Сформировать Исполнительную Документацию (PDF)",
        fg_color="#1f8b4c",
        hover_color="#145c32",
        height=44,
        font=("Arial", 15, "bold"),
        command=self.export_pdf,
    )
    self.btn_build.pack(fill="x", padx=12, pady=(0, 10))

    self.setup_clipboard_support()
    self.auto_calculate_project(silent=True)

  def setup_clipboard_support(self):
    """Включает буфер обмена на любой раскладке и контекстное меню по ПКМ."""
    def paste_clip(w):
      if w is None or w.winfo_class() != "Entry":
        return
      try:
        txt = self.clipboard_get()
        if w.selection_present():
          w.delete("sel.first", "sel.last")
        w.insert("insert", txt)
      except Exception:
        pass

    def copy_clip(w):
      if w is None or w.winfo_class() != "Entry":
        return
      try:
        if w.selection_present():
          txt = w.selection_get()
          self.clipboard_clear()
          self.clipboard_append(txt)
      except Exception:
        pass

    def cut_clip(w):
      if w is None or w.winfo_class() != "Entry":
        return
      try:
        if w.selection_present():
          txt = w.selection_get()
          self.clipboard_clear()
          self.clipboard_append(txt)
          w.delete("sel.first", "sel.last")
      except Exception:
        pass

    def delete_sel(w):
      if w is None or w.winfo_class() != "Entry":
        return
      try:
        if w.selection_present():
          w.delete("sel.first", "sel.last")
      except Exception:
        pass

    def select_all(w):
      if w is None or w.winfo_class() != "Entry":
        return
      w.select_range(0, "end")
      w.icursor("end")

    self.ctx_menu = Menu(self, tearoff=0)
    self.ctx_menu.add_command(label="Вырезать", command=lambda: cut_clip(self.focus_get()))
    self.ctx_menu.add_command(label="Копировать", command=lambda: copy_clip(self.focus_get()))
    self.ctx_menu.add_command(label="Вставить", command=lambda: paste_clip(self.focus_get()))
    self.ctx_menu.add_command(label="Удалить", command=lambda: delete_sel(self.focus_get()))
    self.ctx_menu.add_separator()
    self.ctx_menu.add_command(label="Выделить всё", command=lambda: select_all(self.focus_get()))

    def on_rclick(event):
      if event.widget.winfo_class() == "Entry":
        event.widget.focus_set()
        self.ctx_menu.tk_popup(event.x_root, event.y_root)

    def on_key(event):
      w = event.widget
      if w.winfo_class() != "Entry":
        return None
      ctrl = bool(event.state & 0x0004) and not bool(event.state & 0x20000)
      if ctrl:
        if event.keycode == 86:
          paste_clip(w)
          return "break"
        if event.keycode == 67:
          copy_clip(w)
          return "break"
        if event.keycode == 88:
          cut_clip(w)
          return "break"
        if event.keycode == 65:
          select_all(w)
          return "break"
      return None

    self.bind_all("<Button-3>", on_rclick, add="+")
    self.bind_all("<KeyPress>", on_key, add="+")

  def _build_top_bar(self):
    bar = ctk.CTkFrame(self)
    bar.pack(fill="x", padx=10, pady=(8, 2))

    ctk.CTkButton(bar, text="💾 Сохранить (.json)", width=155, command=self.save_project_json).pack(side="left", padx=3)
    ctk.CTkButton(bar, text="📂 Загрузить (.json)", width=155, command=self.load_project_json).pack(side="left", padx=3)

    self.inc_vols_var = ctk.BooleanVar(value=True)
    ctk.CTkCheckBox(bar, text="Раздел ВОЛС", variable=self.inc_vols_var, font=("Arial", 12, "bold")).pack(side="left", padx=(16, 6))

    self.inc_sks_var = ctk.BooleanVar(value=True)
    ctk.CTkCheckBox(bar, text="Раздел СКС", variable=self.inc_sks_var, font=("Arial", 12, "bold")).pack(side="left", padx=6)

    ctk.CTkButton(
        bar,
        text="⚡ Автозаполнить ВОЛС по марке и длине",
        width=265,
        fg_color="#d97706",
        hover_color="#b45309",
        font=("Arial", 12, "bold"),
        command=lambda: self.auto_calculate_project(silent=False),
    ).pack(side="right", padx=4)
  def _setup_info_tab(self):
    scroll = ctk.CTkScrollableFrame(self.tab_info)
    scroll.pack(fill="both", expand=True, padx=8, pady=8)

    self._is_updating_lengths = False
    self.inputs = {}
    self.input_vars = {}

    fields = (
        ("contractor", "Подрядная организация:", "ПАО «МТС»"),
        ("signer_name", "Ответственный представитель (ФИО):", "Телепенин П.В."),
        ("city", "Город:", "Нижний Новгород"),
        ("year", "Год:", "2026"),
        ("date_full", "Дата составления (ДД.ММ.ГГГГ):", datetime.now().strftime("%d.%m.%Y")),
        ("date_short", "Дата прокладки (ММ.ГГ):", datetime.now().strftime("%m.%y")),
        ("address", "Адрес подключения клиента:", "г. Нижний Новгород, ул. Максима Горького, д. 117"),
        ("route_title", "Участок трассы (от А до Б):", "ОЗ ПАО «МТС» ул. М. Горького, 117 (опора) — ОК ПАО «МТС» (серверная)"),
        ("cable_mark", "Марка кабеля ВОЛС (распознает ОВ и модули):", "КОС-ОКС-8(2x4)G.652D-Д/Н-7 кН"),
        ("len_air_m", "Подвесной линейный (м):", ""),
        ("len_building_m", "По зданию (м):", ""),
        ("len_ground_m", "В грунте (м):", ""),
        ("len_duct_m", "В канализации (м):", ""),
        ("len_water_m", "Под водой (м):", ""),
        ("phys_length_m", "Итого физическая длина трассы ВОЛС (м):", "0"),
        ("splice_count", "Количество промежуточных муфт ВОЛС:", "0"),
    )

    sub_len_keys = ("len_air_m", "len_building_m", "len_ground_m", "len_duct_m", "len_water_m")

    for key, label, default in fields:
      row = ctk.CTkFrame(scroll, fg_color="transparent")
      row.pack(fill="x", pady=3)
      is_total = key in ("phys_length_m", "splice_count")
      ctk.CTkLabel(
          row,
          text=label,
          width=290,
          anchor="w",
          font=("Arial", 12, "bold") if is_total else ("Arial", 12),
      ).pack(side="left")

      var = ctk.StringVar(value=default)
      ent = ctk.CTkEntry(row, textvariable=var)
      if key == "phys_length_m":
        ent.configure(border_color="#22c55e", font=("Arial", 12, "bold"))
      ent.pack(side="left", fill="x", expand=True)
      self.inputs[key] = ent
      self.input_vars[key] = var

      if key in sub_len_keys:
        var.trace_add("write", self.on_info_lengths_changed)

    lib_row = ctk.CTkFrame(scroll, fg_color="transparent")
    lib_row.pack(fill="x", pady=6)
    ctk.CTkLabel(lib_row, text="Конструкция кабеля (Библиотека РФ):", width=290, anchor="w").pack(side="left")
    self.cable_cat_var = ctk.StringVar(value=list(CABLE_LIBRARY.keys())[0])
    self.cable_menu = ctk.CTkOptionMenu(lib_row, variable=self.cable_cat_var, values=list(CABLE_LIBRARY.keys()))
    self.cable_menu.pack(side="left", fill="x", expand=True, padx=(0, 4))

    ctk.CTkButton(lib_row, text="📂 База кабелей", width=125, fg_color="#444444", command=self.open_cable_db_file).pack(side="left", padx=2)
    ctk.CTkButton(lib_row, text="🔄", width=36, fg_color="#1f538d", command=self.reload_cable_db).pack(side="left", padx=2)

  def on_info_lengths_changed(self, *_args):
    """Суммирует куски по типам прокладки в общую длину и ставит муфты на стыках."""
    if getattr(self, "_is_updating_lengths", False):
      return

    self._is_updating_lengths = True
    try:
      kind_map = (
          ("len_air_m", "подвесной", "ОКС (подвесной)"),
          ("len_building_m", "по зданию", "ОКГ (внутриобъектовый)"),
          ("len_ground_m", "в грунте", "ОКП (бронированный в грунт)"),
          ("len_duct_m", "в канализации", "ОКБ (в канализацию)"),
          ("len_water_m", "под водой", "ОКП-В (подводный)"),
      )

      active_parts = []
      total_sum = 0
      for k, kind_name, default_mark in kind_map:
        raw = self.input_vars[k].get().strip().replace(",", ".")
        try:
          v = int(float(raw)) if raw else 0
        except ValueError:
          v = 0
        if v > 0:
          total_sum += v
          active_parts.append((v, kind_name, default_mark))

      # Записываем итоговую сумму вниз в поле общей длины
      self.input_vars["phys_length_m"].set(str(total_sum))

      # Количество соединительных муфт на стыках разных типов кабелей
      auto_splices = max(0, len(active_parts) - 1)
      self.input_vars["splice_count"].set(str(auto_splices))

      # Обновляем строительные длины и узлы трассы на 2-й вкладке
      if active_parts and hasattr(self, "segs_scroll"):
        for r, _ in self.seg_rows:
          r.destroy()
        self.seg_rows.clear()
        for idx_p, (l_val, k_name, m_name) in enumerate(active_parts, start=1):
          self.add_seg_row((f"С-33958{idx_p}", str(l_val), str(l_val), k_name, m_name))

        if hasattr(self, "node_entries"):
          start_txt = self.node_entries[0].get() if self.node_entries else "Оптический запас / Узел ПАО «МТС»"
          end_txt = self.node_entries[-1].get() if len(self.node_entries) > 1 else f"Оптический кросс {self.cross_name_ent.get()}"
          for e in self.node_entries:
            e.master.destroy()
          self.node_entries.clear()
          self.add_node_row(start_txt)
          for i in range(auto_splices):
            m1 = active_parts[i][2]
            m2 = active_parts[i + 1][2]
            self.add_node_row(f"Соединительная муфта МТОК (стык: {m1} -> {m2})")
          self.add_node_row(end_txt)
    finally:
      self._is_updating_lengths = False

  def open_cable_db_file(self):
    """Открывает визуальный редактор базы кабелей прямо в программе."""
    win = ctk.CTkToplevel(self)
    win.title("Справочник конструкций кабелей ВОЛС (Редактор)")
    win.geometry("760x580")
    win.grab_set()

    top = ctk.CTkFrame(win)
    top.pack(fill="x", padx=10, pady=8)

    keys = list(CABLE_LIBRARY.keys())
    sel_var = ctk.StringVar(value=self.cable_cat_var.get() if self.cable_cat_var.get() in keys else keys[0])

    fields_map = (
        ("temp_work", "Рабочая температура:"),
        ("temp_mount", "Температура монтажа:"),
        ("crush", "Раздавливающее усилие:"),
        ("bend_cable", "Радиус изгиба кабеля:"),
        ("twist", "Осевое закручивание:"),
        ("bend_duct", "Изгиб в канализации:"),
        ("bend_module", "Изгиб модуля / буфера:"),
        ("layers", "Слои конструкции (чертеж):"),
    )
    entries = {}

    form = ctk.CTkScrollableFrame(win)
    form.pack(fill="both", expand=True, padx=10, pady=4)

    row_name = ctk.CTkFrame(form, fg_color="transparent")
    row_name.pack(fill="x", pady=3)
    ctk.CTkLabel(row_name, text="Название типа кабеля:", width=210, anchor="w").pack(side="left")
    ent_name = ctk.CTkEntry(row_name)
    ent_name.pack(side="left", fill="x", expand=True)

    for k, lbl in fields_map:
      r = ctk.CTkFrame(form, fg_color="transparent")
      r.pack(fill="x", pady=3)
      ctk.CTkLabel(r, text=lbl, width=210, anchor="w").pack(side="left")
      e = ctk.CTkEntry(r)
      e.pack(side="left", fill="x", expand=True)
      entries[k] = e

    ctk.CTkLabel(form, text="Описание конструкции и применения (для Формы ВОЛС-ПТЭ-3):", anchor="w").pack(fill="x", pady=(6, 2))
    txt_desc = ctk.CTkTextbox(form, height=110, wrap="word")
    txt_desc.pack(fill="x", pady=2)

    def fill_fields(cable_key):
      spec = CABLE_LIBRARY.get(cable_key, {})
      ent_name.delete(0, "end")
      ent_name.insert(0, cable_key)
      for k, e in entries.items():
        e.delete(0, "end")
        e.insert(0, str(spec.get(k, "")))
      txt_desc.delete("1.0", "end")
      txt_desc.insert("1.0", str(spec.get("desc", "")))

    menu = ctk.CTkOptionMenu(top, variable=sel_var, values=keys, width=420, command=fill_fields)
    menu.pack(side="left", padx=4, fill="x", expand=True)

    def add_new():
      new_key = f"Новый тип кабеля ({len(CABLE_LIBRARY) + 1})"
      base_spec = dict(next(iter(CABLE_LIBRARY.values())))
      CABLE_LIBRARY[new_key] = base_spec
      menu.configure(values=list(CABLE_LIBRARY.keys()))
      sel_var.set(new_key)
      fill_fields(new_key)

    def save_changes():
      old_k = sel_var.get()
      new_k = ent_name.get().strip()
      if not new_k:
        messagebox.showwarning("Ошибка", "Укажите название типа кабеля.", parent=win)
        return
      spec = {k: e.get().strip() for k, e in entries.items()}
      spec["desc"] = txt_desc.get("1.0", "end").strip()
      if old_k != new_k and old_k in CABLE_LIBRARY:
        del CABLE_LIBRARY[old_k]
      CABLE_LIBRARY[new_k] = spec
      with open(CABLE_DB_PATH, "w", encoding="utf-8") as f:
        json.dump(CABLE_LIBRARY, f, ensure_ascii=False, indent=2)
      all_k = list(CABLE_LIBRARY.keys())
      menu.configure(values=all_k)
      sel_var.set(new_k)
      self.cable_menu.configure(values=all_k)
      self.cable_cat_var.set(new_k)
      messagebox.showinfo("Сохранено", "Изменения сохранены в базу кабелей!", parent=win)

    def delete_current():
      if len(CABLE_LIBRARY) <= 1:
        messagebox.showwarning("Нельзя удалить", "В базе должен остаться хотя бы один кабель.", parent=win)
        return
      cur_k = sel_var.get()
      if cur_k in CABLE_LIBRARY:
        del CABLE_LIBRARY[cur_k]
        with open(CABLE_DB_PATH, "w", encoding="utf-8") as f:
          json.dump(CABLE_LIBRARY, f, ensure_ascii=False, indent=2)
        all_k = list(CABLE_LIBRARY.keys())
        menu.configure(values=all_k)
        sel_var.set(all_k[0])
        self.cable_menu.configure(values=all_k)
        self.cable_cat_var.set(all_k[0])
        fill_fields(all_k[0])

    ctk.CTkButton(top, text="➕ Новый", width=85, command=add_new).pack(side="left", padx=3)
    ctk.CTkButton(top, text="🗑 Удалить", width=85, fg_color="#a83232", command=delete_current).pack(side="left", padx=3)

    ctk.CTkButton(
        win, text="💾 Сохранить изменения в базу", fg_color="#1f8b4c", hover_color="#145c32",
        height=38, font=("Arial", 13, "bold"), command=save_changes
    ).pack(fill="x", padx=10, pady=8)

    fill_fields(sel_var.get())

  def reload_cable_db(self):
    updated = load_cable_library()
    CABLE_LIBRARY.clear()
    CABLE_LIBRARY.update(updated)
    keys = list(CABLE_LIBRARY.keys())
    self.cable_menu.configure(values=keys)
    if self.cable_cat_var.get() not in CABLE_LIBRARY and keys:
      self.cable_cat_var.set(keys[0])
    messagebox.showinfo("Обновлено", f"База кабелей перезагружена ({len(keys)} позиций).")

  def _setup_route_tab(self):
    top = ctk.CTkFrame(self.tab_route)
    top.pack(fill="x", padx=6, pady=5)
    ctk.CTkButton(top, text="➕ Добавить узел / муфту", command=self.add_node_row).pack(side="left", padx=4)
    ctk.CTkButton(top, text="➕ Добавить строительную длину", command=self.add_seg_row).pack(side="left", padx=4)

    ctk.CTkLabel(self.tab_route, text="Точки трассы (Узел А -> Муфты -> Кросс Б):").pack(anchor="w", padx=10)
    self.nodes_scroll = ctk.CTkScrollableFrame(self.tab_route, height=160)
    self.nodes_scroll.pack(fill="x", padx=8, pady=4)

    ctk.CTkLabel(self.tab_route, text="Ведомость барабанов и строительных длин:").pack(anchor="w", padx=10, pady=(6, 0))
    self.segs_scroll = ctk.CTkScrollableFrame(self.tab_route)
    self.segs_scroll.pack(fill="both", expand=True, padx=8, pady=4)

    self.lbl_rem_len = ctk.CTkLabel(
        self.tab_route,
        text="Остаток нераспределённой длины трассы: 0 м",
        font=("Arial", 12, "bold"),
        text_color="#22c55e",
    )
    self.lbl_rem_len.pack(anchor="w", padx=10, pady=(4, 0))


  def add_node_row(self, text="Промежуточная оптическая муфта МОГ"):
    row = ctk.CTkFrame(self.nodes_scroll, fg_color="transparent")
    row.pack(fill="x", pady=2)
    ent = ctk.CTkEntry(row)
    ent.insert(0, text)
    ent.pack(side="left", fill="x", expand=True, padx=4)
    ctk.CTkButton(
        row, text="✕", width=32, fg_color="#a83232",
        command=lambda r=row, e=ent: (self.node_entries.remove(e), r.destroy())
    ).pack(side="left")
    self.node_entries.append(ent)

  def add_seg_row(self, vals=None):
    if vals is None:
      rem_m = self._get_remaining_length_m()
      default_len = str(max(0, rem_m))
      default_mark = self.inputs["cable_mark"].get()
      vals = ("С-339584", default_len, default_len, "по зданию", default_mark)
    elif len(vals) == 4:
      vals = (*vals, self.inputs["cable_mark"].get())

    row = ctk.CTkFrame(self.segs_scroll, fg_color="transparent")
    row.pack(fill="x", pady=2)
    widths = (130, 85, 85, 145, 240)
    ents = []
    for idx_w, (v, w) in enumerate(zip(vals, widths)):
      e = ctk.CTkEntry(row, width=w)
      e.insert(0, str(v))
      e.pack(side="left", padx=3)
      e.bind("<KeyRelease>", lambda _ev: self.recalc_route_balance(auto_insert_splices=True))
      ents.append(e)

    ctk.CTkButton(
        row, text="✕", width=32, fg_color="#a83232",
        command=lambda r=row, t=(row, ents): (
            self.seg_rows.remove(t),
            r.destroy(),
            self.recalc_route_balance(auto_insert_splices=True),
        )
    ).pack(side="left", padx=4)
    self.seg_rows.append((row, ents))
    self.recalc_route_balance(auto_insert_splices=True)

  def _get_remaining_length_m(self) -> int:
    # Берём исходную общую длину трассы (фиксируется при авторасчёте или ручном вводе)
    if not hasattr(self, "_initial_total_length_m"):
      try:
        self._initial_total_length_m = int(float(self.inputs["phys_length_m"].get().replace(",", ".")))
      except ValueError:
        self._initial_total_length_m = 170

    used_m = 0
    for _, ents in self.seg_rows:
      try:
        used_m += int(float(ents[2].get().replace(",", ".")))
      except (ValueError, IndexError):
        pass
    return self._initial_total_length_m - used_m

  def recalc_route_balance(self, auto_insert_splices: bool = True):
    """Считает сумму строительных длин на 2-й вкладке и при необходимости ставит муфты на стыках."""
    used_m = 0
    for _, ents in self.seg_rows:
      try:
        used_m += int(float(ents[2].get().replace(",", ".")))
      except (ValueError, IndexError):
        pass

    if hasattr(self, "lbl_rem_len"):
      self.lbl_rem_len.configure(
          text=f"✅ Суммарная длина по ведомости барабанов: {used_m} м",
          text_color="#22c55e",
      )

    if not auto_insert_splices or len(self.seg_rows) < 2:
      return

    seg_marks = [ents[4].get().strip() for _, ents in self.seg_rows if len(ents) > 4]
    transitions = []
    for i in range(len(seg_marks) - 1):
      m1, m2 = seg_marks[i], seg_marks[i + 1]
      if m1 and m2 and m1 != m2:
        transitions.append(f"Соединительная муфта МТОК (стык: {m1[:18]} -> {m2[:18]})")

    if transitions:
      start_txt = self.node_entries[0].get() if self.node_entries else "Оптический запас / Узел ПАО «МТС»"
      end_txt = self.node_entries[-1].get() if len(self.node_entries) > 1 else f"Оптический кросс {self.cross_name_ent.get()}"
      for e in self.node_entries:
        e.master.destroy()
      self.node_entries.clear()
      self.add_node_row(start_txt)
      for tr_name in transitions:
        self.add_node_row(tr_name)
      self.add_node_row(end_txt)


  def _setup_fibers_tab(self):
    bar = ctk.CTkFrame(self.tab_fibers)
    bar.pack(fill="x", padx=6, pady=5)

    ctk.CTkButton(bar, text="➕ Добавить ОВ", width=115, command=self.add_fiber_row).pack(side="left", padx=3)
    ctk.CTkButton(
        bar, text="📂 Загрузить .sor (1310 / 1550)", width=215, fg_color="#1f538d",
        command=self.load_sor_files
    ).pack(side="left", padx=3)
    ctk.CTkButton(
        bar, text="🧮 Расчетные OTDR", width=155, fg_color="#0f766e",
        command=self.generate_calc_otdr_all
    ).pack(side="left", padx=3)
    ctk.CTkButton(
        bar, text="🎨 Схема разварки (муфты/кросс)", width=230, fg_color="#7e22ce",
        command=self.preview_splice_diagrams
    ).pack(side="left", padx=3)

    self.lbl_otdr_stat = ctk.CTkLabel(bar, text="Замеры: не сформированы", font=("Arial", 11, "bold"))
    self.lbl_otdr_stat.pack(side="right", padx=8)

    hdr = ctk.CTkFrame(self.tab_fibers)
    hdr.pack(fill="x", padx=8, pady=(2, 0))
    for title, w in (("№ ОВ", 60), ("Цвет модуля", 140), ("Цвет ОВ", 140), ("Порт Б (Кросс)", 120), ("Примечание (Отвод: Статус)", 260)):
      ctk.CTkLabel(hdr, text=title, width=w, font=("Arial", 11, "bold")).pack(side="left", padx=3)

    self.fibers_scroll = ctk.CTkScrollableFrame(self.tab_fibers)
    self.fibers_scroll.pack(fill="both", expand=True, padx=8, pady=4)

  def add_fiber_row(self, vals=None):
    idx = len(self.fiber_rows) + 1
    if vals is None:
      vals = (str(idx), "синий", "синий", str(idx), "Рабочее")
    row = ctk.CTkFrame(self.fibers_scroll, fg_color="transparent")
    row.pack(fill="x", pady=2)
    widths = (60, 140, 140, 120, 260)
    ents = []
    for v, w in zip(vals, widths):
      e = ctk.CTkEntry(row, width=w)
      e.insert(0, str(v))
      e.pack(side="left", padx=3)
      ents.append(e)
    ctk.CTkButton(
        row, text="✕", width=30, fg_color="#a83232",
        command=lambda r=row, t=(row, ents): (self.fiber_rows.remove(t), r.destroy())
    ).pack(side="left", padx=4)
    self.fiber_rows.append((row, ents))

  def preview_splice_diagrams(self):
    """Открывает окно предпросмотра цветных схем разварки начальной/промежуточных муфт и конечного кросса с сохранением в PNG."""
    import matplotlib.pyplot as plt
    from pdf_diagrams import draw_fiber_distribution, draw_splice_closure_detail

    nodes = [e.get() for e in self.node_entries] or ["Разветвительная муфта МТОК", "Кросс Б"]
    fibers = []
    for _, e in self.fiber_rows:
      e_num, e_mod, e_col, e_port, e_note = e
      fibers.append({
          "num": e_num.get(),
          "module_color": e_mod.get(),
          "fiber_color": e_col.get(),
          "port_b": e_port.get(),
          "note": e_note.get(),
      })

    cross_cfg = {
        "name": self.cross_name_ent.get(),
        "port_type": self.cross_type_var.get(),
        "ports": int(self.cross_ports_ent.get() or 8),
    }

    os.makedirs("temp_maps", exist_ok=True)
    preview_files = []

    # 1. Общая цветная схема: Начальная разветвительная муфта -> Кабель -> Конечный кросс
    fig, ax = plt.subplots(figsize=(297 / 25.4, 210 / 25.4), dpi=150)
    ax.set_xlim(0, 297)
    ax.set_ylim(0, 210)
    ax.axis("off")
    draw_fiber_distribution(ax, nodes, fibers, self.inputs["cable_mark"].get(), cross_cfg=cross_cfg)
    p_main = os.path.abspath(os.path.join("temp_maps", "preview_splice_main.png"))
    fig.savefig(p_main, bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)
    preview_files.append(("Общая схема (Муфта -> Кросс)", p_main))

    # 2. Детальные схемы разварки для начальной разветвительной и всех промежуточных муфт
    closures_to_draw = [
        n for i, n in enumerate(nodes)
        if (0 < i < len(nodes) - 1) or (i == 0 and any(k in n.lower() for k in ("муфт", "мток", "мог", "разветв")))
    ]
    for idx, cl_name in enumerate(closures_to_draw, start=1):
      fig, ax = plt.subplots(figsize=(297 / 25.4, 210 / 25.4), dpi=150)
      ax.set_xlim(0, 297)
      ax.set_ylim(0, 210)
      ax.axis("off")
      draw_splice_closure_detail(ax, cl_name, self.inputs["cable_mark"].get(), fibers, cross_cfg["name"])
      p_cl = os.path.abspath(os.path.join("temp_maps", f"preview_closure_{idx}.png"))
      fig.savefig(p_cl, bbox_inches="tight", pad_inches=0.1)
      plt.close(fig)
      preview_files.append((f"Муфта: {cl_name}", p_cl))

    win = ctk.CTkToplevel(self)
    win.title("Цветные схемы разварки муфт и кроссов")
    win.geometry("1020x720")
    win.grab_set()

    tabs = ctk.CTkTabview(win)
    tabs.pack(fill="both", expand=True, padx=10, pady=8)

    for title, img_path in preview_files:
      t = tabs.add(title[:28])
      pil_img = Image.open(img_path)
      pil_img.thumbnail((960, 600), Image.Resampling.LANCZOS)
      ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
      lbl = ctk.CTkLabel(t, image=ctk_img, text="")
      lbl.image = ctk_img
      lbl.pack(expand=True, pady=6)

      def save_png(src=img_path):
        dst = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG изображение", "*.png")], parent=win)
        if dst:
          Image.open(src).save(dst, "PNG")
          messagebox.showinfo("Сохранено", f"Схема сохранена:\n{dst}", parent=win)

      ctk.CTkButton(t, text="💾 Сохранить картинку (.png)", fg_color="#1f8b4c", command=save_png).pack(pady=4)

  def load_sor_files(self):
    paths = filedialog.askopenfilenames(title="Выберите файлы рефлектограмм (.sor)", filetypes=[("Рефлектограммы (.sor)", "*.sor")])
    if not paths:
      return
    self.otdr_1310.clear()
    self.otdr_1550.clear()
    for p in paths:
      try:
        info = parse_sor_file(p)
        if abs(info["wavelength_nm"] - 1310) < 60:
          self.otdr_1310.append(info)
        else:
          self.otdr_1550.append(info)
      except Exception:
        pass
    self._update_otdr_status()
    messagebox.showinfo("Загружено", f"Загружено рефлектограмм: 1550 нм — {len(self.otdr_1550)} шт., 1310 нм — {len(self.otdr_1310)} шт.")

  def generate_calc_otdr_all(self):
    try:
      phys_l = float(self.inputs["phys_length_m"].get().replace(",", "."))
    except ValueError:
      phys_l = 170.0
    try:
      splices = int(self.inputs["splice_count"].get())
    except ValueError:
      splices = 0
    cnt = max(1, len(self.fiber_rows))
    self.otdr_1550 = [generate_theoretical_otdr(i + 1, phys_l, 1550, splices) for i in range(cnt)]
    self.otdr_1310 = [generate_theoretical_otdr(i + 1, phys_l, 1310, splices) for i in range(cnt)]
    self._update_otdr_status()

  def _update_otdr_status(self):
    mode_txt = "расчетные" if (self.otdr_1550 and self.otdr_1550[0].get("synthetic")) else "из .sor"
    self.lbl_otdr_stat.configure(text=f"Графики ({mode_txt}): 1550нм={len(self.otdr_1550)} шт. | 1310нм={len(self.otdr_1310)} шт.")

  def _setup_sks_tab(self):
    ctrl = ctk.CTkFrame(self.tab_sks)
    ctrl.pack(fill="x", padx=8, pady=5)

    ctk.CTkLabel(ctrl, text="Кабель СКС:").pack(side="left", padx=(6, 2))
    self.sks_cable_var = ctk.StringVar(value=list(SKS_CABLE_LIBRARY.keys())[0])
    ctk.CTkOptionMenu(ctrl, variable=self.sks_cable_var, values=list(SKS_CABLE_LIBRARY.keys()), width=280).pack(side="left", padx=3)

    ctk.CTkLabel(ctrl, text="Портов:").pack(side="left", padx=(8, 2))
    self.sks_ports_ent = ctk.CTkEntry(ctrl, width=55)
    self.sks_ports_ent.insert(0, "24")
    self.sks_ports_ent.pack(side="left", padx=2)

    ctk.CTkLabel(ctrl, text="ПП (24/48):").pack(side="left", padx=(6, 2))
    self.sks_ppp_var = ctk.StringVar(value="24")
    ctk.CTkOptionMenu(ctrl, variable=self.sks_ppp_var, values=["24", "48"], width=65).pack(side="left", padx=2)

    ctk.CTkLabel(ctrl, text="Длина от–до (м):").pack(side="left", padx=(6, 2))
    self.sks_min_ent = ctk.CTkEntry(ctrl, width=45)
    self.sks_min_ent.insert(0, "15")
    self.sks_min_ent.pack(side="left", padx=2)
    self.sks_max_ent = ctk.CTkEntry(ctrl, width=45)
    self.sks_max_ent.insert(0, "65")
    self.sks_max_ent.pack(side="left", padx=2)

    ctk.CTkButton(
        ctrl, text="⚡ Сгенерировать журнал СКС", width=210, fg_color="#0f766e",
        command=self.auto_generate_sks
    ).pack(side="right", padx=6)

    hdr = ctk.CTkFrame(self.tab_sks)
    hdr.pack(fill="x", padx=8, pady=(2, 0))
    for title, w in (("Порт ПП", 90), ("Розетка", 90), ("Помещение / РМ", 220), ("Марка кабеля", 280), ("Длина, м", 80)):
      ctk.CTkLabel(hdr, text=title, width=w, font=("Arial", 11, "bold")).pack(side="left", padx=3)

    self.sks_scroll = ctk.CTkScrollableFrame(self.tab_sks)
    self.sks_scroll.pack(fill="both", expand=True, padx=8, pady=4)
    self.auto_generate_sks()

  def auto_generate_sks(self):
    try:
      cnt = int(self.sks_ports_ent.get())
      ppp = int(self.sks_ppp_var.get())
      min_l = int(self.sks_min_ent.get())
      max_l = int(self.sks_max_ent.get())
    except ValueError:
      cnt, ppp, min_l, max_l = 24, 24, 15, 65

    c_mark = self.sks_cable_var.get().split("(")[0].strip()
    journal = generate_sks_journal(cnt, ppp, c_mark, min_l, max_l)

    for r, _ in self.sks_rows:
      r.destroy()
    self.sks_rows.clear()

    self._full_sks_journal_cache = journal
    for item in journal[:100]:
      self._add_sks_row((item["port_id"], item["outlet_id"], item["room"], item["cable_mark"], str(item["length_m"])))

  def _add_sks_row(self, vals):
    row = ctk.CTkFrame(self.sks_scroll, fg_color="transparent")
    row.pack(fill="x", pady=2)
    widths = (90, 90, 220, 280, 80)
    ents = []
    for v, w in zip(vals, widths):
      e = ctk.CTkEntry(row, width=w)
      e.insert(0, str(v))
      e.pack(side="left", padx=3)
      ents.append(e)
    self.sks_rows.append((row, ents))

  def _setup_rack_tab(self):
    cross_box = ctk.CTkFrame(self.tab_rack)
    cross_box.pack(fill="x", padx=8, pady=4)
    ctk.CTkLabel(cross_box, text="Фасад кросса ВОЛС:", font=("Arial", 12, "bold")).pack(side="left", padx=6)

    self.cross_name_ent = ctk.CTkEntry(cross_box, width=150)
    self.cross_name_ent.insert(0, "КРС-16/8")
    self.cross_name_ent.pack(side="left", padx=4)

    self.cross_type_var = ctk.StringVar(value="SC/APC")
    ctk.CTkOptionMenu(cross_box, variable=self.cross_type_var, values=["SC/APC", "SC/UPC", "LC/UPC", "FC/UPC"], width=105).pack(side="left", padx=4)

    ctk.CTkLabel(cross_box, text="Портов:").pack(side="left", padx=(8, 2))
    self.cross_ports_ent = ctk.CTkEntry(cross_box, width=55)
    self.cross_ports_ent.insert(0, "8")
    self.cross_ports_ent.pack(side="left", padx=4)

    rack_top = ctk.CTkFrame(self.tab_rack)
    rack_top.pack(fill="x", padx=8, pady=4)

    self.rack_enabled_var = ctk.BooleanVar(value=True)
    ctk.CTkCheckBox(rack_top, text="Включить фасад стойки 19\" в PDF", variable=self.rack_enabled_var, font=("Arial", 12, "bold")).pack(side="left", padx=6)

    self.rack_mode_var = ctk.StringVar(value="constructor")
    ctk.CTkRadioButton(rack_top, text="Конструктор / Файл", variable=self.rack_mode_var, value="constructor").pack(side="left", padx=8)
    ctk.CTkRadioButton(rack_top, text="Готовая картинка стойки", variable=self.rack_mode_var, value="image").pack(side="left", padx=8)

    rack_tools = ctk.CTkFrame(self.tab_rack)
    rack_tools.pack(fill="x", padx=8, pady=3)

    ctk.CTkLabel(rack_tools, text="Высота (U):").pack(side="left", padx=(6, 2))
    self.rack_u_ent = ctk.CTkEntry(rack_tools, width=50)
    self.rack_u_ent.insert(0, "12")
    self.rack_u_ent.pack(side="left", padx=2)

    ctk.CTkButton(rack_tools, text="➕ Юнит", width=85, command=self.add_rack_row).pack(side="left", padx=3)
    ctk.CTkButton(
        rack_tools, text="📥 Импорт (.xlsx / .csv / .dxf / .vsdx)", width=230, fg_color="#1f538d",
        command=self.import_rack_dialog
    ).pack(side="left", padx=3)
    ctk.CTkButton(
        rack_tools, text="🖼 Загрузить фото стойки", width=180, fg_color="#0f766e",
        command=self.load_rack_image
    ).pack(side="left", padx=3)
    ctk.CTkButton(
        rack_tools, text="📋 Вставить фото (Буфер)", width=175, fg_color="#1f8b4c",
        command=self.paste_rack_image
    ).pack(side="left", padx=3)

    self.lbl_rack_img = ctk.CTkLabel(self.tab_rack, text="Картинка стойки: не выбрана (используется конструктор)", font=("Arial", 11))
    self.lbl_rack_img.pack(anchor="w", padx=12, pady=2)

    self.rack_scroll = ctk.CTkScrollableFrame(self.tab_rack)
    self.rack_scroll.pack(fill="both", expand=True, padx=8, pady=4)

    for item in (
        (1, 1, "Блок силовых розеток 19\" 8xSchuko", False),
        (3, 1, "Коммутатор доступа ПАО «МТС»", False),
        (5, 1, "Оптический кросс КРС-16/8 (проект.)", True),
        (7, 1, "Патч-панель СКС 24 порта RJ-45 (проект.)", True),
    ):
      self.add_rack_row(item)

  def load_rack_image(self):
    p = filedialog.askopenfilename(title="Выберите изображение фасада стойки", filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp")])
    if p:
      self.rack_image_path = p
      self.rack_mode_var.set("image")
      self.lbl_rack_img.configure(text=f"Выбрана картинка стойки: {os.path.basename(p)} (режим вставки картинки)")

  def paste_rack_image(self):
    try:
      grabbed = ImageGrab.grabclipboard()
      if isinstance(grabbed, Image.Image):
        os.makedirs("temp_maps", exist_ok=True)
        save_p = os.path.abspath(os.path.join("temp_maps", "rack_clipboard.png"))
        grabbed.convert("RGB").save(save_p, "PNG")
        self.rack_image_path = save_p
        self.rack_mode_var.set("image")
        self.lbl_rack_img.configure(text="Вставлен скриншот стойки из буфера обмена (режим вставки картинки)")
      else:
        messagebox.showinfo("Буфер пуст", "Сделайте скриншот стойки (Win + Shift + S) и нажмите эту кнопку снова.")
    except Exception as e:
      messagebox.showerror("Ошибка", f"Не удалось вставить скриншот:\n{e}")

  def add_rack_row(self, vals=(9, 1, "Оборудование", False)):
    row = ctk.CTkFrame(self.rack_scroll, fg_color="transparent")
    row.pack(fill="x", pady=2)
    e_u = ctk.CTkEntry(row, width=65)
    e_u.insert(0, str(vals[0]))
    e_u.pack(side="left", padx=3)
    e_h = ctk.CTkEntry(row, width=70)
    e_h.insert(0, str(vals[1]))
    e_h.pack(side="left", padx=3)
    e_name = ctk.CTkEntry(row, width=420)
    e_name.insert(0, str(vals[2]))
    e_name.pack(side="left", padx=3)
    hl_var = ctk.BooleanVar(value=bool(vals[3]))
    ctk.CTkCheckBox(row, text="Проект", variable=hl_var, width=100).pack(side="left", padx=8)
    ctk.CTkButton(
        row, text="✕", width=30, fg_color="#a83232",
        command=lambda r=row, t=(row, e_u, e_h, e_name, hl_var): (self.rack_rows.remove(t), r.destroy())
    ).pack(side="left", padx=4)
    self.rack_rows.append((row, e_u, e_h, e_name, hl_var))

  def import_rack_dialog(self):
    path = filedialog.askopenfilename(title="Выберите файл стойки", filetypes=[("Инженерные форматы", "*.xlsx *.csv *.dxf *.vsdx")])
    if not path:
      return
    try:
      total_u, items = import_rack_from_file(path)
      self.rack_mode_var.set("constructor")
      self.rack_u_ent.delete(0, "end")
      self.rack_u_ent.insert(0, str(total_u))
      for r, *_ in self.rack_rows:
        r.destroy()
      self.rack_rows.clear()
      for it in items:
        self.add_rack_row((it["u_start"], it["u_height"], it["name"], it["highlight"]))
      messagebox.showinfo("Импорт завершен", f"Загружено позиций: {len(items)} (Шкаф {total_u}U)")
    except Exception as e:
      messagebox.showerror("Ошибка импорта", f"Не удалось прочитать файл:\n{e}")

  def _setup_schemes_tab(self):
    self.scheme_editor = SchemeEditorFrame(self.tab_schemes, get_address_cb=lambda: self.inputs["address"].get())
    self.scheme_editor.pack(fill="both", expand=True)

  def _setup_attach_tab(self):
    bar = ctk.CTkFrame(self.tab_attach)
    bar.pack(fill="x", padx=6, pady=5)
    ctk.CTkButton(bar, text="📎 Добавить PDF / Скан (СРО, Сертификат, Паспорт, Поверка)", fg_color="#1f538d", command=self.add_attachments).pack(side="left", padx=4)
    self.att_scroll = ctk.CTkScrollableFrame(self.tab_attach)
    self.att_scroll.pack(fill="both", expand=True, padx=8, pady=4)

  def add_attachments(self):
    paths = filedialog.askopenfilenames(title="Выберите PDF или изображения", filetypes=[("PDF и Изображения", "*.pdf *.png *.jpg *.jpeg *.bmp")])
    for p in paths:
      self._add_att_row(os.path.splitext(os.path.basename(p))[0], p)

  def _add_att_row(self, title: str, path: str):
    row = ctk.CTkFrame(self.att_scroll, fg_color="transparent")
    row.pack(fill="x", pady=2)
    e_title = ctk.CTkEntry(row, width=380)
    e_title.insert(0, title)
    e_title.pack(side="left", padx=4, fill="x", expand=True)
    ctk.CTkLabel(row, text=os.path.basename(path), width=220, anchor="w").pack(side="left", padx=4)
    ctk.CTkButton(
        row,
        text="✕",
        width=30,
        fg_color="#a83232",
        command=lambda r=row, t=(row, e_title, path): (self.att_rows.remove(t), r.destroy()),
    ).pack(side="left", padx=4)
    self.att_rows.append((row, e_title, path))

  def auto_calculate_project(self, silent=False):
    mark = self.inputs["cable_mark"].get()
    parsed = parse_cable_mark(mark)
    try:
      phys_l = int(float(self.inputs["phys_length_m"].get().replace(",", ".")))
    except ValueError:
      phys_l = 0
    calc_len_for_otdr = phys_l if phys_l > 0 else 170

    try:
      splices = int(self.inputs["splice_count"].get())
    except ValueError:
      splices = 0

    for e in self.node_entries:
      e.master.destroy()
    self.node_entries.clear()
    # По умолчанию в начале трассы ставится разветвительная муфта
    self.add_node_row("Разветвительная муфта МТОК-В3 (Узел ПАО «МТС»)")
    for m_i in range(splices):
      self.add_node_row(f"Соединительная муфта МОГ-{m_i + 1}")
    self.add_node_row(f"Оптический кросс {self.cross_name_ent.get()} (клиент)")

    if not self.seg_rows:
      seg_cnt = splices + 1
      seg_len = max(1, calc_len_for_otdr // seg_cnt) if phys_l > 0 else 0
      for s_i in range(seg_cnt):
        l_cur = (phys_l - seg_len * (seg_cnt - 1) if s_i == seg_cnt - 1 else seg_len) if phys_l > 0 else 0
        self.add_seg_row((f"С-33958{s_i + 1}", str(l_cur), str(l_cur), "по зданию / подвесной", mark))

    for r, _ in self.fiber_rows:
      r.destroy()
    self.fiber_rows.clear()
    for item in get_fiber_color_scheme(parsed["fiber_count"], parsed["modules"], parsed["fibers_per_module"]):
      idx = item["num"]
      self.add_fiber_row((str(idx), item["module_color"], item["fiber_color"], str(idx), "Кросс клиента: Рабочее" if idx <= 2 else "Кросс клиента: Резерв"))

    self.cross_ports_ent.delete(0, "end")
    self.cross_ports_ent.insert(0, str(max(8, parsed["fiber_count"])))
    self.generate_calc_otdr_all()
    if not silent:
      messagebox.showinfo("Готово", f"Распознано {parsed['fiber_count']} ОВ. Начальная разветвительная муфта и графики 1310/1550 нм сформированы.")

  def save_project_json(self):
    path = filedialog.asksaveasfilename(title="Сохранить проект ИД", defaultextension=".json", filetypes=[("JSON проект", "*.json")])
    if not path:
      return
    state = {
        "inputs": {k: v.get() for k, v in self.inputs.items()},
        "inc_vols": self.inc_vols_var.get(),
        "inc_sks": self.inc_sks_var.get(),
        "cable_cat": self.cable_cat_var.get(),
        "nodes": [e.get() for e in self.node_entries],
        "segments": [[e.get() for e in ents] for _, ents in self.seg_rows],
        "fibers": [[e.get() for e in ents] for _, ents in self.fiber_rows],
        "cross": {"name": self.cross_name_ent.get(), "type": self.cross_type_var.get(), "ports": self.cross_ports_ent.get()},
        "rack": {
            "enabled": self.rack_enabled_var.get(),
            "mode": self.rack_mode_var.get(),
            "image_path": self.rack_image_path,
            "total_u": self.rack_u_ent.get(),
            "items": [{"u_start": u.get(), "u_height": h.get(), "name": n.get(), "highlight": hl.get()} for _, u, h, n, hl in self.rack_rows],
        },
        "sks": {
            "cable": self.sks_cable_var.get(),
            "ports": self.sks_ports_ent.get(),
            "ppp": self.sks_ppp_var.get(),
            "min_l": self.sks_min_ent.get(),
            "max_l": self.sks_max_ent.get(),
        },
        "schemes": self.scheme_editor.export_state(),
        "attachments": [{"title": t.get(), "path": p} for _, t, p in self.att_rows],
    }
    with open(path, "w", encoding="utf-8") as f:
      json.dump(state, f, ensure_ascii=False, indent=2)
    messagebox.showinfo("Сохранено", f"Проект сохранен:\n{path}")

  def load_project_json(self):
    path = filedialog.askopenfilename(title="Загрузить проект ИД", filetypes=[("JSON проект", "*.json")])
    if not path:
      return
    with open(path, "r", encoding="utf-8") as f:
      state = json.load(f)
    for k, val in state.get("inputs", {}).items():
      if k in self.inputs:
        self.inputs[k].delete(0, "end")
        self.inputs[k].insert(0, val)
    self.inc_vols_var.set(state.get("inc_vols", True))
    self.inc_sks_var.set(state.get("inc_sks", True))
    if "cable_cat" in state:
      self.cable_cat_var.set(state["cable_cat"])
    for e in self.node_entries:
      e.master.destroy()
    self.node_entries.clear()
    for n in state.get("nodes", []):
      self.add_node_row(n)
    for r, _ in self.seg_rows:
      r.destroy()
    self.seg_rows.clear()
    for s in state.get("segments", []):
      self.add_seg_row(s)
    for r, _ in self.fiber_rows:
      r.destroy()
    self.fiber_rows.clear()
    for fib in state.get("fibers", []):
      self.add_fiber_row(fib)
    cr = state.get("cross", {})
    self.cross_name_ent.delete(0, "end")
    self.cross_name_ent.insert(0, cr.get("name", "КРС-16/8"))
    self.cross_type_var.set(cr.get("type", "SC/APC"))
    self.cross_ports_ent.delete(0, "end")
    self.cross_ports_ent.insert(0, cr.get("ports", "8"))
    rk = state.get("rack", {})
    self.rack_enabled_var.set(rk.get("enabled", True))
    self.rack_mode_var.set(rk.get("mode", "constructor"))
    self.rack_image_path = rk.get("image_path", "")
    self.rack_u_ent.delete(0, "end")
    self.rack_u_ent.insert(0, rk.get("total_u", "12"))
    for r, *_ in self.rack_rows:
      r.destroy()
    self.rack_rows.clear()
    for it in rk.get("items", []):
      self.add_rack_row((it["u_start"], it["u_height"], it["name"], it["highlight"]))
    sk = state.get("sks", {})
    if sk:
      default_sks_key = next(iter(SKS_CABLE_LIBRARY.keys()))
      self.sks_cable_var.set(sk.get("cable", default_sks_key))
      for ent, key_s in ((self.sks_ports_ent, "ports"), (self.sks_min_ent, "min_l"), (self.sks_max_ent, "max_l")):
        ent.delete(0, "end")
        ent.insert(0, str(sk.get(key_s, "24")))
      self.sks_ppp_var.set(str(sk.get("ppp", "24")))
      self.auto_generate_sks()
    self.scheme_editor.load_state(state.get("schemes", []))
    for r, *_ in self.att_rows:
      r.destroy()
    self.att_rows.clear()
    for att in state.get("attachments", []):
      self._add_att_row(att["title"], att["path"])
    self.generate_calc_otdr_all()
    messagebox.showinfo("Загружено", "Проект загружен!")

  def export_pdf(self):
    info = {k: v.get() for k, v in self.inputs.items()}
    info["include_vols"] = self.inc_vols_var.get()
    info["cable_category"] = self.cable_cat_var.get()

    nodes = [e.get() for e in self.node_entries]
    segments = []
    sum_segs = 0
    for _, e in self.seg_rows:
      e_drum, e_got, e_len, e_kind = e[:4]
      e_mark = e[4].get() if len(e) > 4 else info["cable_mark"]
      try:
        l_val = int(float(e_len.get().replace(",", ".") or 0))
      except ValueError:
        l_val = 0
      try:
        g_val = int(float(e_got.get().replace(",", ".") or 0))
      except ValueError:
        g_val = l_val
      sum_segs += l_val
      segments.append({
          "drum": e_drum.get(),
          "got_m": g_val,
          "length_m": l_val,
          "cable_kind": e_kind.get(),
          "cable_mark": e_mark,
      })

    if sum_segs > 0:
      info["total_phys_m"] = sum_segs
    else:
      info["total_phys_m"] = getattr(self, "_initial_total_length_m", 170)

    first_1550 = next(iter(self.otdr_1550), None)
    info["total_opt_m"] = round(first_1550["length_m"], 1) if first_1550 else info["total_phys_m"] + 2

    fibers = []
    for _, e in self.fiber_rows:
      e_num, e_mod, e_col, e_port, e_note = e
      fibers.append({"num": e_num.get(), "module_color": e_mod.get(), "fiber_color": e_col.get(), "port_b": e_port.get(), "note": e_note.get()})

    rack_cfg = {
        "enabled": self.rack_enabled_var.get(),
        "mode": self.rack_mode_var.get(),
        "image_path": self.rack_image_path,
        "total_u": int(self.rack_u_ent.get() or 12),
        "items": [{"u_start": int(u.get() or 1), "u_height": int(h.get() or 1), "name": n.get(), "highlight": hl.get()} for _, u, h, n, hl in self.rack_rows],
    }
    cross_cfg = {"name": self.cross_name_ent.get(), "port_type": self.cross_type_var.get(), "ports": int(self.cross_ports_ent.get() or 8)}

    full_j = list(getattr(self, "_full_sks_journal_cache", []))
    for idx_r, (_, ents) in enumerate(self.sks_rows):
      if idx_r < len(full_j):
        e_pid, e_oid, e_rm, e_cm, e_lm = ents
        full_j[idx_r]["port_id"] = e_pid.get()
        full_j[idx_r]["outlet_id"] = e_oid.get()
        full_j[idx_r]["room"] = e_rm.get()
        full_j[idx_r]["cable_mark"] = e_cm.get()
        try:
          full_j[idx_r]["length_m"] = int(e_lm.get())
        except ValueError:
          pass

    sks_key = self.sks_cable_var.get()
    sks_mark_short, *_ = sks_key.split("(")
    sks_cfg = {
        "enabled": self.inc_sks_var.get(),
        "ports_per_panel": int(self.sks_ppp_var.get()),
        "cat_label": SKS_CABLE_LIBRARY.get(sks_key, {}).get("cat", "Cat.5e"),
        "cable_mark": sks_mark_short.strip(),
        "journal": full_j,
        "fluke": generate_fluke_test_results(full_j, sks_key),
    }
    attachments = [{"title": t.get(), "path": p} for _, t, p in self.att_rows]

    short_addr = sanitize_filename(info.get("address", "Объект"), max_len=45)
    save_path = filedialog.asksaveasfilename(
        title="Сохранить Исполнительную документацию (PDF)",
        initialfile=f"ИД_{short_addr}_{datetime.now().strftime('%Y-%m-%d')}.pdf",
        defaultextension=".pdf",
        filetypes=[("PDF документ", "*.pdf")],
    )
    if not save_path:
      return

    try:
      build_executive_pdf(
          save_path, info, nodes, segments, fibers,
          self.otdr_1310, self.otdr_1550,
          self.scheme_editor.export_state(), rack_cfg, cross_cfg, sks_cfg, attachments,
      )
      messagebox.showinfo("Готово!", f"Исполнительная документация собрана:\n{save_path}")
      if os.name == "nt":
        subprocess.Popen(f'explorer /select,"{os.path.normpath(save_path)}"')
    except Exception as e:
      messagebox.showerror("Ошибка сборки PDF", f"Не удалось создать документ:\n{e}")

if __name__ == "__main__":
  app = ExecutiveDocApp()
  app.mainloop()
