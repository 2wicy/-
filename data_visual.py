"""
data_visual.py — Задание №3 (улучшенная визуализация + выбор цветовой схемы)

Запуск:
    python data_visual.py

Добавлено:
- кнопки теперь выводятся и для категориальных столбцов
- сверху выпадающий список colormap (29 вариантов из методички)
- тип графика выбирается автоматически:
    * X==Y и столбец числовой  -> гистограмма (10 корзин)
    * X==Y и столбец категориальный -> круговая диаграмма
    * X категориальный, Y любой -> столбчатая диаграмма (кол-во по категориям X)
    * X числовой, Y категориальный -> коробочная диаграмма по категориям Y
    * иначе (оба числовые и разные) -> точечная диаграмма
"""

from __future__ import annotations

import datetime as _dt
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Tuple

import tkinter as tk
from tkinter import ttk, messagebox

import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
import numpy as np

from PIL import Image, ImageTk

import dataset


# --- ИНДИВИДУАЛИЗАЦИЯ (ОБЯЗАТЕЛЬНО ЗАПОЛНИТЕ ПОД СЕБЯ) ---
STUDENT_ID = "70214611"         # используется только для маркера в scatter (как в задании 2)
SURNAME_INITIAL = "П"           # первая буква фамилии (для выбора colormap по умолчанию)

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
    "А": "viridis",
    "Б": "plasma",
    "В": "inferno",
    "Г": "magma",
    "Д": "cividis",
    "Е": "Greys",
    "Ё": "Greys",
    "Ж": "Purples",
    "З": "Blues",
    "И": "Greens",
    "Й": "Oranges",
    "К": "Reds",
    "Л": "YlOrBr",
    "М": "YlOrRd",
    "Н": "OrRd",
    "О": "PuRd",
    "П": "RdPu",
    "Р": "BuPu",
    "С": "GnBu",
    "Т": "PuBu",
    "У": "YlGnBu",
    "Ф": "PuBuGn",
    "Х": "BuGn",
    "Ц": "YlGn",
    "Ч": "binary",
    "Ш": "gist_yarg",
    "Щ": "spring",
    "Э": "summer",
    "Ю": "autumn",
    "Я": "winter",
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


def is_categorical(series) -> bool:
    import pandas as pd
    return (pd.api.types.is_object_dtype(series)
            or pd.api.types.is_categorical_dtype(series)
            or pd.api.types.is_bool_dtype(series))


def available_columns(df) -> List[str]:
    return [c for c in df.columns if c not in EXCLUDE_COLUMNS]


class VisualApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Технологическая практика — data_visual.py")
        self.geometry("1150x760")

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

        self.cmap = tk.StringVar(value=default_cmap)
        self.x_col = tk.StringVar(value=self.cols[0])
        self.y_col = tk.StringVar(value=self.cols[1])

        self._build_ui()
        self._draw()

    def _build_ui(self):
        # Left X buttons
        left = ttk.Frame(self, padding=8)
        left.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Label(left, text="Ось X:").pack(anchor="w", pady=(0, 6))
        for c in self.cols:
            ttk.Button(left, text=c, command=lambda col=c: self._set_x(col)).pack(fill=tk.X, pady=2)

        # Main panel
        main = ttk.Frame(self, padding=8)
        main.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        top = ttk.Frame(main)
        top.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(top, text="Цветовая схема (cmap):").pack(side=tk.LEFT, padx=(0, 8))
        cmb = ttk.Combobox(top, textvariable=self.cmap, values=ALL_CMAPS, width=18, state="readonly")
        cmb.pack(side=tk.LEFT)
        cmb.bind("<<ComboboxSelected>>", lambda e: self._draw())

        self.mode_label = ttk.Label(top, text="")
        self.mode_label.pack(side=tk.RIGHT)

        self.canvas = tk.Canvas(main, width=840, height=560, bg="white", highlightthickness=1, highlightbackground="#bbb")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        bottom = ttk.Frame(main)
        bottom.pack(fill=tk.X, pady=(10, 0))

        ttk.Label(bottom, text="Ось Y:").pack(side=tk.LEFT, padx=(0, 10))
        for c in self.cols:
            ttk.Button(bottom, text=c, command=lambda col=c: self._set_y(col)).pack(side=tk.LEFT, padx=2)

        ttk.Button(bottom, text="Сохранить график", command=self._save).pack(side=tk.RIGHT)

        self.info = ttk.Label(main, text=f"Маркер scatter по STUDENT_ID: {self.marker_digit} → '{self.marker}'. "
                                        f"cmap по умолчанию: '{self.cmap.get()}'")
        self.info.pack(anchor="w", pady=(6, 0))

    def _set_x(self, col: str):
        self.x_col.set(col)
        self._draw()

    def _set_y(self, col: str):
        self.y_col.set(col)
        self._draw()

    def _make_palette(self, n: int):
        import matplotlib.cm as cm
        cmap = cm.get_cmap(self.cmap.get())
        # равномерно берём n цветов
        if n <= 1:
            return [cmap(0.6)]
        return [cmap(i / (n - 1)) for i in range(n)]

    def _plot_scatter(self, fig: Figure, ax):
        x = self.df[self.x_col.get()]
        y = self.df[self.y_col.get()]
        ax.scatter(x, y, marker=self.marker, s=20)
        ax.set_xlabel(self.x_col.get())
        ax.set_ylabel(self.y_col.get())
        ax.set_title("Точечная диаграмма")

    def _plot_hist(self, fig: Figure, ax, col: str):
        s = self.df[col].dropna()
        # 10 равных отрезков
        ax.hist(s, bins=10)
        ax.set_xlabel(col)
        ax.set_ylabel("Количество")
        ax.set_title("Гистограмма распределения (10 интервалов)")

    def _plot_pie(self, fig: Figure, ax, col: str):
        vc = self.df[col].astype("object").value_counts(dropna=False)
        labels = [str(x) for x in vc.index.tolist()]
        sizes = vc.values.tolist()
        colors = self._make_palette(len(labels))
        ax.pie(sizes, labels=labels, colors=colors, autopct="%1.1f%%", startangle=90)
        ax.set_title("Круговая диаграмма категорий")

    def _plot_bar_counts(self, fig: Figure, ax, x_col: str):
        vc = self.df[x_col].astype("object").value_counts(dropna=False).sort_index()
        labels = [str(x) for x in vc.index.tolist()]
        counts = vc.values
        colors = self._make_palette(len(labels))
        ax.bar(labels, counts, color=colors)
        ax.set_xlabel(x_col)
        ax.set_ylabel("Количество")
        ax.set_title("Столбчатая диаграмма: количество по категориям")
        ax.tick_params(axis="x", labelrotation=45)

    def _plot_box_by_category(self, fig: Figure, ax, num_col: str, cat_col: str):
        import pandas as pd
        tmp = self.df[[num_col, cat_col]].dropna()
        groups = []
        labels = []
        for cat, g in tmp.groupby(cat_col):
            labels.append(str(cat))
            groups.append(g[num_col].values)

        bp = ax.boxplot(groups, labels=labels, patch_artist=True)
        colors = self._make_palette(len(labels))
        for patch, c in zip(bp["boxes"], colors):
            patch.set_facecolor(c)

        ax.set_xlabel(cat_col)
        ax.set_ylabel(num_col)
        ax.set_title("Коробочная диаграмма по категориям")
        ax.tick_params(axis="x", labelrotation=45)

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
        # оба категориальные и разные — методичка не описывает, делаем countplot по X,
        # чтобы приложение не падало и пользователь всё равно получал визуализацию.
        return "bar"

    def _make_figure(self) -> Figure:
        fig = Figure(figsize=(7.8, 5.3), dpi=120)
        ax = fig.add_subplot(111)

        mode = self._detect_mode()
        self.mode_label.config(text=f"Тип графика: {mode}")

        x = self.x_col.get()
        y = self.y_col.get()

        if mode == "hist":
            self._plot_hist(fig, ax, x)
        elif mode == "pie":
            self._plot_pie(fig, ax, x)
        elif mode == "bar":
            self._plot_bar_counts(fig, ax, x)
        elif mode == "box":
            self._plot_box_by_category(fig, ax, x, y)
        else:
            self._plot_scatter(fig, ax)

        fig.tight_layout()
        return fig

    def _draw(self):
        fig = self._make_figure()

        buf = BytesIO()
        fig.savefig(buf, format="png")
        buf.seek(0)

        image = Image.open(buf)
        self._tk_img = ImageTk.PhotoImage(image)

        self.canvas.delete("all")
        self.canvas.config(scrollregion=(0, 0, image.width, image.height))
        self.canvas.create_image(0, 0, anchor="nw", image=self._tk_img)

        self._last_fig = fig

    def _save(self):
        now = _dt.datetime.now()
        fname = f"graph{now:%H_%M_%S}.png"
        out = Path(__file__).resolve().parent / fname
        self._last_fig.savefig(out, format="png")
        messagebox.showinfo("Сохранено", f"График сохранён: {out.name}")


def main():
    app = VisualApp()
    app.mainloop()


if __name__ == "__main__":
    main()
