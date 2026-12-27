"""Desktop palettes, Qt stylesheets, and native Windows caption colors."""
import ctypes
import re
import sys

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPalette

DEFAULT_THEME = "nexus"
THEMES = {
    "nexus": {
        "name": "Nexus",
        "dark_caption": True,
        "colors": {
            "BG": "#0B1020",
            "SURFACE": "#121A2E",
            "SURFACE_2": "#18223A",
            "BORDER": "#26324D",
            "TEXT": "#E6EAF2",
            "MUTED": "#9AA6BF",
            "FAINT": "#7D89A6",
            "ACCENT": "#22D3EE",
            "ACCENT_STRONG": "#0EA5C6",
            "GOLD": "#E0B04A",
            "SUCCESS": "#34D399",
            "WARNING": "#F59E0B",
            "DANGER": "#F87171",
            "NAV_SELECTED_BG": "#13293D",
            "ICON_FALLBACK_HALO": "#000000",
            "CONTROL_HOVER_BG": "#1E2A46",
            "CONTROL_HOVER_BORDER": "#3A4A70",
            "GHOST_BG": "#151E34",
            "GHOST_TEXT": "#C5D0E4",
            "TABLE_STRIPE": "#151E34",
            "CHECKBOX_BORDER": "#4A5D85",
            "GHOST_DISABLED_BORDER": "rgba(38, 50, 77, 0.55)",
            "CHECKED_PILL_BORDER": "rgba(34, 211, 238, 0.55)",
            "SELECTED_WASH": "rgba(34, 211, 238, 0.10)",
            "WARNING_BORDER": "rgba(245, 158, 11, 0.35)",
            "WARNING_WASH": "rgba(245, 158, 11, 0.08)",
            "SUCCESS_BORDER": "rgba(52, 211, 153, 0.3)",
            "SUCCESS_WASH": "rgba(52, 211, 153, 0.07)",
            "GOLD_BORDER": "rgba(224, 176, 74, 0.35)",
            "GOLD_WASH": "rgba(224, 176, 74, 0.08)",
            "ACCENT_BORDER": "rgba(34, 211, 238, 0.35)",
            "ACCENT_WASH": "rgba(34, 211, 238, 0.08)",
            "WARNING_PILL_BORDER": "rgba(245, 158, 11, 0.45)",
            "SUCCESS_PILL_BORDER": "rgba(52, 211, 153, 0.4)",
            "GOLD_PILL_BORDER": "rgba(224, 176, 74, 0.45)",
            "ACCENT_PILL_BORDER": "rgba(34, 211, 238, 0.45)",
            "ROW_SELECTION_WASH": "rgba(34, 211, 238, 0.12)",
            "INSET_BG": "#0E1528",
            "SUBTLE_BORDER": "#1C2640",
            "CHIP_OUTLINE": "#2E3D5E",
            "DISABLED_TAB_TEXT": "#4A5672",
            "INFO_PANEL_BORDER": "#1E2C48",
            "MAGIC_TEXT": "#A78BFA",
            "ACCESSORY_HOVER_BG": "#131D36",
            "G13_HEADER_BG": "#08121E",
            "G13_HEADER_BORDER": "#1E3A5F",
            "G13_HEADER_TEXT": "#7DD3FC",
            "G13_KEY_HOVER_BG": "#1E2A47",
            "G13_KEY_HOVER_BORDER": "#38496E",
            "G13_KEY_ALT_BG": "#10172A",
            "SUBJOB_TEXT": "#93C5FD",
            "CHIP_HIGHLIGHT": "#FFFFFF",
            "LAYOUT_HIDDEN_OUTLINE": "#3A4763",
            "LAYOUT_OTHER_OUTLINE": "#5B6B8A",
            "LAYOUT_SCREEN_BORDER": "#2D3C5C",
            "LAYOUT_CANVAS_BG": "#090E1B",
        },
    },
    "vanadiel": {
        "name": "Vana'diel",
        "dark_caption": True,
        "colors": {
            "BG": "#0E1528",
            "SURFACE": "#172137",
            "SURFACE_2": "#212F4C",
            "BORDER": "#354668",
            "TEXT": "#FAF1DF",
            "MUTED": "#C9BCA0",
            "FAINT": "#A39A86",
            "ACCENT": "#63C0FF",
            "ACCENT_STRONG": "#3BA3EB",
            "GOLD": "#E8C15E",
            "SUCCESS": "#49DF9B",
            "WARNING": "#FF9E3D",
            "DANGER": "#FF7B7B",
            "NAV_SELECTED_BG": "#1D304C",
            "ICON_FALLBACK_HALO": "#080D1A",
            "CONTROL_HOVER_BG": "#293A5C",
            "CONTROL_HOVER_BORDER": "#4E638C",
            "GHOST_BG": "#1B2740",
            "GHOST_TEXT": "#DFD4BC",
            "TABLE_STRIPE": "#1B263F",
            "CHECKBOX_BORDER": "#5A6D91",
            "GHOST_DISABLED_BORDER": "rgba(53, 70, 104, 0.55)",
            "CHECKED_PILL_BORDER": "rgba(99, 192, 255, 0.55)",
            "SELECTED_WASH": "rgba(99, 192, 255, 0.10)",
            "WARNING_BORDER": "rgba(255, 158, 61, 0.35)",
            "WARNING_WASH": "rgba(255, 158, 61, 0.08)",
            "SUCCESS_BORDER": "rgba(73, 223, 155, 0.3)",
            "SUCCESS_WASH": "rgba(73, 223, 155, 0.07)",
            "GOLD_BORDER": "rgba(232, 193, 94, 0.35)",
            "GOLD_WASH": "rgba(232, 193, 94, 0.08)",
            "ACCENT_BORDER": "rgba(99, 192, 255, 0.35)",
            "ACCENT_WASH": "rgba(99, 192, 255, 0.08)",
            "WARNING_PILL_BORDER": "rgba(255, 158, 61, 0.45)",
            "SUCCESS_PILL_BORDER": "rgba(73, 223, 155, 0.4)",
            "GOLD_PILL_BORDER": "rgba(232, 193, 94, 0.45)",
            "ACCENT_PILL_BORDER": "rgba(99, 192, 255, 0.45)",
            "ROW_SELECTION_WASH": "rgba(99, 192, 255, 0.12)",
            "INSET_BG": "#121B2E",
            "SUBTLE_BORDER": "#263452",
            "CHIP_OUTLINE": "#41547A",
            "DISABLED_TAB_TEXT": "#5D6E90",
            "INFO_PANEL_BORDER": "#2B3C5C",
            "MAGIC_TEXT": "#B79CFF",
            "ACCESSORY_HOVER_BG": "#1C2842",
            "G13_HEADER_BG": "#0A1121",
            "G13_HEADER_BORDER": "#2D4670",
            "G13_HEADER_TEXT": "#8AD2FF",
            "G13_KEY_HOVER_BG": "#293A5C",
            "G13_KEY_HOVER_BORDER": "#4E638C",
            "G13_KEY_ALT_BG": "#131C30",
            "SUBJOB_TEXT": "#9CCBFF",
            "CHIP_HIGHLIGHT": "#FFFFFF",
            "LAYOUT_HIDDEN_OUTLINE": "#46587C",
            "LAYOUT_OTHER_OUTLINE": "#6B7FA6",
            "LAYOUT_SCREEN_BORDER": "#3B4F75",
            "LAYOUT_CANVAS_BG": "#0B1120",
        },
    },
    "gunmetal": {
        "name": "Gunmetal",
        "dark_caption": True,
        "colors": {
            "BG": "#14171B",
            "SURFACE": "#1D2227",
            "SURFACE_2": "#262C33",
            "BORDER": "#3A424C",
            "TEXT": "#F1F4F8",
            "MUTED": "#ACB5C0",
            "FAINT": "#8A94A0",
            "ACCENT": "#7EC3F2",
            "ACCENT_STRONG": "#57A6DC",
            "GOLD": "#E4BA59",
            "SUCCESS": "#42DB9C",
            "WARNING": "#F7A628",
            "DANGER": "#FF7A7A",
            "NAV_SELECTED_BG": "#24303B",
            "ICON_FALLBACK_HALO": "#0B0D10",
            "CONTROL_HOVER_BG": "#303740",
            "CONTROL_HOVER_BORDER": "#56616E",
            "GHOST_BG": "#21262C",
            "GHOST_TEXT": "#D2DAE3",
            "TABLE_STRIPE": "#21272D",
            "CHECKBOX_BORDER": "#63707E",
            "GHOST_DISABLED_BORDER": "rgba(58, 66, 76, 0.55)",
            "CHECKED_PILL_BORDER": "rgba(126, 195, 242, 0.55)",
            "SELECTED_WASH": "rgba(126, 195, 242, 0.10)",
            "WARNING_BORDER": "rgba(247, 166, 40, 0.35)",
            "WARNING_WASH": "rgba(247, 166, 40, 0.08)",
            "SUCCESS_BORDER": "rgba(66, 219, 156, 0.3)",
            "SUCCESS_WASH": "rgba(66, 219, 156, 0.07)",
            "GOLD_BORDER": "rgba(228, 186, 89, 0.35)",
            "GOLD_WASH": "rgba(228, 186, 89, 0.08)",
            "ACCENT_BORDER": "rgba(126, 195, 242, 0.35)",
            "ACCENT_WASH": "rgba(126, 195, 242, 0.08)",
            "WARNING_PILL_BORDER": "rgba(247, 166, 40, 0.45)",
            "SUCCESS_PILL_BORDER": "rgba(66, 219, 156, 0.4)",
            "GOLD_PILL_BORDER": "rgba(228, 186, 89, 0.45)",
            "ACCENT_PILL_BORDER": "rgba(126, 195, 242, 0.45)",
            "ROW_SELECTION_WASH": "rgba(126, 195, 242, 0.12)",
            "INSET_BG": "#181C21",
            "SUBTLE_BORDER": "#2E353D",
            "CHIP_OUTLINE": "#49525E",
            "DISABLED_TAB_TEXT": "#636D79",
            "INFO_PANEL_BORDER": "#323A43",
            "MAGIC_TEXT": "#B89EFF",
            "ACCESSORY_HOVER_BG": "#21272E",
            "G13_HEADER_BG": "#0F1216",
            "G13_HEADER_BORDER": "#364454",
            "G13_HEADER_TEXT": "#9DD3F7",
            "G13_KEY_HOVER_BG": "#303740",
            "G13_KEY_HOVER_BORDER": "#56616E",
            "G13_KEY_ALT_BG": "#191E23",
            "SUBJOB_TEXT": "#9FD0F8",
            "CHIP_HIGHLIGHT": "#FFFFFF",
            "LAYOUT_HIDDEN_OUTLINE": "#4B545F",
            "LAYOUT_OTHER_OUTLINE": "#727D8B",
            "LAYOUT_SCREEN_BORDER": "#434C57",
            "LAYOUT_CANVAS_BG": "#101317",
        },
    },
    "crimson": {
        "name": "Crimson",
        "dark_caption": True,
        "colors": {
            "BG": "#180B0E",
            "SURFACE": "#251316",
            "SURFACE_2": "#331B1F",
            "BORDER": "#522E34",
            "TEXT": "#FDEFE9",
            "MUTED": "#D6B4B0",
            "FAINT": "#AC8A87",
            "ACCENT": "#6CCBF5",
            "ACCENT_STRONG": "#43B1E2",
            "GOLD": "#EAC05D",
            "SUCCESS": "#4CE09C",
            "WARNING": "#FFAA3B",
            "DANGER": "#FF8088",
            "NAV_SELECTED_BG": "#2D232A",
            "ICON_FALLBACK_HALO": "#0F0608",
            "CONTROL_HOVER_BG": "#412328",
            "CONTROL_HOVER_BORDER": "#74444C",
            "GHOST_BG": "#2B171B",
            "GHOST_TEXT": "#E7CCC8",
            "TABLE_STRIPE": "#2B161A",
            "CHECKBOX_BORDER": "#805058",
            "GHOST_DISABLED_BORDER": "rgba(82, 46, 52, 0.55)",
            "CHECKED_PILL_BORDER": "rgba(108, 203, 245, 0.55)",
            "SELECTED_WASH": "rgba(108, 203, 245, 0.10)",
            "WARNING_BORDER": "rgba(255, 170, 59, 0.35)",
            "WARNING_WASH": "rgba(255, 170, 59, 0.08)",
            "SUCCESS_BORDER": "rgba(76, 224, 156, 0.3)",
            "SUCCESS_WASH": "rgba(76, 224, 156, 0.07)",
            "GOLD_BORDER": "rgba(234, 192, 93, 0.35)",
            "GOLD_WASH": "rgba(234, 192, 93, 0.08)",
            "ACCENT_BORDER": "rgba(108, 203, 245, 0.35)",
            "ACCENT_WASH": "rgba(108, 203, 245, 0.08)",
            "WARNING_PILL_BORDER": "rgba(255, 170, 59, 0.45)",
            "SUCCESS_PILL_BORDER": "rgba(76, 224, 156, 0.4)",
            "GOLD_PILL_BORDER": "rgba(234, 192, 93, 0.45)",
            "ACCENT_PILL_BORDER": "rgba(108, 203, 245, 0.45)",
            "ROW_SELECTION_WASH": "rgba(108, 203, 245, 0.12)",
            "INSET_BG": "#1E0F12",
            "SUBTLE_BORDER": "#3D2126",
            "CHIP_OUTLINE": "#653941",
            "DISABLED_TAB_TEXT": "#7C555B",
            "INFO_PANEL_BORDER": "#47272C",
            "MAGIC_TEXT": "#C4A3FF",
            "ACCESSORY_HOVER_BG": "#2C171B",
            "G13_HEADER_BG": "#12080A",
            "G13_HEADER_BORDER": "#5A3038",
            "G13_HEADER_TEXT": "#8ED8FA",
            "G13_KEY_HOVER_BG": "#412328",
            "G13_KEY_HOVER_BORDER": "#74444C",
            "G13_KEY_ALT_BG": "#1F1013",
            "SUBJOB_TEXT": "#9ED3FF",
            "CHIP_HIGHLIGHT": "#FFFFFF",
            "LAYOUT_HIDDEN_OUTLINE": "#663C43",
            "LAYOUT_OTHER_OUTLINE": "#94646C",
            "LAYOUT_SCREEN_BORDER": "#5C343B",
            "LAYOUT_CANVAS_BG": "#13090B",
        },
    },
    "emerald": {
        "name": "Emerald",
        "dark_caption": True,
        "colors": {
            "BG": "#0A1712",
            "SURFACE": "#11241C",
            "SURFACE_2": "#193228",
            "BORDER": "#2B4F40",
            "TEXT": "#EEFFF5",
            "MUTED": "#A9CDBA",
            "FAINT": "#84A795",
            "ACCENT": "#5CCDF7",
            "ACCENT_STRONG": "#35B3E3",
            "GOLD": "#E7C25D",
            "SUCCESS": "#63EB9F",
            "WARNING": "#F9A834",
            "DANGER": "#FF8080",
            "NAV_SELECTED_BG": "#163331",
            "ICON_FALLBACK_HALO": "#050E0B",
            "CONTROL_HOVER_BG": "#214034",
            "CONTROL_HOVER_BORDER": "#406E5B",
            "GHOST_BG": "#142A21",
            "GHOST_TEXT": "#C8E4D5",
            "TABLE_STRIPE": "#152A21",
            "CHECKBOX_BORDER": "#4D7E69",
            "GHOST_DISABLED_BORDER": "rgba(43, 79, 64, 0.55)",
            "CHECKED_PILL_BORDER": "rgba(92, 205, 247, 0.55)",
            "SELECTED_WASH": "rgba(92, 205, 247, 0.10)",
            "WARNING_BORDER": "rgba(249, 168, 52, 0.35)",
            "WARNING_WASH": "rgba(249, 168, 52, 0.08)",
            "SUCCESS_BORDER": "rgba(99, 235, 159, 0.3)",
            "SUCCESS_WASH": "rgba(99, 235, 159, 0.07)",
            "GOLD_BORDER": "rgba(231, 194, 93, 0.35)",
            "GOLD_WASH": "rgba(231, 194, 93, 0.08)",
            "ACCENT_BORDER": "rgba(92, 205, 247, 0.35)",
            "ACCENT_WASH": "rgba(92, 205, 247, 0.08)",
            "WARNING_PILL_BORDER": "rgba(249, 168, 52, 0.45)",
            "SUCCESS_PILL_BORDER": "rgba(99, 235, 159, 0.4)",
            "GOLD_PILL_BORDER": "rgba(231, 194, 93, 0.45)",
            "ACCENT_PILL_BORDER": "rgba(92, 205, 247, 0.45)",
            "ROW_SELECTION_WASH": "rgba(92, 205, 247, 0.12)",
            "INSET_BG": "#0D1D17",
            "SUBTLE_BORDER": "#1E3A2F",
            "CHIP_OUTLINE": "#376250",
            "DISABLED_TAB_TEXT": "#537A69",
            "INFO_PANEL_BORDER": "#244336",
            "MAGIC_TEXT": "#C0A4FF",
            "ACCESSORY_HOVER_BG": "#152B22",
            "G13_HEADER_BG": "#07120E",
            "G13_HEADER_BORDER": "#2A5645",
            "G13_HEADER_TEXT": "#84DAFA",
            "G13_KEY_HOVER_BG": "#214034",
            "G13_KEY_HOVER_BORDER": "#406E5B",
            "G13_KEY_ALT_BG": "#0E1F18",
            "SUBJOB_TEXT": "#95D1FF",
            "CHIP_HIGHLIGHT": "#FFFFFF",
            "LAYOUT_HIDDEN_OUTLINE": "#396150",
            "LAYOUT_OTHER_OUTLINE": "#638F7B",
            "LAYOUT_SCREEN_BORDER": "#325A49",
            "LAYOUT_CANVAS_BG": "#08120E",
        },
    },
    "amethyst": {
        "name": "Amethyst",
        "dark_caption": True,
        "colors": {
            "BG": "#140E1D",
            "SURFACE": "#1E162B",
            "SURFACE_2": "#2A1F3B",
            "BORDER": "#43335C",
            "TEXT": "#F7EEFD",
            "MUTED": "#C5B4D6",
            "FAINT": "#9D8CB0",
            "ACCENT": "#D79FF5",
            "ACCENT_STRONG": "#BC7CE0",
            "GOLD": "#E9C05B",
            "SUCCESS": "#47DF9C",
            "WARNING": "#F9A72E",
            "DANGER": "#FF7E8F",
            "NAV_SELECTED_BG": "#2F2340",
            "ICON_FALLBACK_HALO": "#0C0813",
            "CONTROL_HOVER_BG": "#35284B",
            "CONTROL_HOVER_BORDER": "#614B82",
            "GHOST_BG": "#241A33",
            "GHOST_TEXT": "#DDD0EA",
            "TABLE_STRIPE": "#241B34",
            "CHECKBOX_BORDER": "#6E5691",
            "GHOST_DISABLED_BORDER": "rgba(67, 51, 92, 0.55)",
            "CHECKED_PILL_BORDER": "rgba(215, 159, 245, 0.55)",
            "SELECTED_WASH": "rgba(215, 159, 245, 0.10)",
            "WARNING_BORDER": "rgba(249, 167, 46, 0.35)",
            "WARNING_WASH": "rgba(249, 167, 46, 0.08)",
            "SUCCESS_BORDER": "rgba(71, 223, 156, 0.3)",
            "SUCCESS_WASH": "rgba(71, 223, 156, 0.07)",
            "GOLD_BORDER": "rgba(233, 192, 91, 0.35)",
            "GOLD_WASH": "rgba(233, 192, 91, 0.08)",
            "ACCENT_BORDER": "rgba(215, 159, 245, 0.35)",
            "ACCENT_WASH": "rgba(215, 159, 245, 0.08)",
            "WARNING_PILL_BORDER": "rgba(249, 167, 46, 0.45)",
            "SUCCESS_PILL_BORDER": "rgba(71, 223, 156, 0.4)",
            "GOLD_PILL_BORDER": "rgba(233, 192, 91, 0.45)",
            "ACCENT_PILL_BORDER": "rgba(215, 159, 245, 0.45)",
            "ROW_SELECTION_WASH": "rgba(215, 159, 245, 0.12)",
            "INSET_BG": "#191224",
            "SUBTLE_BORDER": "#322546",
            "CHIP_OUTLINE": "#534072",
            "DISABLED_TAB_TEXT": "#6F5D88",
            "INFO_PANEL_BORDER": "#392B4F",
            "MAGIC_TEXT": "#9EAFFF",
            "ACCESSORY_HOVER_BG": "#241A33",
            "G13_HEADER_BG": "#0F0A17",
            "G13_HEADER_BORDER": "#4D376B",
            "G13_HEADER_TEXT": "#E2B5FA",
            "G13_KEY_HOVER_BG": "#35284B",
            "G13_KEY_HOVER_BORDER": "#614B82",
            "G13_KEY_ALT_BG": "#191224",
            "SUBJOB_TEXT": "#A2CEFF",
            "CHIP_HIGHLIGHT": "#FFFFFF",
            "LAYOUT_HIDDEN_OUTLINE": "#554372",
            "LAYOUT_OTHER_OUTLINE": "#816DA0",
            "LAYOUT_SCREEN_BORDER": "#4B3A66",
            "LAYOUT_CANVAS_BG": "#100B18",
        },
    },
    "midnight": {
        "name": "Midnight",
        "dark_caption": True,
        "colors": {
            "BG": "#070A12",
            "SURFACE": "#0E1321",
            "SURFACE_2": "#161E31",
            "BORDER": "#28334E",
            "TEXT": "#ECF0FA",
            "MUTED": "#9EABC8",
            "FAINT": "#818EAD",
            "ACCENT": "#9BB8F2",
            "ACCENT_STRONG": "#789CE5",
            "GOLD": "#E0B452",
            "SUCCESS": "#3AD69A",
            "WARNING": "#F5A21E",
            "DANGER": "#F87171",
            "NAV_SELECTED_BG": "#182135",
            "ICON_FALLBACK_HALO": "#04060B",
            "CONTROL_HOVER_BG": "#1F2942",
            "CONTROL_HOVER_BORDER": "#415178",
            "GHOST_BG": "#121829",
            "GHOST_TEXT": "#C6D0E5",
            "TABLE_STRIPE": "#111727",
            "CHECKBOX_BORDER": "#50628C",
            "GHOST_DISABLED_BORDER": "rgba(40, 51, 78, 0.55)",
            "CHECKED_PILL_BORDER": "rgba(155, 184, 242, 0.55)",
            "SELECTED_WASH": "rgba(155, 184, 242, 0.10)",
            "WARNING_BORDER": "rgba(245, 162, 30, 0.35)",
            "WARNING_WASH": "rgba(245, 162, 30, 0.08)",
            "SUCCESS_BORDER": "rgba(58, 214, 154, 0.3)",
            "SUCCESS_WASH": "rgba(58, 214, 154, 0.07)",
            "GOLD_BORDER": "rgba(224, 180, 82, 0.35)",
            "GOLD_WASH": "rgba(224, 180, 82, 0.08)",
            "ACCENT_BORDER": "rgba(155, 184, 242, 0.35)",
            "ACCENT_WASH": "rgba(155, 184, 242, 0.08)",
            "WARNING_PILL_BORDER": "rgba(245, 162, 30, 0.45)",
            "SUCCESS_PILL_BORDER": "rgba(58, 214, 154, 0.4)",
            "GOLD_PILL_BORDER": "rgba(224, 180, 82, 0.45)",
            "ACCENT_PILL_BORDER": "rgba(155, 184, 242, 0.45)",
            "ROW_SELECTION_WASH": "rgba(155, 184, 242, 0.12)",
            "INSET_BG": "#0A0E19",
            "SUBTLE_BORDER": "#1C2438",
            "CHIP_OUTLINE": "#334264",
            "DISABLED_TAB_TEXT": "#515F80",
            "INFO_PANEL_BORDER": "#212B42",
            "MAGIC_TEXT": "#B99EFF",
            "ACCESSORY_HOVER_BG": "#12192B",
            "G13_HEADER_BG": "#05080F",
            "G13_HEADER_BORDER": "#253454",
            "G13_HEADER_TEXT": "#B2CAFA",
            "G13_KEY_HOVER_BG": "#1F2942",
            "G13_KEY_HOVER_BORDER": "#415178",
            "G13_KEY_ALT_BG": "#0B101C",
            "SUBJOB_TEXT": "#9BC8FC",
            "CHIP_HIGHLIGHT": "#FFFFFF",
            "LAYOUT_HIDDEN_OUTLINE": "#3A4768",
            "LAYOUT_OTHER_OUTLINE": "#627298",
            "LAYOUT_SCREEN_BORDER": "#2F3D5C",
            "LAYOUT_CANVAS_BG": "#05080F",
        },
    },
    "parchment": {
        "name": "Parchment",
        "dark_caption": False,
        "colors": {
            "BG": "#F5EDDA",
            "SURFACE": "#ECE0C6",
            "SURFACE_2": "#E2D3B2",
            "BORDER": "#C2AD86",
            "TEXT": "#261C12",
            "MUTED": "#52412F",
            "FAINT": "#6B5843",
            "ACCENT": "#0F537D",
            "ACCENT_STRONG": "#0A3E5E",
            "GOLD": "#744F00",
            "SUCCESS": "#13663A",
            "WARNING": "#963A00",
            "DANGER": "#A81D29",
            "NAV_SELECTED_BG": "#D5DBD2",
            "ICON_FALLBACK_HALO": "#ECE0C6",
            "CONTROL_HOVER_BG": "#DECDA9",
            "CONTROL_HOVER_BORDER": "#8F754E",
            "GHOST_BG": "#F0E6D0",
            "GHOST_TEXT": "#3D2E1E",
            "TABLE_STRIPE": "#E6D8BA",
            "CHECKBOX_BORDER": "#846C47",
            "GHOST_DISABLED_BORDER": "rgba(194, 173, 134, 0.65)",
            "CHECKED_PILL_BORDER": "rgba(15, 83, 125, 0.60)",
            "SELECTED_WASH": "rgba(15, 83, 125, 0.12)",
            "WARNING_BORDER": "rgba(150, 58, 0, 0.45)",
            "WARNING_WASH": "rgba(150, 58, 0, 0.10)",
            "SUCCESS_BORDER": "rgba(19, 102, 58, 0.42)",
            "SUCCESS_WASH": "rgba(19, 102, 58, 0.10)",
            "GOLD_BORDER": "rgba(116, 79, 0, 0.45)",
            "GOLD_WASH": "rgba(116, 79, 0, 0.10)",
            "ACCENT_BORDER": "rgba(15, 83, 125, 0.45)",
            "ACCENT_WASH": "rgba(15, 83, 125, 0.10)",
            "WARNING_PILL_BORDER": "rgba(150, 58, 0, 0.55)",
            "SUCCESS_PILL_BORDER": "rgba(19, 102, 58, 0.50)",
            "GOLD_PILL_BORDER": "rgba(116, 79, 0, 0.55)",
            "ACCENT_PILL_BORDER": "rgba(15, 83, 125, 0.55)",
            "ROW_SELECTION_WASH": "rgba(15, 83, 125, 0.14)",
            "INSET_BG": "#E4D6B8",
            "SUBTLE_BORDER": "#CEBC98",
            "CHIP_OUTLINE": "#AF976E",
            "DISABLED_TAB_TEXT": "#8F7B5E",
            "INFO_PANEL_BORDER": "#C2AD86",
            "MAGIC_TEXT": "#5A3292",
            "ACCESSORY_HOVER_BG": "#E4D6B8",
            "G13_HEADER_BG": "#DFCFAF",
            "G13_HEADER_BORDER": "#AD946B",
            "G13_HEADER_TEXT": "#0E4B72",
            "G13_KEY_HOVER_BG": "#DECDA9",
            "G13_KEY_HOVER_BORDER": "#8F754E",
            "G13_KEY_ALT_BG": "#E6D8BA",
            "SUBJOB_TEXT": "#1E4D87",
            "CHIP_HIGHLIGHT": "#261C12",
            "LAYOUT_HIDDEN_OUTLINE": "#9B8767",
            "LAYOUT_OTHER_OUTLINE": "#6E5A3E",
            "LAYOUT_SCREEN_BORDER": "#9E865E",
            "LAYOUT_CANVAS_BG": "#EFE4CA",
        },
    },
    "frost": {
        "name": "Frost",
        "dark_caption": False,
        "colors": {
            "BG": "#EAF3F9",
            "SURFACE": "#DCEAF3",
            "SURFACE_2": "#CCE0EE",
            "BORDER": "#A2C0D6",
            "TEXT": "#12263A",
            "MUTED": "#314D64",
            "FAINT": "#446076",
            "ACCENT": "#115487",
            "ACCENT_STRONG": "#0B3F66",
            "GOLD": "#764C00",
            "SUCCESS": "#106540",
            "WARNING": "#9B3F00",
            "DANGER": "#A81D2B",
            "NAV_SELECTED_BG": "#C7DDF0",
            "ICON_FALLBACK_HALO": "#DCEAF3",
            "CONTROL_HOVER_BG": "#C4DAEC",
            "CONTROL_HOVER_BORDER": "#648CAE",
            "GHOST_BG": "#E3EFF7",
            "GHOST_TEXT": "#223D54",
            "TABLE_STRIPE": "#D3E4F0",
            "CHECKBOX_BORDER": "#5B81A0",
            "GHOST_DISABLED_BORDER": "rgba(162, 192, 214, 0.65)",
            "CHECKED_PILL_BORDER": "rgba(17, 84, 135, 0.60)",
            "SELECTED_WASH": "rgba(17, 84, 135, 0.12)",
            "WARNING_BORDER": "rgba(155, 63, 0, 0.45)",
            "WARNING_WASH": "rgba(155, 63, 0, 0.10)",
            "SUCCESS_BORDER": "rgba(16, 101, 64, 0.42)",
            "SUCCESS_WASH": "rgba(16, 101, 64, 0.10)",
            "GOLD_BORDER": "rgba(118, 76, 0, 0.45)",
            "GOLD_WASH": "rgba(118, 76, 0, 0.10)",
            "ACCENT_BORDER": "rgba(17, 84, 135, 0.45)",
            "ACCENT_WASH": "rgba(17, 84, 135, 0.10)",
            "WARNING_PILL_BORDER": "rgba(155, 63, 0, 0.55)",
            "SUCCESS_PILL_BORDER": "rgba(16, 101, 64, 0.50)",
            "GOLD_PILL_BORDER": "rgba(118, 76, 0, 0.55)",
            "ACCENT_PILL_BORDER": "rgba(17, 84, 135, 0.55)",
            "ROW_SELECTION_WASH": "rgba(17, 84, 135, 0.14)",
            "INSET_BG": "#D2E3F0",
            "SUBTLE_BORDER": "#B3CDE0",
            "CHIP_OUTLINE": "#86ACC6",
            "DISABLED_TAB_TEXT": "#7390A8",
            "INFO_PANEL_BORDER": "#A2C0D6",
            "MAGIC_TEXT": "#54308F",
            "ACCESSORY_HOVER_BG": "#D2E3F0",
            "G13_HEADER_BG": "#C6DCEB",
            "G13_HEADER_BORDER": "#83A8C4",
            "G13_HEADER_TEXT": "#0D4975",
            "G13_KEY_HOVER_BG": "#C4DAEC",
            "G13_KEY_HOVER_BORDER": "#648CAE",
            "G13_KEY_ALT_BG": "#D3E4F0",
            "SUBJOB_TEXT": "#1A4882",
            "CHIP_HIGHLIGHT": "#12263A",
            "LAYOUT_HIDDEN_OUTLINE": "#7C9AB2",
            "LAYOUT_OTHER_OUTLINE": "#4C6C86",
            "LAYOUT_SCREEN_BORDER": "#7498B5",
            "LAYOUT_CANVAS_BG": "#E0ECF5",
        },
    },
}
_active_name = DEFAULT_THEME
_colors = THEMES[DEFAULT_THEME]["colors"]
_COLOR_REF = re.compile(r"@([A-Z][A-Z_0-9]*)(?::([0-9.]+))?@")


