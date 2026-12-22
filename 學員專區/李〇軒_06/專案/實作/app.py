from __future__ import annotations

import posixpath
import re
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
    calinski_harabasz_score,
    silhouette_score,
)
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier


BASE_DIR = Path(__file__).resolve().parent
REPORT_SECTIONS = (
    "報告總覽",
    "主題",
    "需求與補貨",
    "客戶經營",
    "通路與搭購",
    "方法與限制",
)
NAMED_SERIES_COLORS = {
    "灰黑白": "#68717D",
    "紅粉紫": "#B23A76",
    "藍": "#2878B5",
    "棕米": "#9A6B3F",
    "綠": "#3B8A4A",
    "黃橙": "#D98B18",
    "冷色": "#2878B5",
    "暖色": "#E67E22",
    "中性": "#707782",
    "累計占比": "#58636E",
}
NAMED_HEATMAP_PALETTES = {
    "灰黑白": ["#F1F3F5", "#9AA3AD", "#303943"],
    "紅粉紫": ["#FCE4EC", "#DE6A9E", "#70255F"],
    "藍": ["#E1F2FF", "#4A9BD0", "#164A75"],
    "棕米": ["#FFF1D6", "#C7954A", "#69431E"],
    "綠": ["#E5F4DD", "#70AA62", "#24553A"],
    "黃橙": ["#FFF7CC", "#F2B844", "#B85C0A"],
}

XML_NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pkg": "http://schemas.openxmlformats.org/package/2006/relationships",
}
DATE_COLUMN_HINTS = ("日期", "首購日", "修正日期", "原日期", "年月")
PUBLIC_DATA_SOURCES = {
    "monthly_sales.csv": ("題目一_月淨銷量", None),
    "clean_sales.csv": ("題目一_清理後明細", None),
    "replenishment.csv": ("題目一_補貨配置", None),
    "feature_importance.csv": ("題目一_特徵重要性", None),
    "forecast.csv": ("01_補貨配置工具", "月預測"),
    "backtest.csv": ("01_補貨配置工具", "回測結果"),
    "transaction_detail.csv": ("04_異動明細", None),
    "customer_first_purchase.csv": ("04_客戶首購表", None),
    "customer_segments.csv": ("03_客戶分群K6標籤", None),
}


def _column_index(cell_reference: str) -> int:
    letters = re.match(r"[A-Z]+", cell_reference)
    if letters is None:
        return 0
    result = 0
    for character in letters.group():
        result = result * 26 + ord(character) - ord("A") + 1
    return result - 1


def _excel_serial_date(value: str) -> datetime | None:
    try:
        serial = float(value)
    except ValueError:
        return None
    if serial < 0:
        return None
    return datetime(1899, 12, 30) + timedelta(days=serial)


def _date_style_indexes(archive: zipfile.ZipFile) -> set[int]:
    if "xl/styles.xml" not in archive.namelist():
        return set()
    styles = ET.fromstring(archive.read("xl/styles.xml"))
    custom_formats = {
        int(item.attrib["numFmtId"]): item.attrib.get("formatCode", "")
        for item in styles.findall("main:numFmts/main:numFmt", XML_NS)
    }
    date_indexes: set[int] = set()
    cell_formats = styles.find("main:cellXfs", XML_NS)
    if cell_formats is None:
        return date_indexes
    builtin_date_formats = set(range(14, 23)) | {45, 46, 47}
    for index, cell_format in enumerate(cell_formats):
        number_format = int(cell_format.attrib.get("numFmtId", "0"))
        format_code = custom_formats.get(number_format, "")
        if number_format in builtin_date_formats or re.search(
            r"(?<!\\)[ymdhis]", format_code, flags=re.IGNORECASE
        ):
            date_indexes.add(index)
    return date_indexes


def _workbook_parts(archive: zipfile.ZipFile) -> tuple[list[tuple[str, str]], list[str]]:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    targets = {
        relationship.attrib["Id"]: relationship.attrib["Target"]
        for relationship in relationships
    }
    sheets: list[tuple[str, str]] = []
    for sheet in workbook.findall("main:sheets/main:sheet", XML_NS):
        relationship_id = sheet.attrib[f"{{{XML_NS['rel']}}}id"]
        target = targets[relationship_id]
        if target.startswith("/"):
            part = target.lstrip("/")
        else:
            part = posixpath.normpath(posixpath.join("xl", target))
        sheets.append((sheet.attrib["name"], part))

    shared_strings: list[str] = []
    if "xl/sharedStrings.xml" in archive.namelist():
        shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
        shared_strings = [
            "".join(text.text or "" for text in item.findall(".//main:t", XML_NS))
            for item in shared_root.findall("main:si", XML_NS)
        ]
    return sheets, shared_strings


def _cell_value(
    cell: ET.Element,
    shared_strings: list[str],
    date_styles: set[int],
) -> Any:
    cell_type = cell.attrib.get("t", "")
    value_node = cell.find("main:v", XML_NS)
    if cell_type == "inlineStr":
        inline = cell.find("main:is", XML_NS)
        if inline is None:
            return ""
        return "".join(text.text or "" for text in inline.findall(".//main:t", XML_NS))
    if value_node is None or value_node.text is None:
        return ""
    value = value_node.text
    if cell_type == "s":
        return shared_strings[int(value)]
    if cell_type == "b":
        return value == "1"
    if cell_type in ("str", "e"):
        return value

    try:
        number = float(value)
    except ValueError:
        return value
    if cell.attrib.get("s", "").isdigit() and int(cell.attrib["s"]) in date_styles:
        converted = _excel_serial_date(value)
        if converted is not None:
            return converted
    return int(number) if number.is_integer() else number


def _unique_headers(values: list[Any]) -> list[str]:
    headers: list[str] = []
    seen: dict[str, int] = {}
    for index, value in enumerate(values):
        name = str(value).strip() if value is not None else ""
        if not name or name.lower().startswith("unnamed:"):
            name = f"欄位_{index + 1}"
        occurrence = seen.get(name, 0)
        seen[name] = occurrence + 1
        headers.append(name if occurrence == 0 else f"{name}_{occurrence + 1}")
    return headers


@st.cache_data(show_spinner="正在讀取活頁簿工作表…")
def list_excel_sheets(path: str, modified_ns: int, file_size: int) -> list[str]:
    del modified_ns, file_size
    with zipfile.ZipFile(path) as archive:
        sheets, _ = _workbook_parts(archive)
    return [name for name, _ in sheets]


@st.cache_data(show_spinner="正在讀取 Excel 資料…")
def read_excel_sheet(
    path: str,
    sheet_name: str,
    modified_ns: int,
    file_size: int,
) -> pd.DataFrame:
    del modified_ns, file_size
    with zipfile.ZipFile(path) as archive:
        sheets, shared_strings = _workbook_parts(archive)
        sheet_parts = dict(sheets)
        if sheet_name not in sheet_parts:
            raise ValueError(f"活頁簿中找不到工作表：{sheet_name}")
        date_styles = _date_style_indexes(archive)
        sheet_root = ET.fromstring(archive.read(sheet_parts[sheet_name]))

    rows: list[list[Any]] = []
    for row_node in sheet_root.findall(".//main:sheetData/main:row", XML_NS):
        cells = row_node.findall("main:c", XML_NS)
        if not cells:
            rows.append([])
            continue
        last_column = max(_column_index(cell.attrib.get("r", "")) for cell in cells)
        values: list[Any] = [""] * (last_column + 1)
        for cell in cells:
            values[_column_index(cell.attrib.get("r", ""))] = _cell_value(
                cell, shared_strings, date_styles
            )
        rows.append(values)

    nonempty_rows = [
        (index, row)
        for index, row in enumerate(rows[:20])
        if any(value != "" for value in row)
    ]
    if not nonempty_rows:
        return pd.DataFrame()
    header_index, header_row = max(
        nonempty_rows,
        key=lambda item: (sum(value != "" for value in item[1]), -item[0]),
    )
    headers = _unique_headers(header_row)
    records: list[list[Any]] = []
    for row in rows[header_index + 1 :]:
        padded = row[: len(headers)] + [""] * max(0, len(headers) - len(row))
        record = padded[: len(headers)]
        if any(value != "" for value in record):
            records.append(record)
    data = pd.DataFrame(records, columns=headers)
    for column in data.columns:
        if pd.api.types.is_datetime64_any_dtype(data[column]):
            continue
        values = data[column].replace("", pd.NA)
        numeric_values = pd.to_numeric(values, errors="coerce")
        nonempty_count = int(values.notna().sum())
        if nonempty_count and numeric_values.notna().sum() >= nonempty_count * 0.8:
            data[column] = numeric_values
        else:
            data[column] = values
    return data


@st.cache_data(show_spinner="正在讀取 CSV 資料…")
def read_csv_file(path: str, modified_ns: int, file_size: int) -> tuple[pd.DataFrame, str]:
    del modified_ns, file_size
    raw_bytes = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp950", "big5"):
        try:
            content = raw_bytes.decode(encoding)
            return pd.read_csv(pd.io.common.StringIO(content)), encoding
        except UnicodeDecodeError:
            continue
    raise UnicodeError(
        f"無法安全判斷 {Path(path).name} 的文字編碼；支援 UTF-8、UTF-8 BOM、CP950 與 Big5。"
    )


