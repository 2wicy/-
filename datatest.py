"""
datatest.py — Задание №1 (подготовка данных к работе)

Требования (кратко):
- при импорте: загрузить dataset.csv в глобальную переменную df
- при прямом запуске: вывести в консоль и записать в report.txt:
  * размерность df
  * df.info()
  * количество пропусков по столбцам
  * для счётных столбцов: среднее, медиана, стандартное отклонение
  * для категориальных столбцов: частоты значений
"""

from __future__ import annotations

import io
import sys
from pathlib import Path
from typing import Iterable, List, Tuple

import pandas as pd


# --- НАСТРОЙКИ (при необходимости скорректируйте под свой датасет) ---
DATASET_FILENAME = "dataset.csv"
REPORT_FILENAME = "report.txt"

# Столбцы, которые стоит исключить из анализа как "служебные"
EXCLUDE_COLUMNS = {"Unnamed: 0"}

# При желании можно вручную зафиксировать тип столбца (если автоматическое определение не подходит)
# COUNT_OVERRIDE = {...}  # например: {"Возраст": True, "Класс_пассажира": False}
COUNT_OVERRIDE = {}


def _digital_root_from_int(n: int) -> int:
    """Рекурсивная сумма цифр до одной цифры (1..9), для 0 вернёт 0."""
    n = abs(int(n))
    if n == 0:
        return 0
    while n >= 10:
        s = 0
        for ch in str(n):
            s += int(ch)
        n = s
    return n


def _infer_columns(df: pd.DataFrame) -> Tuple[List[str], List[str]]:
    """
    Делит столбцы на:
    - count_cols: числовые, которые по смыслу можно считать счётными
    - cat_cols: категориальные (object/category/boolean + числовые, явно переопределённые как категориальные)
    """
    cols = [c for c in df.columns if c not in EXCLUDE_COLUMNS]

    # Базово: object/category/bool -> категориальные, number -> счётные
    cat_cols: List[str] = []
    count_cols: List[str] = []

    for c in cols:
        if c in COUNT_OVERRIDE:
            (count_cols if COUNT_OVERRIDE[c] else cat_cols).append(c)
            continue

        series = df[c]
        if pd.api.types.is_bool_dtype(series) or pd.api.types.is_object_dtype(series) or pd.api.types.is_categorical_dtype(series):
            cat_cols.append(c)
        elif pd.api.types.is_numeric_dtype(series):
            # Грубая эвристика: если уникальных значений очень мало, это может быть категория.
            # Но чтобы не ошибиться, по умолчанию считаем числовые столбцы счётными.
            count_cols.append(c)
        else:
            # всё остальное — как категориальное, чтобы не падать
            cat_cols.append(c)

    return count_cols, cat_cols


class _Tee:
    """Пишет одновременно в консоль и в файл."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, data: str):
        for s in self.streams:
            s.write(data)

    def flush(self):
        for s in self.streams:
            s.flush()


def _print_header(title: str):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def _describe_numeric(df: pd.DataFrame, cols: Iterable[str]) -> str:
    buf = io.StringIO()
    print("Колонка>\tсреднее;\tмедиана;\tотклонение", file=buf)
    for c in cols:
        s = pd.to_numeric(df[c], errors="coerce")
        mean = s.mean()
        med = s.median()
        std = s.std()
        buf.write(f"{c}>\t{mean:.2f};\t{med:.2f};\t{std:.2f}\n")
    return buf.getvalue().rstrip()


def _describe_categorical(df: pd.DataFrame, cols: Iterable[str]) -> str:
    buf = io.StringIO()
    for c in cols:
        buf.write(f"\n{c}\n")
        vc = df[c].astype("object").value_counts(dropna=False)
        buf.write(str(vc))
        buf.write("\n")
    return buf.getvalue().rstrip()


# --- Загрузка данных при импорте ---
_dataset_path = Path(__file__).resolve().parent / DATASET_FILENAME
df = pd.read_csv(_dataset_path)


def main() -> None:
    count_cols, cat_cols = _infer_columns(df)

    report_path = Path(__file__).resolve().parent / REPORT_FILENAME
    with report_path.open("w", encoding="utf-8") as f:
        tee = _Tee(sys.stdout, f)
        old_stdout = sys.stdout
        try:
            sys.stdout = tee

            _print_header("Размерность датасета (строки, столбцы)")
            print(df.shape)

            _print_header("Информация о типах данных (df.info())")
            # df.info печатает в поток, поэтому используем буфер
            info_buf = io.StringIO()
            df.info(buf=info_buf)
            print(info_buf.getvalue().rstrip())

            _print_header("Количество пропусков по столбцам")
            print(df.isna().sum().to_string())

            _print_header("Счётные (числовые) столбцы: статистика (среднее/медиана/откл.)")
            if count_cols:
                print(_describe_numeric(df, count_cols))
            else:
                print("Счётные столбцы не определены.")

            _print_header("Категориальные столбцы: уникальные значения и частоты")
            if cat_cols:
                print(_describe_categorical(df, cat_cols))
            else:
                print("Категориальные столбцы не определены.")

        finally:
            sys.stdout = old_stdout


if __name__ == "__main__":
    main()