def __getattr__(name: str) -> str:
    # Painters and models read theme.COLOR when they draw, so they see the current value.
    try:
        return _colors[name]
    except KeyError:
        raise AttributeError(name) from None


def active_name() -> str:
    return _active_name


def display_name(name: str | None = None) -> str:
    key = name if name in THEMES else active_name()
    entry = THEMES[key]
    return entry.get("name") or key.replace("_", " ").replace("-", " ").title()


def is_dark(name: str | None = None) -> bool:
    key = name if name in THEMES else active_name()
    return bool(THEMES[key]["dark_caption"])


def _select(name: str | None) -> None:
    global _active_name, _colors
    _active_name = name if isinstance(name, str) and name in THEMES else DEFAULT_THEME
    _colors = THEMES[_active_name]["colors"]


def tint(color: str, alpha: int) -> QColor:
    result = QColor(color)
    result.setAlpha(alpha)
    return result


def _resolve(template: str) -> str:
    def replace(match):
        name, alpha = match.groups()
        value = _colors.get(name)
        if value is None:
            return match[0]
        if alpha is None:
            return value
        color = QColor(value)
        return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha})"

    return _COLOR_REF.sub(replace, template)


def set_style(widget, template: str) -> None:
    """Set local Qt CSS with references such as @ACCENT@ and @ACCENT:0.10@."""
    rendered = _resolve(template)
    if "@" in template or hasattr(widget, "_theme_style"):
        widget._theme_style = (template, rendered) if "@" in template else None
    widget.setStyleSheet(rendered)