@st.cache_data(show_spinner="正在讀取資料包…")
def read_csv_archive_member(
    path: str,
    member: str,
    modified_ns: int,
    file_size: int,
) -> tuple[pd.DataFrame, str]:
    del modified_ns, file_size
    with zipfile.ZipFile(path) as archive:
        raw_bytes = archive.read(member)
    for encoding in ("utf-8-sig", "utf-8", "cp950", "big5"):
        try:
            content = raw_bytes.decode(encoding)
            return pd.read_csv(pd.io.common.StringIO(content)), encoding
        except UnicodeDecodeError:
            continue
    raise UnicodeError(
        f"無法安全判斷資料包成員 {Path(member).name} 的文字編碼；"
        "支援 UTF-8、UTF-8 BOM、CP950 與 Big5。"
    )


def _parse_date_columns(data: pd.DataFrame) -> pd.DataFrame:
    result = data.copy()
    for column in result.columns:
        if (
            not any(hint in str(column) for hint in DATE_COLUMN_HINTS)
            or pd.api.types.is_numeric_dtype(result[column])
        ):
            continue
        converted = pd.to_datetime(result[column], errors="coerce")
        if converted.notna().sum() >= max(1, int(len(result) * 0.2)):
            result[column] = converted
    return result


def _source_items() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for path in sorted(BASE_DIR.iterdir(), key=lambda item: item.name.casefold()):
        if not path.is_file():
            continue
        stat = path.stat()
        if path.name == "sample_data.zip":
            with zipfile.ZipFile(path) as archive:
                for member in archive.namelist():
                    source = PUBLIC_DATA_SOURCES.get(Path(member).name)
                    if source is None or member != Path(member).name:
                        continue
                    source_name, sheet_name = source
                    items.append(
                        {
                            "label": Path(member).name,
                            "path": path,
                            "archive_member": member,
                            "source_name": source_name,
                            "sheet": sheet_name,
                            "modified_ns": stat.st_mtime_ns,
                            "size": stat.st_size,
                        }
                    )
            continue
        if path.suffix.lower() not in {".csv", ".xlsx"}:
            continue
        if path.suffix.lower() == ".csv":
            items.append(
                {
                    "label": path.name,
                    "path": path,
                    "sheet": None,
                    "modified_ns": stat.st_mtime_ns,
                    "size": stat.st_size,
                }
            )
            continue
        for sheet_name in list_excel_sheets(str(path), stat.st_mtime_ns, stat.st_size):
            items.append(
                {
                    "label": f"{path.name}｜{sheet_name}",
                    "path": path,
                    "sheet": sheet_name,
                    "modified_ns": stat.st_mtime_ns,
                    "size": stat.st_size,
                }
            )
    return items


def _load_item(item: dict[str, Any]) -> tuple[pd.DataFrame, str]:
    path: Path = item["path"]
    if "archive_member" in item:
        frame, encoding = read_csv_archive_member(
            str(path),
            item["archive_member"],
            item["modified_ns"],
            item["size"],
        )
        return _parse_date_columns(frame), encoding
    if item["sheet"] is None:
        frame, encoding = read_csv_file(
            str(path), item["modified_ns"], item["size"]
        )
        return _parse_date_columns(frame), encoding
    frame = read_excel_sheet(
        str(path),
        item["sheet"],
        item["modified_ns"],
        item["size"],
    )
    return _parse_date_columns(frame), "Excel 工作表"


def _find_data(
    items: list[dict[str, Any]],
    filename_fragment: str,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    item = next(
        (
            candidate
            for candidate in items
            if filename_fragment
            in candidate.get("source_name", candidate["path"].name)
            and candidate["sheet"] == sheet_name
        ),
        None,
    )
    if item is None:
        return pd.DataFrame()
    return _load_item(item)[0]


def _echarts_lines(
    data: pd.DataFrame,
    x_column: str,
    value_columns: list[str],
    *,
    alt: str,
    title: str | None = None,
    x_type: str = "category",
    percent: bool = False,
    x_min: float | None = None,
    x_max: float | None = None,
    series_colors: dict[str, str] | None = None,
) -> None:
    if data.empty or x_column not in data:
        st.info("目前沒有足夠的資料可繪製這張圖。")
        return
    valid_columns = [column for column in value_columns if column in data]
    if not valid_columns:
        st.info("目前資料缺少可繪製的數值欄位。")
        return
    chart_data = data[[x_column, *valid_columns]].copy()
    if x_type == "value":
        chart_data[x_column] = pd.to_numeric(chart_data[x_column], errors="coerce")
    else:
        chart_data[x_column] = chart_data[x_column].astype(str)
    if percent:
        chart_data[valid_columns] = chart_data[valid_columns].apply(
            pd.to_numeric, errors="coerce"
        ) * 100
    options: dict[str, Any] = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "cross"}},
        "legend": {"type": "scroll"},
        "dataset": {"source": chart_data},
        "xAxis": {
            "type": x_type,
            "name": str(x_column),
            **({"min": x_min} if x_min is not None else {}),
            **({"max": x_max} if x_max is not None else {}),
        },
        "yAxis": {
            "type": "value",
            "axisLabel": {"formatter": "{value}%" if percent else "{value}"},
        },
        "series": [
            {
                "name": str(column),
                "type": "line",
                "showSymbol": len(chart_data) < 70,
                "connectNulls": False,
                "encode": {"x": x_column, "y": column},
                **(
                    {
                        "lineStyle": {"color": series_colors[str(column)]},
                        "itemStyle": {"color": series_colors[str(column)]},
                    }
                    if series_colors and str(column) in series_colors
                    else {}
                ),
            }
            for column in valid_columns
        ],
        "dataZoom": [{"type": "inside"}, {"type": "slider"}]
        if len(chart_data) > 24
        else [],
    }
    if title:
        options["title"] = {"text": title}
    st.echarts_chart(options, alt=alt)


def _echarts_bars(
    data: pd.DataFrame,
    category_column: str,
    value_columns: list[str],
    *,
    alt: str,
    horizontal: bool = False,
    stack: str | None = None,
    percent: bool = False,
    series_colors: dict[str, str] | None = None,
    color_column: str | None = None,
    item_color_column: str | None = None,
    category_inverse: bool = False,
) -> None:
    if data.empty or category_column not in data:
        st.info("目前沒有足夠的資料可繪製這張圖。")
        return
    valid_columns = [
        column for column in value_columns if column in data and column != category_column
    ]
    if not valid_columns:
        st.info("目前資料缺少可繪製的數值欄位。")
        return
    if color_column is not None and (
        color_column not in data or len(valid_columns) != 1
    ):
        st.error("依分類著色需要一個有效的色系欄位與單一數值欄位。")
        return
    if item_color_column is not None and (
        item_color_column not in data
        or len(valid_columns) != 1
        or color_column is not None
    ):
        st.error("逐項著色需要一個有效的色系欄位與單一數值欄位。")
        return
    selected_columns = [category_column, *valid_columns]
    if color_column is not None:
        selected_columns.insert(1, color_column)
    if item_color_column is not None:
        selected_columns.insert(1, item_color_column)
    chart_data = data[selected_columns].copy()
    chart_data[category_column] = chart_data[category_column].astype(str)
    if stack or percent:
        chart_data[valid_columns] = chart_data[valid_columns].apply(
            pd.to_numeric, errors="coerce"
        ) * 100
    percent_axis = stack is not None or percent
    datasets: list[dict[str, Any]] = [{"source": chart_data}]
    if color_column is not None:
        color_categories = chart_data[color_column].dropna().astype(str).unique()
        datasets.extend(
            {
                "fromDatasetIndex": 0,
                "transform": {
                    "type": "filter",
                    "config": {"dimension": color_column, "=": color_category},
                },
            }
            for color_category in color_categories
        )
        value_column = valid_columns[0]
        series = [
            {
                "name": color_category,
                "type": "bar",
                "datasetIndex": index + 1,
                "encode": (
                    {"x": value_column, "y": category_column}
                    if horizontal
                    else {"x": category_column, "y": value_column}
                ),
                "itemStyle": {
                    "color": (series_colors or {}).get(
                        color_category, "#68717D"
                    )
                },
            }
            for index, color_category in enumerate(color_categories)
        ]
    elif item_color_column is not None:
        value_column = valid_columns[0]
        series = [
            {
                "name": str(value_column),
                "type": "bar",
                "encode": (
                    {
                        "x": value_column,
                        "y": category_column,
                        "tooltip": [category_column, value_column, item_color_column],
                    }
                    if horizontal
                    else {
                        "x": category_column,
                        "y": value_column,
                        "tooltip": [category_column, value_column, item_color_column],
                    }
                ),
            }
        ]
    else:
        series = [
            {
                "name": str(column),
                "type": "bar",
                "encode": (
                    {"x": column, "y": category_column}
                    if horizontal
                    else {"x": category_column, "y": column}
                ),
                **({"stack": stack} if stack else {}),
                **(
                    {"itemStyle": {"color": series_colors[str(column)]}}
                    if series_colors and str(column) in series_colors
                    else {}
                ),
            }
            for column in valid_columns
        ]
    options: dict[str, Any] = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"type": "scroll"}
        if len(valid_columns) > 1 or color_column is not None
        else {},
        "dataset": datasets if color_column is not None else datasets[0],
        "xAxis": {
            "type": "value" if horizontal else "category",
            "axisLabel": {"formatter": "{value}%"}
            if horizontal and percent_axis
            else {},
        },
        "yAxis": {
            "type": "category" if horizontal else "value",
            **(
                {"inverse": True}
                if horizontal and category_inverse
                else {}
            ),
            "axisLabel": {"formatter": "{value}%"}
            if not horizontal and percent_axis
            else {},
        },
        "series": series,
    }
    if item_color_column is not None:
        categories = chart_data[item_color_column].dropna().astype(str).unique()
        options["visualMap"] = {
            "type": "piecewise",
            "show": False,
            "dimension": selected_columns.index(item_color_column),
            "seriesIndex": 0,
            "pieces": [
                {
                    "value": category,
                    "color": (series_colors or {}).get(category, "#68717D"),
                }
                for category in categories
            ],
        }
    st.echarts_chart(
        options,
        height=60 + 24 * len(chart_data) if horizontal else 360,
        alt=alt,
    )


