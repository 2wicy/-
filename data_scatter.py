"""
data_scatter.py — Задание №2 (первичная визуализация: точечная диаграмма)

Запуск:
    python data_scatter.py

Требования:
- импортирует dataset и использует dataset.df
- GUI (tkinter) позволяет выбрать X и Y среди числовых столбцов
- строит scatter-диаграмму (matplotlib) и показывает её в tkinter.Canvas как картинку
- кнопка "Сохранить" сохраняет текущий график в файл graphHH_MM_SS.png
- стиль маркера определяется по рекурсивной сумме цифр STUDENT_ID (цифра 1..9)
"""

from __future__ import annotations

import datetime as _dt
from io import BytesIO
from pathlib import Path
from typing import List, Tuple

import tkinter as tk
from tkinter import ttk, messagebox

import matplotlib
matplotlib.use("Agg")  # рендерим в память
from matplotlib.figure import Figure

from PIL import Image, ImageTk

import dataset


# --- ИНДИВИДУАЛИЗАЦИЯ (ОБЯЗАТЕЛЬНО ЗАПОЛНИТЕ ПОД СЕБЯ) ---
STUDENT_ID = "70214611"  # <-- замените на ваш студенческий ID (только цифры)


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

EXCLUDE_COLUMNS = {"Unnamed: 0"}


def digital_root(student_id: str) -> int:
    digits = [int(ch) for ch in student_id if ch.isdigit()]
    if not digits:
        return 0
    s = sum(digits)
    while s >= 10:
        s = sum(int(ch) for ch in str(s))
    return s


def numeric_columns() -> List[str]:
    df = dataset.df
    cols: List[str] = []
    for c in df.columns:
        if c in EXCLUDE_COLUMNS:
            continue
        if df[c].dtype.kind in "if":  # int/float
            cols.append(c)
    return cols


class ScatterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Технологическая практика — data_scatter.py")
        self.geometry("1100x700")

        self.df = dataset.df
        self.num_cols = numeric_columns()
        if len(self.num_cols) < 2:
            messagebox.showerror("Ошибка", "В датасете должно быть минимум 2 числовых столбца.")
            self.destroy()
            return

        dr = digital_root(STUDENT_ID)
        self.marker_digit = dr if 1 <= dr <= 9 else 1
        self.marker = MARKER_BY_DIGIT[self.marker_digit]

        self.x_col = tk.StringVar(value=self.num_cols[0])
        self.y_col = tk.StringVar(value=self.num_cols[1])

        # Layout
        self._build_ui()
        self._draw()

    def _build_ui(self):
        # Left panel (X buttons)
        left = ttk.Frame(self, padding=8)
        left.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Label(left, text="Ось X (числовые):").pack(anchor="w", pady=(0, 6))
        for c in self.num_cols:
            b = ttk.Button(left, text=c, command=lambda col=c: self._set_x(col))
            b.pack(fill=tk.X, pady=2)

        # Right main panel
        main = ttk.Frame(self, padding=8)
        main.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Canvas area
        self.canvas = tk.Canvas(main, width=800, height=520, bg="white", highlightthickness=1, highlightbackground="#bbb")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Bottom panel (Y buttons)
        bottom = ttk.Frame(main)
        bottom.pack(fill=tk.X, pady=(10, 0))

        ttk.Label(bottom, text="Ось Y (числовые):").pack(side=tk.LEFT, padx=(0, 10))
        for c in self.num_cols:
            b = ttk.Button(bottom, text=c, command=lambda col=c: self._set_y(col))
            b.pack(side=tk.LEFT, padx=2)

        ttk.Button(bottom, text="Сохранить график", command=self._save).pack(side=tk.RIGHT)

        # Info label
        self.info = ttk.Label(main, text=f"Маркер по STUDENT_ID: {self.marker_digit} → '{self.marker}'")
        self.info.pack(anchor="w", pady=(6, 0))

    def _set_x(self, col: str):
        self.x_col.set(col)
        self._draw()

    def _set_y(self, col: str):
        self.y_col.set(col)
        self._draw()

    def _make_figure(self) -> Figure:
        fig = Figure(figsize=(7.6, 5.0), dpi=120)
        ax = fig.add_subplot(111)

        x = self.df[self.x_col.get()]
        y = self.df[self.y_col.get()]
        ax.scatter(x, y, marker=self.marker, s=20)

        ax.set_xlabel(self.x_col.get())
        ax.set_ylabel(self.y_col.get())
        ax.set_title("Точечная диаграмма")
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
    app = ScatterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