def set_color_text(label, template: str) -> None:
    """Resolve theme references in a rich-text label."""
    rendered = _resolve(template)
    label._theme_text = (template, rendered)
    label.setText(rendered)


# Store the source color role alongside each materialized item brush.
_ITEM_FOREGROUND = Qt.UserRole + 100
_ITEM_BACKGROUND = Qt.UserRole + 101


def _apply_item_color(item, color, alpha, column, background):
    if color:
        color = QColor(_resolve(color))
        if alpha is not None:
            color.setAlpha(alpha)
    args = () if column is None else (column,)
    if background:
        item.setBackground(*args, QBrush(color) if color is not None else QBrush())
    else:
        item.setData(*args, Qt.ForegroundRole, QBrush(color) if color is not None else None)


def set_item_color(item, color: str | None, *, column: int | None = None,
                   background: bool = False, alpha: int | None = None) -> None:
    """Set a table or tree item's color, keeping role-based values live."""
    if color in _colors:
        color = f"@{color}@"
    role = _ITEM_BACKGROUND if background else _ITEM_FOREGROUND
    data = (color, alpha) if color and color.startswith("@") else None
    if column is None:
        item.setData(role, data)
    else:
        item.setData(column, role, data)
    _apply_item_color(item, color, alpha, column, background)