def _echarts_heatmap(
    data: pd.DataFrame,
    x_column: str,
    y_column: str,
    value_column: str,
    *,
    alt: str,
    palette: list[str] | None = None,
    percent: bool = False,
    category_palettes: dict[str, list[str]] | None = None,
    palette_column: str | None = None,
    x_categories: list[str] | None = None,
) -> None:
    if data.empty or not {x_column, y_column, value_column}.issubset(data.columns):
        st.info("目前沒有足夠的資料可繪製熱力圖。")
        return
    chart_data = data[[x_column, y_column, value_column]].copy()
    chart_data[x_column] = chart_data[x_column].astype(str)
    chart_data[y_column] = chart_data[y_column].astype(str)
    display_value_column = f"{value_column}（%）" if percent else value_column
    chart_data[value_column] = pd.to_numeric(
        chart_data[value_column], errors="coerce"
    )
    if percent:
        chart_data[value_column] = chart_data[value_column] * 100
        chart_data = chart_data.rename(columns={value_column: display_value_column})
    value_column = display_value_column
    chart_data = chart_data.dropna(subset=[value_column])
    if chart_data.empty:
        st.info("目前沒有有效數值可繪製熱力圖。")
        return
    minimum = float(chart_data[value_column].min())
    maximum = float(chart_data[value_column].max())
    if category_palettes:
        if palette_column is None:
            palette_column = next(
                (
                    column
                    for column in (x_column, y_column)
                    if chart_data[column].isin(category_palettes).any()
                ),
                None,
            )
        if palette_column not in {x_column, y_column}:
            st.error("命名色階欄位必須是熱力圖的 X 或 Y 分類欄位。")
            return
        categories = chart_data[palette_column].drop_duplicates().tolist()
        known_categories = [
            category for category in categories if category in category_palettes
        ]
        if not known_categories:
            st.error(f"{y_column} 沒有可套用命名色階的分類。")
            return
        datasets: list[dict[str, Any]] = [{"source": chart_data}]
        datasets.extend(
            {
                "fromDatasetIndex": 0,
                "transform": {
                    "type": "filter",
                    "config": {"dimension": palette_column, "=": category},
                },
            }
            for category in known_categories
        )
        visual_maps = [
            {
                "show": False,
                "min": minimum,
                "max": maximum if maximum > minimum else minimum + 1,
                "dimension": 2,
                "seriesIndex": index,
                "inRange": {"color": category_palettes[category]},
            }
            for index, category in enumerate(known_categories)
        ]
        options = {
            "tooltip": {"trigger": "item"},
            "dataset": datasets,
            "xAxis": {
                "type": "category",
                "name": str(x_column),
                **(
                    {"data": x_categories}
                    if x_categories is not None
                    else {"data": known_categories}
                    if palette_column == x_column
                    else {}
                ),
                "splitArea": {"show": True},
            },
            "yAxis": {
                "type": "category",
                "name": str(y_column),
                **(
                    {"data": known_categories}
                    if palette_column == y_column
                    else {}
                ),
                "splitArea": {"show": True},
            },
            "visualMap": visual_maps,
            "series": [
                {
                    "name": category,
                    "type": "heatmap",
                    "datasetIndex": index + 1,
                    "encode": {
                        "x": x_column,
                        "y": y_column,
                        "value": value_column,
                        "tooltip": [x_column, y_column, value_column],
                    },
                }
                for index, category in enumerate(known_categories)
            ],
        }
        st.echarts_chart(options, height=440, alt=alt)
        return
    options = {
        "tooltip": {"position": "top"},
        "dataset": {"source": chart_data},
        "xAxis": {
            "type": "category",
            "name": str(x_column),
            **({"data": x_categories} if x_categories is not None else {}),
            "splitArea": {"show": True},
        },
        "yAxis": {"type": "category", "name": str(y_column), "splitArea": {"show": True}},
        "visualMap": {
            "min": minimum,
            "max": maximum if maximum > minimum else minimum + 1,
            "calculable": True,
            "orient": "horizontal",
            "left": "center",
            "bottom": 0,
            "inRange": {"color": palette or ["#FDF1EF", "#E0605A", "#7A1414"]},
        },
        "series": [
            {
                "type": "heatmap",
                "encode": {
                    "x": x_column,
                    "y": y_column,
                    "value": value_column,
                    "tooltip": [x_column, y_column, value_column],
                },
                "emphasis": {"itemStyle": {"shadowBlur": 8, "shadowColor": "rgba(0,0,0,0.35)"}},
            }
        ],
    }
    st.echarts_chart(options, height=440, alt=alt)


def _eligible_clean_sales(data: pd.DataFrame) -> pd.DataFrame:
    if data.empty or "銷量" not in data:
        return pd.DataFrame()
    result = data.copy()
    if "計入淨銷量" in result:
        included = result["計入淨銷量"].astype(str).str.casefold()
        result = result[included.isin({"true", "1", "yes", "是"})]
    result["銷量"] = pd.to_numeric(result["銷量"], errors="coerce")
    result = result.dropna(subset=["銷量"])
    if "年月" in result:
        result["年月"] = pd.to_datetime(result["年月"], errors="coerce")
    elif "日期" in result:
        result["日期"] = pd.to_datetime(result["日期"], errors="coerce")
        result["年月"] = result["日期"].dt.to_period("M").dt.to_timestamp()
    return result


def _make_month_heatmap(monthly: pd.DataFrame) -> pd.DataFrame:
    if monthly.empty or not {"年月", "淨銷量"}.issubset(monthly.columns):
        return pd.DataFrame()
    result = monthly[["年月", "淨銷量"]].copy()
    result["年月"] = pd.to_datetime(result["年月"], errors="coerce")
    result["淨銷量"] = pd.to_numeric(result["淨銷量"], errors="coerce")
    result = result.dropna(subset=["年月", "淨銷量"])
    result["年度"] = result["年月"].dt.year.astype(str)
    result["月份"] = result["年月"].dt.month.map(lambda month: f"{month:02d}月")
    return result.rename(columns={"淨銷量": "月淨銷量"})


def _make_seasonality(data: pd.DataFrame) -> pd.DataFrame:
    sales = _eligible_clean_sales(data)
    if sales.empty or "年月" not in sales:
        return pd.DataFrame()
    color_group_column = "色群" if "色群" in sales else "色系"
    if color_group_column not in sales:
        return pd.DataFrame()
    sales = sales.dropna(subset=["年月"])
    sales["年度"] = sales["年月"].dt.year
    sales["月份"] = sales["年月"].dt.month
    sales = sales[sales["年度"].between(2017, 2025)]
    if sales.empty:
        return pd.DataFrame()
    grouped = (
        sales.groupby([color_group_column, "月份"], as_index=False, dropna=True)["銷量"]
        .mean()
        .rename(columns={"銷量": "月平均銷量"})
    )
    if color_group_column != "色系":
        grouped = grouped.rename(columns={color_group_column: "色系"})
    baselines = grouped.groupby("色系")["月平均銷量"].transform("mean")
    grouped["月份指數"] = grouped["月平均銷量"].div(baselines.where(baselines != 0))
    grouped["月份"] = grouped["月份"].map(lambda month: f"{month:02d}月")
    return grouped


def _make_yearly_shares(data: pd.DataFrame) -> pd.DataFrame:
    sales = _eligible_clean_sales(data)
    if sales.empty or "色群" not in sales or "年月" not in sales:
        return pd.DataFrame()
    sales["年度"] = sales["年月"].dt.year
    sales = sales[sales["年度"].between(2017, 2026)]
    summary = sales.groupby(["年度", "色群"], as_index=False)["銷量"].sum()
    summary["占比"] = summary["銷量"].div(
        summary.groupby("年度")["銷量"].transform("sum").replace(0, pd.NA)
    )
    return summary.pivot(index="年度", columns="色群", values="占比").fillna(0).reset_index()


def _make_color_ranking(data: pd.DataFrame) -> pd.DataFrame:
    sales = _eligible_clean_sales(data)
    if sales.empty or "色號" not in sales:
        return pd.DataFrame()
    sales["色號"] = sales["色號"].astype("string").str.strip()
    sales = sales[sales["色號"].notna() & sales["色號"].ne("")]
    if sales.empty:
        return pd.DataFrame()

    def most_common_value(values: pd.Series) -> str:
        counts = values.dropna().astype(str).str.strip()
        counts = counts[counts.ne("")].value_counts()
        return str(counts.index[0]) if not counts.empty else ""

    aggregations: dict[str, tuple[str, Any]] = {"銷量": ("銷量", "sum")}
    for column in ("色名", "色系"):
        if column in sales:
            aggregations[column] = (column, most_common_value)
    result = (
        sales.groupby("色號", as_index=False)
        .agg(**aggregations)
        .sort_values(["銷量", "色號"], ascending=[False, True])
        .reset_index(drop=True)
    )
    if "色名" in result:
        result["圖表色號"] = result["色名"].where(
            result["色名"].ne(""), result["色號"]
        ) + "｜" + result["色號"]
    else:
        result["圖表色號"] = result["色號"]
    result["累計占比"] = result["銷量"].cumsum() / result["銷量"].sum()
    return result.head(20)


