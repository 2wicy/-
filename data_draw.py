"""
data_draw.py — Задание №4 (рисование поверх графика + Ctrl+Z)

Запуск:
    python data_draw.py

Основа: data_visual.py (тип графика выбирается автоматически).

Добавлено:
- кнопка "Рисовать" (toggle) — режим рисования мышью по изображению графика
- выбор цвета (colorchooser) и толщины линии
- Ctrl+Z отменяет ПОСЛЕДНЮЮ нарисованную линию (только одну)
- при смене осей/схемы рисование отключается
- нарисованное сохраняется в итоговый PNG при "Сохранить график"
"""

from __future__ import annotations

import datetime as _dt
from io import BytesIO
from pathlib import Path
from typing import List, Tuple, Optional

import tkinter as tk
from tkinter import ttk, messagebox, colorchooser

import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
import numpy as np

from PIL import Image, ImageTk, ImageDraw

import dataset


# --- ИНДИВИДУАЛИЗАЦИЯ (ОБЯЗАТЕЛЬНО ЗАПОЛНИТЕ ПОД СЕБЯ) ---
STUDENT_ID = "70214611"         # влияет на маркер, толщину и цвет по умолчанию
SURNAME_INITIAL = "П"           # первая буква фамилии (cmap по умолчанию)

EXCLUDE_COLUMNS = {"Unnamed: 0"}

MARKER_BY_DIGIT = {
    1: "^",   # треугольник вверх
    2: ">",   # треугольник вправо
    3: "o",   # круг
    4: "s",   # квадрат
    5: "P",   # плюс (залитый)
    6: "D",   # ромб
    7: "*",   # звезда
    8: "p",   # пятиугольник
    9: "<",   # треугольник влево
}

CMAP_BY_LETTER = {
    "А": "viridis", "Б": "plasma", "В": "inferno", "Г": "magma", "Д": "cividis",
    "Е": "Greys", "Ё": "Greys", "Ж": "Purples", "З": "Blues", "И": "Greens", "Й": "Oranges",
    "К": "Reds", "Л": "YlOrBr", "М": "YlOrRd", "Н": "OrRd", "О": "PuRd", "П": "RdPu",
    "Р": "BuPu", "С": "GnBu", "Т": "PuBu", "У": "YlGnBu", "Ф": "PuBuGn", "Х": "BuGn",
    "Ц": "YlGn", "Ч": "binary", "Ш": "gist_yarg", "Щ": "spring", "Э": "summer", "Ю": "autumn", "Я": "winter",
}

ALL_CMAPS = [
    "viridis", "plasma", "inferno", "magma", "cividis",
    "Greys", "Purples", "Blues", "Greens", "Oranges", "Reds",
    "YlOrBr", "YlOrRd", "OrRd", "PuRd", "RdPu", "BuPu", "GnBu", "PuBu",
    "YlGnBu", "PuBuGn", "BuGn", "YlGn",
    "binary", "gist_yarg", "spring", "summer", "autumn", "winter",
]


def digital_root(student_id: str) -> int:
    digits = [int(ch) for ch in student_id if ch.isdigit()]
    if not digits:
        return 0
    s = sum(digits)
    while s >= 10:
        s = sum(int(ch) for ch in str(s))
    return s


def default_brush_rgb(student_id: str) -> Tuple[int, int, int]:
    """RGB по последним 6 цифрам ID, как в методичке (значения 00..99 берём напрямую)."""
    digits = "".join(ch for ch in student_id if ch.isdigit())
    digits = digits[-6:].rjust(6, "0")
    r2 = int(digits[0:2])
    g2 = int(digits[2:4])
    b2 = int(digits[4:6])
    return r2, g2, b2


def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    r, g, b = rgb
    return f"#{r:02x}{g:02x}{b:02x}"


def is_categorical(series) -> bool:
    import pandas as pd
    return (pd.api.types.is_object_dtype(series)
            or pd.api.types.is_categorical_dtype(series)
            or pd.api.types.is_bool_dtype(series))