def _refresh_item_colors(widget) -> None:
    from PySide6.QtWidgets import QTableWidget, QTreeWidget, QTreeWidgetItemIterator

    with QSignalBlocker(widget):
        if isinstance(widget, QTreeWidget):
            iterator = QTreeWidgetItemIterator(widget)
            while (item := iterator.value()) is not None:
                for col in range(item.columnCount()):
                    for role, background in ((_ITEM_FOREGROUND, False), (_ITEM_BACKGROUND, True)):
                        if data := item.data(col, role):
                            _apply_item_color(item, *data, col, background)
                iterator += 1
        elif isinstance(widget, QTableWidget):
            for row in range(widget.rowCount()):
                for col in range(widget.columnCount()):
                    if (item := widget.item(row, col)) is not None:
                        for role, background in ((_ITEM_FOREGROUND, False), (_ITEM_BACKGROUND, True)):
                            if data := item.data(role):
                                _apply_item_color(item, *data, None, background)


UI_FONT = "Segoe UI Variable Text"
# Scaled text never goes below 12px (D19), whatever the text scale setting.
MIN_TEXT_PX = 12
TITLE_FONTS = "Cinzel, Cambria, Georgia, serif"


def text_px(v: float, scale: float = 1.0) -> int:
    """A scaled font size in pixels, never under MIN_TEXT_PX."""
    return max(MIN_TEXT_PX, round(v * scale))