def _customer_features(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    features = [
        "首購支數",
        "首購含白色93",
        "首購主色群",
        "首購通路群組",
    ]
    required = [*features, "回購12M"]
    missing = [column for column in required if column not in data.columns]
    if missing:
        raise ValueError(f"客戶資料缺少必要欄位：{', '.join(missing)}")
    eligible_data = data
    if "首購日" in data:
        first_purchase = pd.to_datetime(data["首購日"], errors="coerce")
        eligible_data = data.loc[
            first_purchase.notna() & first_purchase.le(pd.Timestamp("2025-11-20"))
        ]
    model_data = eligible_data[required].copy()
    model_data["回購12M"] = pd.to_numeric(model_data["回購12M"], errors="coerce")
    model_data = model_data.dropna(subset=["回購12M"])
    labels = model_data.pop("回購12M").astype(int)
    model_data["首購支數"] = pd.to_numeric(
        model_data["首購支數"], errors="coerce"
    )
    model_data["首購含白色93"] = pd.to_numeric(
        model_data["首購含白色93"], errors="coerce"
    )
    model_data = model_data.dropna()
    labels = labels.loc[model_data.index]
    return model_data, labels


@st.cache_data(show_spinner="正在以分層交叉驗證計算 AUC 與 ROC…")
def _evaluate_repurchase(data: pd.DataFrame) -> dict[str, Any]:
    features, labels = _customer_features(data)
    if labels.nunique() != 2 or labels.value_counts().min() < 5:
        raise ValueError("有效回購標籤需同時包含正、負類，且每類至少 5 筆。")

    numeric_features = ["首購支數", "首購含白色93"]
    categorical_features = ["首購主色群", "首購通路群組"]
    preprocessing = ColumnTransformer(
        [
            ("numeric", StandardScaler(), numeric_features),
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore"),
                categorical_features,
            ),
        ]
    )
    models = {
        "邏輯迴歸": LogisticRegression(
            class_weight="balanced",
            max_iter=2000,
            random_state=42,
        ),
        "決策樹": DecisionTreeClassifier(
            class_weight="balanced",
            min_samples_leaf=12,
            random_state=42,
        ),
        "隨機森林": RandomForestClassifier(
            n_estimators=250,
            max_depth=4,
            max_features=0.5,
            min_samples_leaf=3,
            min_samples_split=20,
            class_weight="balanced",
            random_state=42,
            n_jobs=1,
        ),
    }
    splitter = RepeatedStratifiedKFold(
        n_splits=5,
        n_repeats=3,
        random_state=42,
    )
    outputs: dict[str, Any] = {
        "labels": labels.to_numpy(),
        "sample_size": len(labels),
        "models": {},
    }
    split_indices = list(splitter.split(features, labels))
    for model_name, estimator in models.items():
        repeat_predictions = np.zeros((3, len(features)), dtype=float)
        fold_aucs: list[float] = []
        importance_by_fold: list[np.ndarray] = []
        for split_index, (train_indices, test_indices) in enumerate(split_indices):
            pipeline = make_pipeline(preprocessing, estimator)
            x_train = features.iloc[train_indices]
            x_test = features.iloc[test_indices]
            y_train = labels.iloc[train_indices]
            y_test = labels.iloc[test_indices]
            pipeline.fit(x_train, y_train)
            probabilities = pipeline.predict_proba(x_test)[:, 1]
            repeat_index = split_index // 5
            repeat_predictions[repeat_index, test_indices] = probabilities
            fold_aucs.append(roc_auc_score(y_test, probabilities))
            if model_name == "隨機森林":
                permutation = permutation_importance(
                    pipeline,
                    x_test,
                    y_test,
                    scoring="roc_auc",
                    n_repeats=3,
                    random_state=42 + split_index,
                    n_jobs=1,
                )
                importance_by_fold.append(permutation.importances_mean)

        mean_probabilities = repeat_predictions.mean(axis=0)
        false_positive, true_positive, _ = roc_curve(labels, mean_probabilities)
        outputs["models"][model_name] = {
            "probabilities": mean_probabilities,
            "fpr": false_positive,
            "tpr": true_positive,
            "fold_auc_mean": float(np.mean(fold_aucs)),
            "fold_auc_std": float(np.std(fold_aucs, ddof=1)),
            "oof_auc": float(roc_auc_score(labels, mean_probabilities)),
            "accuracy": float(accuracy_score(labels, mean_probabilities >= 0.5)),
            "precision": float(
                precision_score(labels, mean_probabilities >= 0.5, zero_division=0)
            ),
            "recall": float(
                recall_score(labels, mean_probabilities >= 0.5, zero_division=0)
            ),
            "f1": float(f1_score(labels, mean_probabilities >= 0.5, zero_division=0)),
            "confusion": confusion_matrix(
                labels, mean_probabilities >= 0.5, labels=[0, 1]
            ),
            "importance": np.mean(importance_by_fold, axis=0)
            if importance_by_fold
            else np.zeros(len(features.columns)),
            "importance_std": np.std(importance_by_fold, axis=0)
            if importance_by_fold
            else np.zeros(len(features.columns)),
        }
    outputs["feature_names"] = list(features.columns)
    return outputs


@st.cache_data(show_spinner="正在比較 K=3 至 K=8 的分群指標…")
def _cluster_diagnostics(data: pd.DataFrame) -> pd.DataFrame:
    features = pd.DataFrame(index=data.index)
    numeric_columns = [
        "首購支數",
        "首購含白色93",
        "首購冷色支數",
        "首購暖色支數",
    ]
    if not set(numeric_columns).issubset(data.columns):
        return pd.DataFrame()
    for column in numeric_columns:
        features[column] = pd.to_numeric(data[column], errors="coerce")
    features["首購支數"] = features["首購支數"].clip(upper=5)
    color_total = features["首購冷色支數"] + features["首購暖色支數"]
    features["冷色占比"] = features["首購冷色支數"].div(color_total.where(color_total != 0))
    features["暖色占比"] = features["首購暖色支數"].div(color_total.where(color_total != 0))
    features = features[["首購支數", "首購含白色93", "冷色占比", "暖色占比"]].dropna()
    if len(features) < 9:
        return pd.DataFrame()
    scaled = MinMaxScaler().fit_transform(features)
    results = []
    for cluster_count in range(3, 9):
        labels = KMeans(
            n_clusters=cluster_count,
            n_init=20,
            random_state=42,
        ).fit_predict(scaled)
        results.append(
            {
                "群數": cluster_count,
                "CH 指數": calinski_harabasz_score(scaled, labels),
                "輪廓係數": silhouette_score(
                    scaled,
                    labels,
                    sample_size=min(1000, len(scaled)),
                    random_state=42,
                ),
            }
        )
    return pd.DataFrame(results)