def available_columns(df) -> List[str]:
    return [c for c in df.columns if c not in EXCLUDE_COLUMNS]


class DrawApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Технологическая практика — data_draw.py")
        self.geometry("1200x820")

        self.df = dataset.df
        self.cols = available_columns(self.df)
        if len(self.cols) < 2:
            messagebox.showerror("Ошибка", "В датасете должно быть минимум 2 столбца.")
            self.destroy()
            return

        dr = digital_root(STUDENT_ID)
        self.marker_digit = dr if 1 <= dr <= 9 else 1
        self.marker = MARKER_BY_DIGIT[self.marker_digit]

        default_cmap = CMAP_BY_LETTER.get(SURNAME_INITIAL.upper(), "viridis")
        if default_cmap not in ALL_CMAPS:
            default_cmap = "viridis"

        # кисть по умолчанию
        self.default_thickness = (dr // 2) + 5
        self.brush_rgb = default_brush_rgb(STUDENT_ID)
        self.brush_hex = rgb_to_hex(self.brush_rgb)

        self.cmap = tk.StringVar(value=default_cmap)
        self.x_col = tk.StringVar(value=self.cols[0])
        self.y_col = tk.StringVar(value=self.cols[1])

        # режим рисования
        self.draw_mode = tk.BooleanVar(value=False)
        self.thickness = tk.IntVar(value=self.default_thickness)

        # undo
        self._undo_image: Optional[Image.Image] = None
        self._line_in_progress = False
        self._line_backup: Optional[Image.Image] = None

        self._build_ui()
        self._redraw_graph()  # создаст base_image и overlay_image

        # горячая клавиша отмены
        self.bind_all("<Control-z>", self._on_undo)

    def _build_ui(self):
        left = ttk.Frame(self, padding=8)
        left.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Label(left, text="Ось X:").pack(anchor="w", pady=(0, 6))
        for c in self.cols:
            ttk.Button(left, text=c, command=lambda col=c: self._set_x(col)).pack(fill=tk.X, pady=2)

        main = ttk.Frame(self, padding=8)
        main.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        top = ttk.Frame(main)
        top.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(top, text="Цветовая схема (cmap):").pack(side=tk.LEFT, padx=(0, 8))
        cmb = ttk.Combobox(top, textvariable=self.cmap, values=ALL_CMAPS, width=18, state="readonly")
        cmb.pack(side=tk.LEFT)
        cmb.bind("<<ComboboxSelected>>", lambda e: self._redraw_graph())

        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        # draw controls
        self.btn_draw = ttk.Button(top, text="Рисовать", command=self._toggle_draw)
        self.btn_draw.pack(side=tk.LEFT)

        ttk.Label(top, text="Толщина:").pack(side=tk.LEFT, padx=(12, 4))
        sp = ttk.Spinbox(top, from_=1, to=50, textvariable=self.thickness, width=5)
        sp.pack(side=tk.LEFT)

        ttk.Label(top, text="Цвет:").pack(side=tk.LEFT, padx=(12, 4))
        self.btn_color = tk.Button(top, width=3, relief="raised", bg=self.brush_hex, command=self._pick_color)
        self.btn_color.pack(side=tk.LEFT)

        self.mode_label = ttk.Label(top, text="")
        self.mode_label.pack(side=tk.RIGHT)

        self.canvas = tk.Canvas(main, width=880, height=620, bg="white", highlightthickness=1, highlightbackground="#bbb")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # события мыши для рисования
        self.canvas.bind("<ButtonPress-1>", self._on_left_down)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_left_up)
        self.canvas.bind("<Button-3>", self._on_right_click)

        bottom = ttk.Frame(main)
        bottom.pack(fill=tk.X, pady=(10, 0))

        ttk.Label(bottom, text="Ось Y:").pack(side=tk.LEFT, padx=(0, 10))
        for c in self.cols:
            ttk.Button(bottom, text=c, command=lambda col=c: self._set_y(col)).pack(side=tk.LEFT, padx=2)

        ttk.Button(bottom, text="Сохранить график", command=self._save).pack(side=tk.RIGHT)

        self.info = ttk.Label(
            main,
            text=(f"Маркер scatter по STUDENT_ID: {self.marker_digit} → '{self.marker}'. "
                  f"Толщина по умолчанию: {self.default_thickness}. "
                  f"Цвет по умолчанию: {self.brush_hex}. "
                  f"cmap по умолчанию: '{self.cmap.get()}'")
        )
        self.info.pack(anchor="w", pady=(6, 0))

    # --------------------- управление режимом рисования ---------------------
    def _toggle_draw(self):
        self.draw_mode.set(not self.draw_mode.get())
        self._apply_draw_ui_state()

    def _apply_draw_ui_state(self):
        if self.draw_mode.get():
            self.btn_draw.state(["pressed"])
            self.btn_draw.configure(relief="sunken")
            try:
                self.canvas.configure(cursor="pencil")
            except tk.TclError:
                self.canvas.configure(cursor="crosshair")
        else:
            self.btn_draw.state(["!pressed"])
            self.btn_draw.configure(relief="raised")
            self.canvas.configure(cursor="")

    def _exit_draw_mode(self):
        if self.draw_mode.get():
            self.draw_mode.set(False)
            self._apply_draw_ui_state()
        self._line_in_progress = False
        self._line_backup = None

    def _pick_color(self):
        rgb, hx = colorchooser.askcolor(color=self.brush_hex, title="Выбор цвета кисти")
        if hx:
            self.brush_hex = hx
            self.btn_color.configure(bg=hx)

    # --------------------- смена осей/перерисовка ---------------------
    def _set_x(self, col: str):
        self._exit_draw_mode()
        self.x_col.set(col)
        self._redraw_graph()

    def _set_y(self, col: str):
        self._exit_draw_mode()
        self.y_col.set(col)
        self._redraw_graph()

    def _detect_mode(self) -> str:
        x = self.x_col.get()
        y = self.y_col.get()
        x_cat = is_categorical(self.df[x])
        y_cat = is_categorical(self.df[y])

        if x == y and not x_cat:
            return "hist"
        if x == y and x_cat:
            return "pie"
        if x_cat and not y_cat:
            return "bar"
        if (not x_cat) and y_cat:
            return "box"
        if (not x_cat) and (not y_cat):
            return "scatter"
        return "bar"

    def _make_palette(self, n: int):
        import matplotlib.cm as cm
        cmap = cm.get_cmap(self.cmap.get())
        if n <= 1:
            return [cmap(0.6)]
        return [cmap(i / (n - 1)) for i in range(n)]

    def _make_figure(self) -> Figure:
        fig = Figure(figsize=(8.2, 5.8), dpi=120)
        ax = fig.add_subplot(111)

        mode = self._detect_mode()
        self.mode_label.config(text=f"Тип графика: {mode}")

        x = self.x_col.get()
        y = self.y_col.get()

        if mode == "hist":
            s = self.df[x].dropna()
            ax.hist(s, bins=10)
            ax.set_xlabel(x)
            ax.set_ylabel("Количество")
            ax.set_title("Гистограмма распределения (10 интервалов)")
        elif mode == "pie":
            vc = self.df[x].astype("object").value_counts(dropna=False)
            labels = [str(v) for v in vc.index.tolist()]
            sizes = vc.values.tolist()
            colors = self._make_palette(len(labels))
            ax.pie(sizes, labels=labels, colors=colors, autopct="%1.1f%%", startangle=90)
            ax.set_title("Круговая диаграмма категорий")
        elif mode == "bar":
            vc = self.df[x].astype("object").value_counts(dropna=False).sort_index()
            labels = [str(v) for v in vc.index.tolist()]
            counts = vc.values
            colors = self._make_palette(len(labels))
            ax.bar(labels, counts, color=colors)
            ax.set_xlabel(x)
            ax.set_ylabel("Количество")
            ax.set_title("Столбчатая диаграмма: количество по категориям")
            ax.tick_params(axis="x", labelrotation=45)
        elif mode == "box":
            tmp = self.df[[x, y]].dropna()
            groups = []
            labels = []
            for cat, g in tmp.groupby(y):
                labels.append(str(cat))
                groups.append(g[x].values)
            bp = ax.boxplot(groups, labels=labels, patch_artist=True)
            colors = self._make_palette(len(labels))
            for patch, c in zip(bp["boxes"], colors):
                patch.set_facecolor(c)
            ax.set_xlabel(y)
            ax.set_ylabel(x)
            ax.set_title("Коробочная диаграмма по категориям")
            ax.tick_params(axis="x", labelrotation=45)
        else:
            ax.scatter(self.df[x], self.df[y], marker=self.marker, s=20)
            ax.set_xlabel(x)
            ax.set_ylabel(y)
            ax.set_title("Точечная диаграмма")

        fig.tight_layout()
        return fig

    def _redraw_graph(self):
        # при полной перерисовке сбрасываем возможность undo
        self._undo_image = None

        fig = self._make_figure()

        buf = BytesIO()
        fig.savefig(buf, format="png")
        buf.seek(0)

        self.base_image = Image.open(buf).convert("RGBA")
        self.overlay_image = self.base_image.copy()  # сюда рисуем

        self._update_canvas_image()
        self._last_fig = fig

    def _update_canvas_image(self):
        self._tk_img = ImageTk.PhotoImage(self.overlay_image)
        self.canvas.delete("all")
        self.canvas.config(scrollregion=(0, 0, self.overlay_image.width, self.overlay_image.height))
        self.canvas.create_image(0, 0, anchor="nw", image=self._tk_img)

    # --------------------- рисование мышью ---------------------
    def _inside_image(self, x: int, y: int) -> bool:
        return 0 <= x < self.overlay_image.width and 0 <= y < self.overlay_image.height

    def _on_left_down(self, event):
        if not self.draw_mode.get():
            return
        if not self._inside_image(event.x, event.y):
            return

        # начинаем новую линию — сохраняем состояние для undo
        self._line_in_progress = True
        self._line_backup = self.overlay_image.copy()

        self._draw_point(event.x, event.y)
        self._update_canvas_image()

    def _on_drag(self, event):
        if not self.draw_mode.get() or not self._line_in_progress:
            return
        if not self._inside_image(event.x, event.y):
            return
        self._draw_point(event.x, event.y)
        self._update_canvas_image()

    def _on_left_up(self, event):
        if not self.draw_mode.get():
            return
        if self._line_in_progress:
            # линия закончена — теперь можно отменять
            self._undo_image = self._line_backup
        self._line_in_progress = False
        self._line_backup = None

    def _on_right_click(self, event):
        self._exit_draw_mode()

    def _draw_point(self, x: int, y: int):
        d = ImageDraw.Draw(self.overlay_image)
        t = max(1, int(self.thickness.get()))
        # рисуем "квадратик пикселей" t x t вокруг точки
        half = t // 2
        x0, y0 = x - half, y - half
        x1, y1 = x0 + t, y0 + t
        d.rectangle([x0, y0, x1, y1], fill=self.brush_hex)

    def _on_undo(self, event=None):
        # Ctrl+Z работает только когда линия уже завершена
        if self._line_in_progress:
            return
        if self._undo_image is None:
            return
        self.overlay_image = self._undo_image
        self._undo_image = None
        self._update_canvas_image()

    # --------------------- сохранение ---------------------
    def _save(self):
        now = _dt.datetime.now()
        fname = f"graph{now:%H_%M_%S}.png"
        out = Path(__file__).resolve().parent / fname

        # сохраняем изображение с наложенным рисунком
        self.overlay_image.convert("RGB").save(out, format="PNG")
        messagebox.showinfo("Сохранено", f"График сохранён: {out.name}")


def main():
    app = DrawApp()
    app.mainloop()


if __name__ == "__main__":
    main()