def stylesheet(scale: float = 1.0) -> str:
    def px(v):
        return f"{round(v * scale)}px"

    def fpx(v):
        return f"{text_px(v, scale)}px"

    return _resolve(f"""
* {{ font-family: "{UI_FONT}", "Segoe UI"; font-size: {fpx(14)}; color: @TEXT@; }}
QMainWindow, QDialog, #Content {{ background: @BG@; }}
QToolTip {{ background: @SURFACE_2@; color: @TEXT@; border: 1px solid @BORDER@; padding: 4px 8px; }}

/* Sidebar */
#Sidebar {{ background: @SURFACE@; border-right: 1px solid @BORDER@; }}
#Brand {{ font-family: {TITLE_FONTS}; font-size: {fpx(17)}; font-weight: 600; color: @GOLD@; padding: 6px 12px 16px 12px; }}
#NavButton {{ text-align: left; padding: {px(9)} {px(12)}; border: none; border-left: 3px solid transparent;
              border-radius: 6px; color: @MUTED@; background: transparent; }}
#NavButton:hover {{ background: @SURFACE_2@; color: @TEXT@; }}
#NavButton:checked {{ color: @ACCENT@; background: @NAV_SELECTED_BG@; border-left: 3px solid @ACCENT@; }}
#NavSeparator {{ background: @BORDER@; max-height: 1px; margin: 10px 6px; }}

/* Top bar */
#TopBar {{ background: @BG@; border-bottom: 1px solid @BORDER@; }}
#PageTitle {{ font-family: {TITLE_FONTS}; font-size: {fpx(21)}; font-weight: 600; }}
#SectionTitle {{ font-size: {fpx(16)}; font-weight: 600; }}
#Caption, QLabel[muted="true"] {{ color: @MUTED@; font-size: {fpx(12)}; }}
QLabel:disabled, #Caption:disabled {{ color: @FAINT@; }}

/* Buttons */
QPushButton {{ background: @SURFACE_2@; border: 1px solid @BORDER@; border-radius: 6px; padding: {px(6)} {px(14)}; }}
QPushButton:hover {{ background: @CONTROL_HOVER_BG@; border-color: @CONTROL_HOVER_BORDER@; }}
QPushButton:pressed {{ background: @SURFACE@; }}
QPushButton:disabled {{ color: @FAINT@; border-color: @SURFACE_2@; }}
QPushButton[kind="primary"] {{ background: @ACCENT@; color: @BG@; border-color: @ACCENT@; font-weight: 600; }}
QPushButton[kind="primary"]:hover {{ background: @ACCENT_STRONG@; border-color: @ACCENT_STRONG@; }}
QPushButton[kind="primary"]:disabled {{ background: @SURFACE_2@; color: @FAINT@; border-color: @BORDER@; }}
QPushButton[kind="ghost"] {{ background: @GHOST_BG@; border: 1px solid @BORDER@; color: @GHOST_TEXT@; }}
QPushButton[kind="ghost"]:hover {{ background: @CONTROL_HOVER_BG@; border-color: @CONTROL_HOVER_BORDER@; color: @TEXT@; }}
QPushButton[kind="ghost"]:pressed {{ background: @SURFACE@; border-color: @BORDER@; color: @TEXT@; }}
QPushButton[kind="ghost"]:disabled {{ background: transparent; border-color: @GHOST_DISABLED_BORDER@; color: @FAINT@; }}
QPushButton[kind="danger"] {{ color: @DANGER@; }}
QPushButton[ownArrow="true"]::menu-indicator {{ image: none; width: 0px; }}
QPushButton[kind="danger-fill"] {{ background: @DANGER@; color: @BG@; border-color: @DANGER@; font-weight: 600; }}
/* Keyboard focus (A8): after the hover rules so it still shows under the mouse. Filled buttons invert, since a
   cyan focus ring is invisible on a cyan button. */
QPushButton:focus {{ border-color: @ACCENT@; }}
QPushButton[kind="primary"]:focus {{ background: @BG@; color: @ACCENT@; border-color: @ACCENT@; }}
QPushButton[kind="danger-fill"]:focus {{ background: @BG@; color: @DANGER@; border-color: @DANGER@; }}

/* Status pills */
QPushButton[pill="true"], QLabel[pill="true"] {{ border-radius: 11px; padding: 2px 10px; font-size: {fpx(12)};
    font-weight: 500; border: 1px solid @BORDER@; background: @SURFACE@; color: @MUTED@; }}
QPushButton[pill="true"]:hover {{ color: @TEXT@; border-color: @CONTROL_HOVER_BORDER@; }}
QPushButton[pill="true"]:checked {{ color: @ACCENT@; border-color: @CHECKED_PILL_BORDER@;
    background: @SELECTED_WASH@; }}
*[tone="warning"] {{ color: @WARNING@; border-color: @WARNING_BORDER@; background: @WARNING_WASH@; }}
*[tone="success"] {{ color: @SUCCESS@; border-color: @SUCCESS_BORDER@; background: @SUCCESS_WASH@; }}
*[tone="gold"] {{ color: @GOLD@; border-color: @GOLD_BORDER@; background: @GOLD_WASH@; }}
*[tone="accent"] {{ color: @ACCENT@; border-color: @ACCENT_BORDER@; background: @ACCENT_WASH@; }}
QPushButton[pill="true"][tone="warning"], QLabel[pill="true"][tone="warning"] {{ color: @WARNING@; border-color: @WARNING_PILL_BORDER@;
    background: @WARNING_WASH@; }}
QPushButton[pill="true"][tone="accent"], QLabel[pill="true"][tone="accent"] {{ color: @ACCENT@; border-color: @ACCENT_PILL_BORDER@;
    background: @ACCENT_WASH@; }}
QPushButton[pill="true"][tone="success"], QLabel[pill="true"][tone="success"] {{ color: @SUCCESS@; border-color: @SUCCESS_PILL_BORDER@;
    background: @SUCCESS_WASH@; }}
QPushButton[pill="true"][tone="gold"], QLabel[pill="true"][tone="gold"] {{ color: @GOLD@; border-color: @GOLD_PILL_BORDER@;
    background: @GOLD_WASH@; }}

/* Inputs */
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{ background: @SURFACE_2@; border: 1px solid @BORDER@;
    border-radius: 6px; padding: {px(5)} {px(10)}; selection-background-color: @ACCENT_STRONG@; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: @ACCENT@; }}
QComboBox {{ combobox-popup: 0; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: top right; border: none; width: 22px; }}
QComboBox::down-arrow {{ width: 0px; height: 0px; border-left: 5px solid transparent; border-right: 5px solid transparent;
    border-top: 6px solid @MUTED@; margin-right: 6px; }}
QComboBox::down-arrow:hover {{ border-top-color: @TEXT@; }}
QComboBox:disabled {{ color: @FAINT@; background: @SURFACE@; border-color: @SURFACE_2@; }}
QComboBox::down-arrow:disabled {{ border-top-color: @BORDER@; }}
QComboBox QAbstractItemView {{ background: @SURFACE_2@; border: 1px solid @BORDER@; selection-background-color: @CONTROL_HOVER_BG@;
    selection-color: @ACCENT@; outline: none; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator, QListWidget::indicator {{ width: 16px; height: 16px; border-radius: 4px;
    border: 1px solid @CHECKBOX_BORDER@; background: @SURFACE_2@; }}
QCheckBox::indicator:hover, QListWidget::indicator:hover {{ border-color: @ACCENT@; }}
QCheckBox::indicator:checked, QListWidget::indicator:checked {{ background: @ACCENT@; border-color: @ACCENT@; }}
/* I3: a box that can't be ticked yet looks it (faint text, flat outline, no hover glow) */
QCheckBox:disabled, QRadioButton:disabled {{ color: @FAINT@; }}
QCheckBox::indicator:disabled {{ border-color: @BORDER@; background: @SURFACE@; }}
QCheckBox::indicator:checked:disabled {{ background: @BORDER@; border-color: @BORDER@; }}
QSlider::groove:horizontal {{ height: 4px; background: @SURFACE_2@; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: @ACCENT@; width: 14px; margin: -6px 0; border-radius: 7px; }}
QSlider::groove:horizontal:disabled {{ background: @SURFACE@; }}
QSlider::handle:horizontal:disabled {{ background: @FAINT@; }}

/* Tables */
QTableView, QTreeView {{ background: @SURFACE@; alternate-background-color: @TABLE_STRIPE@; border: 1px solid @BORDER@;
    border-radius: 10px; gridline-color: transparent; selection-background-color: @ROW_SELECTION_WASH@;
    selection-color: @TEXT@; outline: none; }}
QTableView::item, QTreeView::item {{ padding: 0 {px(10)}; border: none; }}
QTableView::item:hover, QTreeView::item:hover {{ background: @SURFACE_2@; }}
QHeaderView::section {{ background: @SURFACE@; color: @MUTED@; font-size: {fpx(12)}; font-weight: 600; border: none;
    border-bottom: 1px solid @BORDER@; padding: {px(8)} {px(10)}; }}
QTableCornerButton::section {{ background: @SURFACE@; border: none; }}

/* Segmented control (QTabBar) */
QTabBar::tab {{ background: transparent; color: @MUTED@; padding: {px(7)} {px(16)}; border: 1px solid @BORDER@;
    margin-right: -1px; }}
QTabBar::tab:first {{ border-top-left-radius: 6px; border-bottom-left-radius: 6px; }}
QTabBar::tab:last {{ border-top-right-radius: 6px; border-bottom-right-radius: 6px; }}
QTabBar::tab:selected {{ background: @SELECTED_WASH@; color: @ACCENT@; border-color: @ACCENT_PILL_BORDER@; }}
QTabBar::tab:hover:!selected {{ color: @TEXT@; }}

/* Cards, panels, progress */
#Card, #Panel {{ background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 10px; }}
#CardValue {{ font-size: {fpx(22)}; font-weight: 600; }}
QProgressBar {{ background: @SURFACE_2@; border: none; border-radius: 3px; max-height: 6px; text-align: right; }}
QProgressBar::chunk {{ background: @GOLD@; border-radius: 3px; }}

/* Scrollbars */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: @BORDER@; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: @BORDER@; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; }}
QMenu {{ background: @SURFACE_2@; border: 1px solid @BORDER@; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 4px; }}
QMenu::item:selected {{ background: @CONTROL_HOVER_BG@; color: @ACCENT@; }}
QMenu::item:disabled {{ background: transparent; color: @DISABLED_TAB_TEXT@; }}
QMessageBox QPushButton {{ min-width: {px(72)}; }}
""")