def _render_repurchase_charts(
    customer_data: pd.DataFrame,
    cluster_data: pd.DataFrame,
) -> None:
    if customer_data.empty:
        st.warning("找不到合成客戶資料，請確認 sample_data.zip 包含 customer_first_purchase.csv。")
        return
    overview_tab, roc_tab, factors_tab = st.tabs(
        ["誰會回來？", "回購分數可信嗎？", "哪些訊號相關？"],
        on_change="rerun",
    )
    evaluation: dict[str, Any] = {}
    if roc_tab.open or factors_tab.open:
        try:
            evaluation = _evaluate_repurchase(customer_data)
        except ValueError as error:
            st.error(f"無法計算回購模型：{error}")
            return

    if overview_tab.open:
        with overview_tab:
            if not cluster_data.empty and {"客戶代碼", "群名", "回購12M"}.issubset(
                cluster_data.columns
            ):
                segment = cluster_data.copy()
                segment["回購12M"] = pd.to_numeric(
                    segment["回購12M"], errors="coerce"
                )
                segment = segment.dropna(subset=["回購12M"])
                segment_summary = (
                    segment.groupby("群名", as_index=False)
                    .agg(客戶數=("客戶代碼", "count"), 回購率=("回購12M", "mean"))
                    .sort_values("回購率", ascending=False)
                )
                col1, col2 = st.columns(2)
                with col1:
                    st.subheader("六群客戶回購率")
                    _echarts_bars(
                        segment_summary,
                        "群名",
                        ["回購率"],
                        alt="六群客戶一年內回購率，最高群與最低群清楚呈現",
                        horizontal=True,
                        percent=True,
                    )
                with col2:
                    st.subheader("各群客戶數")
                    _echarts_bars(
                        segment_summary.sort_values("客戶數", ascending=False),
                        "群名",
                        ["客戶數"],
                        alt="六群客戶人數比較",
                        horizontal=True,
                    )
                st.caption(
                    f"分群資料 {len(segment):,} 人；回購比例以各群標籤平均計算。"
                )

            if "首購含白色93" in customer_data and "回購12M" in customer_data:
                white = customer_data.copy()
                white["首購含白色93"] = pd.to_numeric(
                    white["首購含白色93"], errors="coerce"
                )
                white["回購12M"] = pd.to_numeric(white["回購12M"], errors="coerce")
                if "首購通路群組" in white:
                    summary = (
                        white.groupby(
                            ["首購通路群組", "首購含白色93"], as_index=False
                        )
                        .agg(人數=("回購12M", "size"), 回購率=("回購12M", "mean"))
                        .dropna()
                    )
                    summary["白93狀態"] = summary["首購含白色93"].map(
                        {0: "未買白93", 1: "含白93"}
                    )
                    summary["通路"] = summary["首購通路群組"].astype(str)
                    summary["系列"] = summary["通路"] + "｜" + summary["白93狀態"]
                    line_data = summary.pivot(
                        index="通路", columns="白93狀態", values="回購率"
                    ).reset_index()
                    st.subheader("通路 × 首購是否含白 93")
                    _echarts_lines(
                        line_data,
                        "通路",
                        ["未買白93", "含白93"],
                        alt="不同首購通路中，含白 93 與未含白 93 的回購率比較",
                        percent=True,
                    )

    if roc_tab.open:
        with roc_tab:
            model_choice = st.selectbox(
                "顯示混淆矩陣的模型",
                list(evaluation["models"]),
                key="roc_model_choice",
            )
            threshold = st.slider(
                "分類判斷門檻",
                min_value=0.05,
                max_value=0.95,
                value=0.50,
                step=0.05,
            )
            roc_rows: list[dict[str, float | str]] = []
            grid = np.linspace(0, 1, 101)
            model_metrics = []
            for model_name, result in evaluation["models"].items():
                interpolated = np.interp(grid, result["fpr"], result["tpr"])
                for false_positive, true_positive in zip(grid, interpolated):
                    roc_rows.append(
                        {
                            "假陽性率": float(false_positive),
                            "真陽性率": float(true_positive),
                            "模型": model_name,
                        }
                    )
                model_metrics.append(
                    {
                        "模型": model_name,
                        "OOF AUC": result["oof_auc"],
                        "五折平均": result["fold_auc_mean"],
                        "五折標準差": result["fold_auc_std"],
                    }
                )
            roc_long = pd.DataFrame(roc_rows)
            roc_wide = roc_long.pivot(
                index="假陽性率", columns="模型", values="真陽性率"
            ).reset_index()
            roc_wide["隨機猜測"] = roc_wide["假陽性率"]
            _echarts_lines(
                roc_wide,
                "假陽性率",
                [*evaluation["models"], "隨機猜測"],
                alt="回購分類的五折重複交叉驗證 ROC 曲線，曲線越靠近左上角代表區辨能力越好",
                x_type="value",
                percent=True,
            )
            st.caption(
                "ROC 使用 3 次重複、5 折分層交叉驗證的折外預測平均；灰色對角線為隨機猜測。"
                "AUC 越接近 1 越能區分回購與未回購，0.5 約等於隨機猜測。"
            )
            st.caption(
                f"此處依目前首購資料重算，共 {evaluation['sample_size']:,} 位完整觀察客戶；"
                "所有記錄均為合成示例，本頁結果不可解讀為真實客戶分析。"
            )
            metric_columns = st.columns(len(model_metrics))
            for column, metric in zip(metric_columns, model_metrics):
                column.metric(
                    f"{metric['模型']}｜OOF AUC",
                    f"{metric['OOF AUC']:.3f}",
                    delta=f"五折 {metric['五折平均']:.3f} ± {metric['五折標準差']:.3f}",
                    delta_color="off",
                    border=True,
                )

            selected_result = evaluation["models"][model_choice]
            predicted_labels = (
                selected_result["probabilities"] >= threshold
            ).astype(int)
            matrix = confusion_matrix(
                evaluation["labels"],
                predicted_labels,
                labels=[0, 1],
            )
            matrix_data = pd.DataFrame(
                [
                    {"預測": "未回購", "實際": "未回購", "人數": int(matrix[0, 0])},
                    {"預測": "回購", "實際": "未回購", "人數": int(matrix[0, 1])},
                    {"預測": "未回購", "實際": "回購", "人數": int(matrix[1, 0])},
                    {"預測": "回購", "實際": "回購", "人數": int(matrix[1, 1])},
                ]
            )
            st.subheader(f"{model_choice}：混淆矩陣")
            _echarts_heatmap(
                matrix_data,
                "預測",
                "實際",
                "人數",
                alt=f"{model_choice}回購預測混淆矩陣，顯示實際及預測回購人數",
                palette=["#FDF1EF", "#E0605A", "#7A1414"],
            )

    if factors_tab.open:
        with factors_tab:
            forest = evaluation["models"]["隨機森林"]
            importance = pd.DataFrame(
                {
                    "首購特徵": evaluation["feature_names"],
                    "驗證 AUC 平均下降": forest["importance"],
                    "標準差": forest["importance_std"],
                }
            ).sort_values("驗證 AUC 平均下降", ascending=False)
            st.subheader("隨機森林特徵重要性")
            _echarts_bars(
                importance,
                "首購特徵",
                ["驗證 AUC 平均下降"],
                alt="隨機森林各首購特徵在驗證資料上的 permutation importance",
                horizontal=True,
            )
            st.caption(
                "重要性以驗證折中打亂單一特徵後 AUC 的平均下降量計算；"
                "數值接近 0 表示該模型在這組資料上較少依賴該欄位，不代表因果影響。"
            )
            if not cluster_data.empty:
                diagnostics = _cluster_diagnostics(customer_data)
                if not diagnostics.empty:
                    st.subheader("K-Means 群數診斷")
                    _echarts_lines(
                        diagnostics,
                        "群數",
                        ["CH 指數", "輪廓係數"],
                        alt="不同 K 群數的 Calinski-Harabasz 指數與輪廓係數",
                        x_type="value",
                    )
                    st.caption(
                        "此處依目前首購資料重新計算 K=3–8 的分群指標；"
                        "分群只使用合成示例資料，不代表真實客群。"
                    )


def _render_demand_charts(items: list[dict[str, Any]]) -> None:
    monthly = _find_data(items, "題目一_月淨銷量")
    clean = _find_data(items, "題目一_清理後明細")
    replenishment = _find_data(items, "題目一_補貨配置")
    importance = _find_data(items, "題目一_特徵重要性")
    forecast = _find_data(items, "01_補貨配置工具", "月預測")
    backtest = _find_data(items, "01_補貨配置工具", "回測結果")
    seasonal_tab, color_tab, replenishment_tab = st.tabs(
        ["月需求與季節熱力圖", "色系結構與特徵", "補貨配置與回測"],
        on_change="rerun",
    )
    if seasonal_tab.open:
        with seasonal_tab:
            monthly_heat = _make_month_heatmap(monthly)
            if not monthly_heat.empty:
                st.subheader("月 × 年淨銷量熱力圖")
                _echarts_heatmap(
                    monthly_heat,
                    "月份",
                    "年度",
                    "月淨銷量",
                    alt="各年各月淨銷量分布，滑過色格可查看當月數量",
                    x_categories=[f"{month:02d}月" for month in range(1, 13)],
                )
            seasonality = _make_seasonality(clean)
            if not seasonality.empty:
                st.subheader("色系 × 月份指數")
                season_pivot = seasonality.pivot(
                    index="月份", columns="色系", values="月份指數"
                ).reset_index()
                _echarts_heatmap(
                    seasonality.rename(columns={"月份指數": "指數"}),
                    "月份",
                    "色系",
                    "指數",
                    alt="冷暖色及六色系的月份季節指數熱力圖",
                    category_palettes=NAMED_HEATMAP_PALETTES,
                )
                st.caption("每個色系使用自己的同名色階；顏色越深，月份指數越高。")
                _echarts_lines(
                    season_pivot,
                    "月份",
                    [column for column in season_pivot if column != "月份"],
                    alt="各色系每月季節指數，基準 1 表示接近一般月份",
                    series_colors=NAMED_SERIES_COLORS,
                )
            if not monthly.empty and not forecast.empty:
                actual = _make_month_heatmap(monthly)
                actual = actual[["年月", "月淨銷量"]].rename(
                    columns={"月淨銷量": "歷史淨銷量"}
                )
                actual["年月"] = pd.to_datetime(actual["年月"]).dt.strftime("%Y-%m")
                forecast_x = next(
                    (column for column in forecast if "年月" in column or "月" == column),
                    None,
                )
                forecast_y = next(
                    (column for column in forecast if "預測" in column and "使用" in column),
                    None,
                )
                if forecast_x and forecast_y:
                    future = forecast[[forecast_x, forecast_y]].copy()
                    future.columns = ["年月", "未來預測"]
                    combined = pd.concat(
                        [actual, future.assign(歷史淨銷量=np.nan)],
                        ignore_index=True,
                    )
                    st.subheader("近年實際淨銷量與未來預測")
                    _echarts_lines(
                        combined,
                        "年月",
                        ["歷史淨銷量", "未來預測"],
                        alt="月淨銷量歷史走勢與未來十二個月預測，滑過資料點可查看數值",
                    )

    if color_tab.open:
        with color_tab:
            yearly = _make_yearly_shares(clean)
            if not yearly.empty:
                series_columns = [column for column in yearly if column != "年度"]
                yearly = yearly.sort_values("年度")
                st.subheader("每年冷暖與中性色銷量占比")
                _echarts_bars(
                    yearly,
                    "年度",
                    series_columns,
                    alt="各年冷暖與中性色銷量占比變化",
                    stack="share",
                    series_colors=NAMED_SERIES_COLORS,
                )
            ranking = _make_color_ranking(clean)
            if not ranking.empty:
                st.subheader("色號銷量前 20 名")
                _echarts_bars(
                    ranking,
                    "圖表色號",
                    ["銷量"],
                    alt="銷量最高的前二十個色號",
                    horizontal=True,
                    item_color_column="色系" if "色系" in ranking else None,
                    series_colors=NAMED_SERIES_COLORS,
                    category_inverse=True,
                )
                _echarts_lines(
                    ranking.assign(排序=range(1, len(ranking) + 1)),
                    "排序",
                    ["累計占比"],
                    alt="前二十個色號的累計銷量占比",
                    percent=True,
                    series_colors=NAMED_SERIES_COLORS,
                )
                st.caption(
                    "前 20 色號長條依色系使用同名顏色；累計占比線代表全部色系，使用灰色表示整體。"
                )
            if not importance.empty and {"特徵", "MAE增加"}.issubset(importance.columns):
                feature = importance.copy()
                feature["MAE增加"] = pd.to_numeric(feature["MAE增加"], errors="coerce")
                if "模型" in feature:
                    model_options = sorted(feature["模型"].dropna().unique())
                    selected_model = st.selectbox(
                        "需求預測模型",
                        model_options,
                        key="demand_importance_model",
                    )
                    feature = feature[feature["模型"] == selected_model]
                feature = (
                    feature.groupby("特徵", as_index=False)["MAE增加"]
                    .mean()
                    .sort_values("MAE增加", ascending=False)
                    .head(20)
                )
                st.subheader("需求預測特徵重要性")
                _echarts_bars(
                    feature,
                    "特徵",
                    ["MAE增加"],
                    alt="移除或打亂特徵後 MAE 增加幅度，越大代表模型越依賴",
                    horizontal=True,
                )

    if replenishment_tab.open:
        with replenishment_tab:
            if not replenishment.empty and "建議補貨" in replenishment:
                replenish = replenishment.copy()
                replenish["建議補貨"] = pd.to_numeric(
                    replenish["建議補貨"], errors="coerce"
                )
                if "色名" in replenish:
                    replenish["圖表色號"] = (
                        replenish["色號"].astype(str) + "｜" + replenish["色名"].astype(str)
                    )
                else:
                    replenish["圖表色號"] = replenish["色號"].astype(str)
                replenish = replenish.sort_values("建議補貨", ascending=False).head(20)
                st.subheader("逐色建議補貨量")
                _echarts_bars(
                    replenish,
                    "圖表色號",
                    ["建議補貨"],
                    alt="逐色建議補貨量前二十名",
                    horizontal=True,
                    color_column=(
                        "六色系"
                        if "六色系" in replenish
                        else "色系" if "色系" in replenish else None
                    ),
                    series_colors=NAMED_SERIES_COLORS,
                )
            if not backtest.empty:
                satisfaction = next(
                    (
                        column
                        for column in backtest
                        if "滿足率" in column or "需求滿足率" in column
                    ),
                    None,
                )
                grouping = next(
                    (column for column in backtest if column in {"配置方法", "期間"}),
                    None,
                )
                if satisfaction and grouping:
                    metrics = [
                        column
                        for column in backtest
                        if "滿足率" in column or "需求滿足率" in column
                    ]
                    summary = backtest[[grouping, *metrics]].copy()
                    for column in metrics:
                        summary[column] = pd.to_numeric(summary[column], errors="coerce")
                    summary = summary.dropna(subset=metrics, how="all")
                    if not summary.empty:
                        st.subheader("補貨方法回測滿足率")
                        _echarts_bars(
                            summary.head(30),
                            grouping,
                            metrics[:3],
                            alt="不同補貨方法在回測期間的需求滿足率",
                        )


def _render_structure_charts(items: list[dict[str, Any]]) -> None:
    fact = _find_data(items, "04_異動明細")
    clean = _find_data(items, "題目一_清理後明細")
    customer = _find_data(items, "04_客戶首購表")
    heat_tab, channel_tab, basket_tab = st.tabs(
        ["色系與月份熱力圖", "通路與供應商", "搭配購買"],
        on_change="rerun",
    )
    if heat_tab.open:
        with heat_tab:
            monthly = _make_month_heatmap(
                _find_data(items, "題目一_月淨銷量")
            )
            if not monthly.empty:
                st.subheader("月 × 年淨銷量熱力圖")
                _echarts_heatmap(
                    monthly,
                    "月份",
                    "年度",
                    "月淨銷量",
                    alt="每年各月份淨銷量熱力圖，滑過色格可查看數值",
                    x_categories=[f"{month:02d}月" for month in range(1, 13)],
                )
            yearly = _make_yearly_shares(clean)
            if not yearly.empty:
                st.subheader("年度色群占比")
                _echarts_bars(
                    yearly.sort_values("年度"),
                    "年度",
                    [column for column in yearly if column != "年度"],
                    alt="每年冷暖與中性色銷量占比",
                    stack="share",
                    series_colors={
                        "中性": NAMED_SERIES_COLORS["中性"],
                        "冷色": NAMED_SERIES_COLORS["冷色"],
                        "暖色": NAMED_SERIES_COLORS["暖色"],
                    },
                )
            seasonality = _make_seasonality(clean)
            if not seasonality.empty:
                st.subheader("色系 × 月份指數")
                _echarts_heatmap(
                    seasonality.rename(columns={"月份指數": "指數"}),
                    "月份",
                    "色系",
                    "指數",
                    alt="各色系月需求季節指數熱力圖",
                    category_palettes=NAMED_HEATMAP_PALETTES,
                )
                st.caption("每個色系使用自己的同名色階；顏色越深，月份指數越高。")
            if not customer.empty and "首購年" in customer and "首購主色系" in customer:
                cohort = customer.copy()
                cohort["首購年"] = pd.to_numeric(cohort["首購年"], errors="coerce")
                cohort["回購12M"] = pd.to_numeric(cohort["回購12M"], errors="coerce")
                cohort = cohort.dropna(subset=["首購年", "回購12M"])
                cohort_summary = (
                    cohort.groupby(["首購年", "首購主色系"], as_index=False)
                    .agg(回購率=("回購12M", "mean"), 客戶數=("回購12M", "size"))
                )
                st.subheader("首購年 × 首購主色系回購率")
                _echarts_heatmap(
                    cohort_summary.rename(
                        columns={"首購年": "首購年度", "首購主色系": "首購色系"}
                    ),
                    "首購色系",
                    "首購年度",
                    "回購率",
                    alt="不同首購年度與主色系的十二個月回購率熱力圖",
                    percent=True,
                    category_palettes=NAMED_HEATMAP_PALETTES,
                    palette_column="首購色系",
                )
                st.caption("每個首購主色系使用自己的同名色階；顏色越深，回購率越高。")
    if channel_tab.open:
        with channel_tab:
            if not fact.empty and "異動類型" in fact:
                transactions = fact.copy()
                sales_rows = transactions[
                    transactions["異動類型"].astype(str).eq("銷貨")
                ].copy()
                if "通路群組" in sales_rows and "銷貨數量" in sales_rows:
                    sales_rows["銷貨數量"] = pd.to_numeric(
                        sales_rows["銷貨數量"], errors="coerce"
                    ).fillna(0)
                    channel_summary = (
                        sales_rows.groupby("通路群組", as_index=False)["銷貨數量"]
                        .sum()
                        .sort_values("銷貨數量", ascending=False)
                    )
                    st.subheader("銷售通路占比")
                    channel_summary["銷售占比"] = channel_summary["銷貨數量"].div(
                        channel_summary["銷貨數量"].sum()
                    )
                    _echarts_bars(
                        channel_summary,
                        "通路群組",
                        ["銷售占比"],
                        alt="各銷售通路的支數占比",
                        horizontal=True,
                        percent=True,
                    )
                if "供應商來源" in transactions and "年" in transactions:
                    purchase_rows = transactions[
                        transactions["異動類型"].astype(str).eq("進貨")
                    ].copy()
                    if not purchase_rows.empty:
                        quantity_column = "數量(帶正負)"
                        purchase_rows[quantity_column] = pd.to_numeric(
                            purchase_rows[quantity_column], errors="coerce"
                        ).abs()
                        purchase = (
                            purchase_rows.groupby(["年", "供應商來源"], as_index=False)[
                                quantity_column
                            ]
                            .sum()
                            .pivot(index="年", columns="供應商來源", values=quantity_column)
                            .fillna(0)
                            .reset_index()
                        )
                        st.subheader("供應商年度進貨量")
                        _echarts_lines(
                            purchase,
                            "年",
                            [column for column in purchase if column != "年"],
                            alt="各供應商每年進貨量比較",
                            x_type="value",
                            x_min=2016,
                            x_max=2026,
                        )
                if "客戶代碼" in sales_rows and "年" in sales_rows:
                    sales_rows["可追蹤"] = sales_rows["客戶代碼"].notna() & sales_rows[
                        "客戶代碼"
                    ].astype(str).str.strip().ne("")
                    tracked = (
                        sales_rows.groupby("年", as_index=False)["可追蹤"]
                        .mean()
                        .rename(columns={"可追蹤": "有客戶代碼占比"})
                    )
                    st.subheader("有客戶代碼的銷售列比例")
                    _echarts_lines(
                        tracked,
                        "年",
                        ["有客戶代碼占比"],
                        alt="不同年份銷售列中有客戶代碼可追蹤的比例",
                        x_type="value",
                        percent=True,
                        x_min=2016,
                        x_max=2026,
                    )
    if basket_tab.open:
        with basket_tab:
            if not fact.empty and {"異動ID", "色系", "異動類型"}.issubset(fact.columns):
                sales_rows = fact[
                    fact["異動類型"].astype(str).eq("銷貨")
                ][["異動ID", "色系"]].dropna().drop_duplicates()
                tickets = sales_rows.groupby("異動ID")["色系"].agg(
                    lambda values: sorted(set(values.astype(str)))
                )
                transaction_count = len(tickets)
                item_counts: dict[str, int] = {}
                pair_counts: dict[tuple[str, str], int] = {}
                for colors in tickets:
                    for color in colors:
                        item_counts[color] = item_counts.get(color, 0) + 1
                    for left_index, left in enumerate(colors):
                        for right in colors[left_index + 1 :]:
                            key = (left, right)
                            pair_counts[key] = pair_counts.get(key, 0) + 1
                pair_rows = []
                if transaction_count:
                    for (left, right), count in pair_counts.items():
                        left_support = item_counts[left] / transaction_count
                        right_support = item_counts[right] / transaction_count
                        pair_rows.append(
                            {
                                "色系配對": f"{left} × {right}",
                                "配對主色系": next(
                                    (
                                        color
                                        for color in NAMED_HEATMAP_PALETTES
                                        if color in {left, right}
                                    ),
                                    left,
                                ),
                                "同單次數": count,
                                "提升度": (count / transaction_count)
                                / (left_support * right_support),
                            }
                        )
                pairs = pd.DataFrame(pair_rows)
                if not pairs.empty:
                    pairs = pairs.sort_values(
                        ["提升度", "同單次數"], ascending=False
                    ).head(15)
                    st.subheader("色系配對提升度前 15 名")
                    _echarts_bars(
                        pairs.sort_values("提升度"),
                        "色系配對",
                        ["提升度"],
                        alt="色系共同購買提升度最高的十五組配對",
                        horizontal=True,
                        color_column="配對主色系",
                        series_colors=NAMED_SERIES_COLORS,
                    )
                    st.caption(
                        f"以 {transaction_count:,} 張銷貨單計算；提升度大於 1 表示同單次數高於獨立購買的預期，"
                        "長條以配對內排序最前的色系代表顏色，仍是關聯而非因果。"
                    )