def palette() -> QPalette:
    pal = QPalette()
    for role, color in (
        (QPalette.Window, _colors["BG"]), (QPalette.Base, _colors["SURFACE"]), (QPalette.AlternateBase, _colors["TABLE_STRIPE"]),
        (QPalette.Text, _colors["TEXT"]), (QPalette.WindowText, _colors["TEXT"]), (QPalette.Button, _colors["SURFACE_2"]),
        (QPalette.ButtonText, _colors["TEXT"]), (QPalette.Highlight, _colors["ACCENT_STRONG"]), (QPalette.HighlightedText, _colors["BG"]),
        (QPalette.ToolTipBase, _colors["SURFACE_2"]), (QPalette.ToolTipText, _colors["TEXT"]), (QPalette.PlaceholderText, _colors["FAINT"]),
        (QPalette.Link, _colors["ACCENT"]),
    ):
        pal.setColor(role, QColor(color))
    return pal


# I-35: Qt waits about 700 ms before showing a tooltip, which read as "no tooltip". Quicker, not instant.
TOOLTIP_DELAY_MS = 450


def _style():
    """Fusion with the app's tooltip delay. Deferred import: theme stays importable without QtWidgets."""
    from PySide6.QtWidgets import QProxyStyle, QStyle

    class Style(QProxyStyle):
        def styleHint(self, hint, option=None, widget=None, returnData=None):
            if hint == QStyle.SH_ToolTip_WakeUpDelay:
                return TOOLTIP_DELAY_MS
            return super().styleHint(hint, option, widget, returnData)
    return Style('Fusion')