def _render_presentation_model_benchmarks() -> None:
    demand_tab, classifier_tab, feature_tab, replenishment_tab = st.tabs(
        ["需求預測", "回購分類", "特徵與分群", "補貨策略"],
        on_change="rerun",
    )

    if demand_tab.open:
        with demand_tab:
            forecast_errors = pd.DataFrame(
                {
                    "方法": ["組合預測", "隨機森林", "近 12 月平均", "季節指數法"],
                    "MAE（支）": [8.4, 9.1, 10.2, 11.3],
                }
            )
            st.subheader("47 個月滾動回測")
            _echarts_bars(
                forecast_errors,
                "方法",
                ["MAE（支）"],
                alt="四種需求預測方法的平均絕對誤差，數值越低越準",
                horizontal=True,
            )
            st.caption("示例模型數值，僅用於展示圖表，不代表真實預測結果。")

            autocorrelation = pd.DataFrame(
                {
                    "訊號": ["上個月 ACF", "去年同月 ACF", "去年同月 PACF"],
                    "相關係數": [0.42, 0.28, 0.18],
                }
            )
            st.subheader("需求預測的落後期線索")
            _echarts_bars(
                autocorrelation,
                "訊號",
                ["相關係數"],
                alt="月銷量與上個月及去年同月的相關係數",
                horizontal=True,
            )
            st.caption("示例關聯數值，僅用於展示圖表，不代表實際銷售訊號。")

    if classifier_tab.open:
        with classifier_tab:
            classifiers = pd.DataFrame(
                [
                    {
                        "模型": "邏輯迴歸",
                        "召回率": 0.61,
                        "精準率": 0.44,
                        "F1 Score": 0.51,
                        "五折 AUC": 0.68,
                    },
                    {
                        "模型": "決策樹",
                        "召回率": 0.55,
                        "精準率": 0.48,
                        "F1 Score": 0.51,
                        "五折 AUC": 0.64,
                    },
                    {
                        "模型": "隨機森林",
                        "召回率": 0.66,
                        "精準率": 0.50,
                        "F1 Score": 0.57,
                        "五折 AUC": 0.71,
                    },
                ]
            )
            metric = st.selectbox(
                "比較指標",
                ["五折 AUC", "召回率", "精準率", "F1 Score"],
                key="published_repurchase_metric",
            )
            st.subheader("示例回購分類模型")
            _echarts_bars(
                classifiers,
                "模型",
                [metric],
                alt=f"邏輯迴歸、決策樹與隨機森林的示例 {metric} 比較",
                percent=True,
            )
            st.caption("示例模型數值；下方互動分析使用本頁合成客戶資料重算。")

            model_auc = pd.DataFrame(
                {
                    "模型": [
                        "隨機森林（調參後）",
                        "HistGB",
                        "隨機森林（較保守）",
                        "ExtraTrees",
                        "支持向量機 RBF",
                        "邏輯迴歸（C=1）",
                        "邏輯迴歸 L1",
                        "邏輯迴歸（C=0.1）",
                        "決策樹（深度 3）",
                        "單純貝氏",
                        "K-近鄰（k=25）",
                        "多層感知器",
                    ],
                    "五折×五次 AUC": [
                        0.73,
                        0.71,
                        0.70,
                        0.69,
                        0.68,
                        0.67,
                        0.66,
                        0.65,
                        0.64,
                        0.62,
                        0.60,
                        0.58,
                    ],
                }
            )
            top_n = st.selectbox(
                "顯示模型數",
                [12, 9, 6],
                key="published_model_auc_top_n",
            )
            st.subheader("12 種示例分類模型 AUC 比較")
            _echarts_bars(
                model_auc.head(top_n),
                "模型",
                ["五折×五次 AUC"],
                alt=f"示例中前 {top_n} 種分類模型的重複交叉驗證 AUC",
                horizontal=True,
            )
            st.caption("示例數值僅供介面展示；AUC 約 0.5 代表接近隨機猜測。")

    if feature_tab.open:
        with feature_tab:
            feature_counts = pd.DataFrame(
                {
                    "特徵組合": ["單一特徵（約）", "3 個特徵（採用）", "6 個特徵（約）"],
                    "AUC": [0.58, 0.66, 0.70],
                }
            )
            st.subheader("回購特徵組合驗證")
            _echarts_bars(
                feature_counts,
                "特徵組合",
                ["AUC"],
                alt="單一、三個與六個回購特徵組合的示例 AUC 摘要",
            )
            st.caption("示例模型數值，僅用於展示模型特徵比較圖。")

            purchase_rates = pd.DataFrame(
                {
                    "首購條件": ["首購至少 2 支", "首購含白 93"],
                    "符合條件": [0.24, 0.31],
                    "未符合條件": [0.16, 0.20],
                }
            )
            st.subheader("首購條件與一年內回購率")
            _echarts_bars(
                purchase_rates,
                "首購條件",
                ["符合條件", "未符合條件"],
                alt="首購支數及是否含白 93 的條件分組回購率",
                percent=True,
            )
            st.caption("示例比例僅表示相關性圖表的呈現方式，不代表真實客戶結果。")

            coefficients = pd.DataFrame(
                {
                    "特徵": ["截距", "首購色號數量", "首購含白 93"],
                    "邏輯分數係數": [-0.12, 0.31, -0.28],
                }
            )
            st.subheader("簡化回購模型係數")
            _echarts_bars(
                coefficients,
                "特徵",
                ["邏輯分數係數"],
                alt="簡化回購模型中截距、首購色號數量與白 93 的係數",
                horizontal=True,
            )

            importance_ranges = pd.DataFrame(
                {
                    "特徵": ["首購色號數量", "首購含白 93"],
                    "AUC 下降下限": [0.042, 0.026],
                    "AUC 下降上限": [0.061, 0.049],
                }
            )
            st.subheader("打亂特徵後的 AUC 下降範圍")
            _echarts_bars(
                importance_ranges,
                "特徵",
                ["AUC 下降下限", "AUC 下降上限"],
                alt="首購色號數量及白 93 特徵打亂後的 AUC 下降範圍",
                horizontal=True,
            )
            st.caption("示例模型數值；圖表只示範特徵重要度的呈現方式。")

            segment_rates = pd.DataFrame(
                {
                    "客群": ["多色・示例", "冷色・示例", "中性・示例"],
                    "一年內回購率": [0.31, 0.22, 0.14],
                }
            )
            st.subheader("K-Means 六群中的代表客群")
            _echarts_bars(
                segment_rates,
                "客群",
                ["一年內回購率"],
                alt="三個示例客群的一年內回購率",
                percent=True,
                horizontal=True,
            )
            st.caption("示例分群數值，僅用於展示分群圖表，不代表真實差異。")

    if replenishment_tab.open:
        with replenishment_tab:
            satisfaction = pd.DataFrame(
                {
                    "配貨方法": ["依缺口配", "照歷史比例配"],
                    "需求滿足率（%）": [89.0, 81.5],
                }
            )
            st.subheader("32 個月補貨配置模擬")
            _echarts_bars(
                satisfaction,
                "配貨方法",
                ["需求滿足率（%）"],
                alt="依缺口配貨與照歷史比例配貨的模擬需求滿足率",
                horizontal=True,
            )
            st.caption("示例回測數值，不代表未來保證或實際庫存建議。")

            color_allocation = pd.DataFrame(
                {
                    "色系": ["灰黑白", "紅粉紫", "藍", "棕米", "綠", "黃橙"],
                    "下一批建議量（支）": [34, 20, 16, 12, 10, 8],
                }
            )
            color_allocation["圖表色系"] = color_allocation["色系"]
            st.subheader("示例補貨配色")
            _echarts_bars(
                color_allocation,
                "色系",
                ["下一批建議量（支）"],
                alt="示例補貨量按色系分配",
                horizontal=True,
                series_colors=NAMED_SERIES_COLORS,
                color_column="圖表色系",
            )
            st.caption("示例補貨數值，僅供展示，不代表實際採購建議。")


st.set_page_config(
    page_title="背景紙補貨與客戶經營示例",
    page_icon=":material/auto_stories:",
    layout="wide",
)

with st.sidebar:
    st.title("示例決策儀表板", anchor=False)
    selected_section = st.radio("閱讀章節", REPORT_SECTIONS)
    st.caption("背景紙銷售・補貨・客戶回購")

try:
    all_items = _source_items()
except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError) as error:
    st.error(f"無法掃描資料檔：{error}")
    st.stop()

if not all_items:
    st.error(f"找不到 sample_data.zip 或資料包內沒有可用的示例資料：{BASE_DIR}")
    st.stop()

if selected_section == "報告總覽":
    st.title("背景紙補貨與客戶經營示例", icon=":material/auto_stories:", anchor=False)
    st.caption(
        "互動式儀表板展示｜資料與數值均為合成示例，回答「何時補、補什麼、先聯絡誰」"
    )

    with st.container(horizontal=True):
        st.metric("示例淨銷量", "5,120 支", "合成資料", delta_color="off", border=True)
        st.metric(
            "示例補貨滿足率",
            "89%",
            "方法比較示例",
            delta_color="off",
            border=True,
        )
        st.metric(
            "示例一年內回購",
            "28%",
            "合成客戶資料",
            delta_color="off",
            border=True,
        )
        st.metric(
            "示例庫存",
            "72 支",
            "僅供介面展示",
            delta_color="off",
            border=True,
        )

    st.header("今天的三個決定")
    recommendation_columns = st.columns(3, border=True)
    recommendations = (
        (
            "01｜檢視庫存",
            "將示例庫存與需求比較，實際補貨前請改用經授權的資料自行計算。",
        ),
        (
            "02｜比較配色",
            "透過示例圖表比較不同色系的需求與庫存，不構成實際採購建議。",
        ),
        (
            "03｜探索客群",
            "以合成客戶資料展示回購分析與分群，請勿將結果套用於真實個人。",
        ),
    )
    for column, (heading, recommendation) in zip(
        recommendation_columns, recommendations
    ):
        with column:
            st.subheader(heading)
            st.write(recommendation)

    st.header("閱讀路線")
    st.markdown(
        "先看旺淡季與色系變化，再檢視預測和補貨配置，接著了解回購客群與聯絡時機。"
        "所有圖表可將游標移到資料點或色格查看數值；頁面不呈現原始資料列。"
    )

elif selected_section == "主題":
    st.title("模型結果互動分析", icon=":material/insights:", anchor=False)
    st.write(
        "集中檢視示例需求預測、補貨模擬、回購分類、特徵分析與客戶分群。"
        "圖表可懸停查看數值、切換指標；互動分析依合成示例資料重新計算。"
    )
    demand_tab, customer_tab, benchmark_tab = st.tabs(
        ["需求與補貨", "回購與分群", "模型比較示例"],
        on_change="rerun",
    )
    if demand_tab.open:
        with demand_tab:
            with st.container(horizontal=True):
                st.metric(
                    "示例預測 MAE",
                    "8.40 支",
                    "合成歷史資料",
                    delta_color="off",
                    border=True,
                )
                st.metric(
                    "示例配貨滿足率",
                    "89.0%",
                    "方法 A",
                    delta_color="off",
                    border=True,
                )
                st.metric(
                    "對照方法滿足率",
                    "81.5%",
                    "方法 B",
                    delta_color="off",
                    border=True,
                )
                st.metric(
                    "示例未來需求",
                    "540 支",
                    "12 個月預測",
                    delta_color="off",
                    border=True,
                )
            st.caption(
                "上列為合成示例摘要；下方圖表依 sample_data.zip 內的合成資料呈現。"
            )
            _render_demand_charts(all_items)

    if customer_tab.open:
        with customer_tab:
            with st.container(horizontal=True):
                st.metric(
                    "示例回購模型 AUC",
                    "0.710",
                    "合成資料",
                    delta_color="off",
                    border=True,
                )
                st.metric(
                    "示例分群",
                    "6 群",
                    "K-Means",
                    delta_color="off",
                    border=True,
                )
                st.metric(
                    "示例客群",
                    "3 種",
                    "代表客群比較",
                    delta_color="off",
                    border=True,
                )
                st.metric(
                    "示例客戶樣本",
                    "180 位",
                    "合成記錄",
                    delta_color="off",
                    border=True,
                )
            st.caption(
                "所有數值均為示例；下方模型與分群圖依合成客戶資料重算。"
            )
            _render_repurchase_charts(
                _find_data(all_items, "04_客戶首購表"),
                _find_data(all_items, "03_客戶分群K6標籤"),
            )

    if benchmark_tab.open:
        with benchmark_tab:
            st.caption(
                "本區模型比較數值為合成示例，僅展示圖表互動方式。"
            )
            _render_presentation_model_benchmarks()

elif selected_section == "需求與補貨":
    st.title("需求節奏與補貨配置", icon=":material/inventory_2:", anchor=False)
    st.write(
        "熱力圖檢視各年各月的示例需求，季節指數比較月份相對於一般月份的變化；"
        "總量預測與逐色配置用於示範圖表，不提供真實採購建議。"
    )
    with st.container(horizontal=True):
        st.metric("示例下單門檻", "80 支", "合成設定", delta_color="off", border=True)
        st.metric("示例配貨量", "100 支", "合成設定", delta_color="off", border=True)
        st.metric("示例倉位上限", "180 支", "合成設定", delta_color="off", border=True)
    st.caption(
        "所有資料、設定與結果均為合成示例；實際營運請使用已授權且安全保管的資料重新計算。"
    )
    _render_demand_charts(all_items)

elif selected_section == "客戶經營":
    st.title("客戶回購與分群", icon=":material/groups:", anchor=False)
    st.write(
        "以合成客戶資料展示回購比例、分群與模型分析；示例模型不應用於真實個人或聯絡決策。"
    )
    with st.container(horizontal=True):
        st.metric("示例一年內回購", "28%", "合成客戶資料", delta_color="off", border=True)
        st.metric("示例分群回購率", "14%–31%", "僅供展示", delta_color="off", border=True)
        st.metric("示例客群數", "6 群", "K-Means", delta_color="off", border=True)
    st.caption("示例特徵比較僅呈現關聯圖表，不代表因果，也不應用於真實個人決策。")
    st.caption(
        "客戶代碼與客戶記錄均為合成示例，不包含真實客戶資料。"
    )
    _render_repurchase_charts(
        _find_data(all_items, "04_客戶首購表"),
        _find_data(all_items, "03_客戶分群K6標籤"),
    )

elif selected_section == "通路與搭購":
    st.title("通路、色系與搭配購買", icon=":material/storefront:", anchor=False)
    st.write(
        "從通路與供應商的年度變化，到同張訂單的色系共現，"
        "協助理解銷售結構；這些是描述性關聯，不代表某項因素造成銷售變化。"
    )
    _render_structure_charts(all_items)

else:
    st.title("方法、口徑與使用限制", icon=":material/fact_check:", anchor=False)
    st.subheader("示例資料與隱私")
    st.markdown(
        "- 本公開版只使用 sample_data.zip 內的合成示例資料，不含原始客戶或交易紀錄。\n"
        "- 示例客戶代碼、商品名稱、日期與數值皆為程式生成，不代表真實對象或業務結果。\n"
        "- 上傳自有資料前，請先取得授權、移除可識別個人資訊，並確認不含機密或可推回個人的欄位。"
    )
    st.subheader("模型與策略怎麼解讀")
    st.markdown(
        "- 預測與模型比較數值僅示範圖表，不構成真實預測、績效保證或採購建議。\n"
        "- 合成資料上的 ROC/AUC 只用來展示評估方式，不適合推論真實個人行為。\n"
        "- 特徵、色系共現與通路差異只呈現統計關聯，不代表因果。"
    )
    st.subheader("公開與部署提醒")
    st.markdown(
        "部署時只發布本資料夾中的程式、依賴、主題設定與合成資料包；"
        "不要把原始 CSV、Excel、報告、虛擬環境或其他私人檔案加入公開儲存庫。"
    )