def apply(app, scale: float = 1.0, name: str | None = None) -> None:
    """Initialize application styling before constructing the desktop windows."""
    _select(name)
    app._theme_scale = scale
    from . import keys   # deferred: keys imports QtWidgets, theme stays importable without it
    app.setStyle(_style())
    app.setPalette(palette())
    app.setFont(QFont(UI_FONT, 10))
    previous, app._theme_sheet = getattr(app, "_theme_sheet", ""), ""
    for window in app.topLevelWidgets() if previous else ():
        if window.styleSheet().startswith(previous):
            window.setStyleSheet(window.styleSheet().removeprefix(previous))
    app.setStyleSheet(stylesheet(scale))
    keys.install(app)   # Enter and the number-pad Enter press the focused button (I-36)


def current_sheet(app) -> str:
    """The app-wide sheet in use now, wherever it is attached (see _restyle)."""
    return getattr(app, "_theme_sheet", "") or app.styleSheet()


def _restyle(app, sheet: str) -> None:
    """Give the open windows a new app sheet.

    QApplication.setStyleSheet restyles every widget once per ancestor (about 15 s with every page open). A window's
    own sheet is one pass and wins over the app's, so running windows carry the new sheet themselves. Windows with a
    parent inherit it; style_new_window covers a parentless window opened later.
    """
    windows = [w for w in app.topLevelWidgets() if w.parentWidget() is None]
    if not windows:
        app._theme_sheet = ""
        app.setStyleSheet(sheet)
        return
    previous = getattr(app, "_theme_sheet", "")
    app._theme_sheet = sheet
    for window in windows:
        window.setStyleSheet(sheet + window.styleSheet().removeprefix(previous))


def style_new_window(app, window) -> None:
    """A parentless window opened after a switch would otherwise get the sheet the app started with."""
    sheet = getattr(app, "_theme_sheet", "")
    if sheet and window.isWindow() and window.parentWidget() is None and not window.styleSheet().startswith(sheet):
        window.setStyleSheet(sheet + window.styleSheet())


def set_text_scale(app, scale: float) -> None:
    app._theme_scale = scale
    _restyle(app, stylesheet(scale))


def switch(app, name: str | None) -> str:
    """Recolor the open desktop UI in place and return the resolved setting name."""
    previous = active_name()
    _select(name)
    if active_name() == previous:
        return active_name()
    app.setPalette(palette())
    _restyle(app, stylesheet(getattr(app, "_theme_scale", 1.0)))
    from PySide6.QtWidgets import QTableWidget, QTreeWidget

    for widget in app.allWidgets():
        style = getattr(widget, "_theme_style", None)
        if style and widget.styleSheet() == style[1]:
            set_style(widget, style[0])
        text = getattr(widget, "_theme_text", None)
        if text and widget.text() == text[1]:
            set_color_text(widget, text[0])
        if isinstance(widget, (QTableWidget, QTreeWidget)):
            _refresh_item_colors(widget)
        if getattr(widget, "_theme_caption", False):
            _set_caption(widget)
        refresh = getattr(widget, "_refresh_theme", None)
        if refresh is not None:
            refresh()
    return active_name()


def fit_buttons(box) -> None:
    """I28: a QMessageBox squeezes long custom button labels to an equal width ("e the slot a");
    a minimum of each button's own size keeps every word showing and widens the box instead."""
    for button in box.buttons():
        button.ensurePolished()
        button.setMinimumWidth(button.sizeHint().width())


def title_bar(widget) -> None:
    """Style this native caption now and on subsequent theme changes."""
    widget._theme_caption = True
    _set_caption(widget)


def _set_caption(widget) -> None:
    if sys.platform != "win32":
        return
    try:
        hwnd = int(widget.winId())
        dwm = ctypes.windll.dwmapi
        on = ctypes.c_int(THEMES[active_name()]["dark_caption"])
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(on), ctypes.sizeof(on))   # DWMWA_USE_IMMERSIVE_DARK_MODE
        bg = QColor(_colors["BG"])
        caption = ctypes.c_int(bg.red() | (bg.green() << 8) | (bg.blue() << 16))
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))  # DWMWA_CAPTION_COLOR
    except (AttributeError, OSError):
        pass
