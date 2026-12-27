# -*- coding: utf-8 -*-
"""
面部几何特征分析引擎
基于 MediaPipe FaceLandmarker（478 个关键点）+ 几何比例规则推断：
脸型、眼型、鼻型、嘴型、眉形、三庭五眼比例与五官位置。

模型文件 face_landmarker.task 随项目提供，完全离线可用；缺失时会自动下载。
"""

from __future__ import annotations

import base64
import math
import os
import urllib.request
from dataclasses import dataclass, asdict
from typing import Dict, List, Tuple, Any, Optional

import cv2
import numpy as np

try:
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions as MpBaseOptions
    from mediapipe.tasks.python import vision as mp_vision
    HAS_MEDIAPIPE = True
except Exception as exc:  # pragma: no cover
    mp = None
    MpBaseOptions = None
    mp_vision = None
    HAS_MEDIAPIPE = False
    IMPORT_ERROR = str(exc)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "face_landmarker.task")
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/"
             "face_landmarker/float16/1/face_landmarker.task")

# ---- MediaPipe Face Mesh 标准关键点轮廓索引（经实测校验） ----
OVAL_IDS = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288,
            397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
            172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
LIPS_OUTER_IDS = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375,
                  291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
LIPS_INNER_IDS = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324,
                  308, 415, 310, 311, 312, 13, 82, 81, 80, 191]
# 画面左眼（人物右眼）与画面右眼（人物左眼）
EYE_IMG_LEFT_IDS = [33, 7, 163, 144, 145, 153, 154, 155,
                    133, 173, 157, 158, 159, 160, 161, 246]
EYE_IMG_RIGHT_IDS = [362, 382, 381, 380, 374, 373, 390, 249,
                     263, 466, 388, 387, 386, 385, 384, 398]
# 画面左眉（人物右眉）上下缘；画面右眉（人物左眉）上下缘
BROW_IMG_LEFT_UPPER = [70, 63, 105, 66, 107]
BROW_IMG_LEFT_LOWER = [55, 65, 52, 53, 46]
BROW_IMG_RIGHT_UPPER = [336, 296, 334, 293, 300]
BROW_IMG_RIGHT_LOWER = [276, 283, 282, 295, 285]


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def _ensure_model() -> str:
    """确保离线模型文件存在；不存在时自动下载一次。"""
    if os.path.exists(MODEL_PATH) and os.path.getsize(MODEL_PATH) > 1024 * 1024:
        return MODEL_PATH
    print("[FaceAnalyzer] 正在下载 FaceLandmarker 模型（约 3.6MB）...")
    urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
    return MODEL_PATH


def _closed_edges(ids: List[int]) -> List[Tuple[int, int]]:
    return [(ids[i], ids[(i + 1) % len(ids)]) for i in range(len(ids))]


def _polyline_edges(ids: List[int]) -> List[Tuple[int, int]]:
    return [(ids[i], ids[i + 1]) for i in range(len(ids) - 1)]


def _gauss(value: float, center: float, sigma: float) -> float:
    return math.exp(-0.5 * ((value - center) / sigma) ** 2)


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _r(x: float, n: int = 3) -> float:
    return round(float(x), n)


def _pick_best(scores: Dict[str, float]) -> Tuple[str, float]:
    """返回得分最高的类别及其相对次优类别的判定确信度（0~1）。"""
    if not scores:
        return "未知", 0.0
    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best, best_s = ordered[0]
    second_s = ordered[1][1] if len(ordered) > 1 else 0.0
    margin = (best_s - second_s) / max(best_s, 1e-6)
    conf = _clamp(0.50 + 0.48 * (max(margin, 0.0) ** 0.75))
    return best, _r(conf)


def _chinese_font() -> Optional[str]:
    candidates = [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/simsun.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


# ---------------------------------------------------------------------------
# 核心分析器
# ---------------------------------------------------------------------------

@dataclass
class FaceMetrics:
    """所有中间测量值，方便调试与二次开发。"""
    face_width: float = 0.0
    face_height: float = 0.0
    ratio_h_w: float = 0.0
    forehead_width: float = 0.0
    cheek_width: float = 0.0
    jaw_width: float = 0.0
    chin_width: float = 0.0
    jaw_to_cheek: float = 0.0
    forehead_to_cheek: float = 0.0
    chin_to_jaw: float = 0.0
    eye_width: float = 0.0
    eye_height: float = 0.0
    eye_ratio: float = 0.0
    eye_tilt_deg: float = 0.0
    intercanthal: float = 0.0
    interpupillary: float = 0.0
    eye_to_face: float = 0.0
    nose_length: float = 0.0
    nose_length_ratio: float = 0.0
    alar_width: float = 0.0
    alar_to_intercanthal: float = 0.0
    nose_tip_width: float = 0.0
    nose_tip_to_alar: float = 0.0
    mouth_width: float = 0.0
    mouth_height: float = 0.0
    mouth_width_ratio: float = 0.0
    mouth_thickness_ratio: float = 0.0
    upper_lip: float = 0.0
    lower_lip: float = 0.0
    mouth_tilt_deg: float = 0.0
    brow_length: float = 0.0
    brow_arch: float = 0.0
    brow_arch_ratio: float = 0.0
    brow_tilt_deg: float = 0.0
    brow_thickness: float = 0.0
    brow_eye_gap: float = 0.0
    brow_eye_gap_ratio: float = 0.0
    upper_third: float = 0.0
    middle_third: float = 0.0
    lower_third: float = 0.0
    third_balance: float = 0.0
    five_eye_units: float = 0.0
    yaw_index: float = 0.0
    roll_deg: float = 0.0


class FaceAnalyzer:
    def __init__(self, min_detection_confidence: float = 0.45):
        if not HAS_MEDIAPIPE:
            raise RuntimeError("MediaPipe 未安装，请执行: pip install mediapipe")
        model = _ensure_model()
        options = mp_vision.FaceLandmarkerOptions(
            base_options=MpBaseOptions(model_asset_path=model),
            num_faces=3,
            min_face_detection_confidence=min_detection_confidence,
            min_face_presence_confidence=min_detection_confidence,
            min_tracking_confidence=0.5,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
        )
        self.landmarker = mp_vision.FaceLandmarker.create_from_options(options)

        self.OVAL = OVAL_IDS
        self.LIPS = sorted(set(LIPS_OUTER_IDS + LIPS_INNER_IDS))
        self.EYE_IMG_LEFT = EYE_IMG_LEFT_IDS
        self.EYE_IMG_RIGHT = EYE_IMG_RIGHT_IDS
        self.BROW_L_UPPER = BROW_IMG_LEFT_UPPER
        self.BROW_L_LOWER = BROW_IMG_LEFT_LOWER
        self.BROW_R_UPPER = BROW_IMG_RIGHT_UPPER
        self.BROW_R_LOWER = BROW_IMG_RIGHT_LOWER
        self.OVAL_EDGES = _closed_edges(OVAL_IDS)
        self.LIPS_EDGES = _closed_edges(LIPS_OUTER_IDS) + _closed_edges(LIPS_INNER_IDS)
        self.EYE_L_EDGES = _closed_edges(EYE_IMG_LEFT_IDS)
        self.EYE_R_EDGES = _closed_edges(EYE_IMG_RIGHT_IDS)
        self.BROW_L_EDGES = _polyline_edges(BROW_IMG_LEFT_UPPER) + _polyline_edges(BROW_IMG_LEFT_LOWER)
        self.BROW_R_EDGES = _polyline_edges(BROW_IMG_RIGHT_UPPER) + _polyline_edges(BROW_IMG_RIGHT_LOWER)

    def __del__(self):
        try:
            if getattr(self, "landmarker", None) is not None:
                self.landmarker.close()
        except Exception:
            pass

    # ---- 关键点检测 ----

    def detect(self, bgr: np.ndarray):
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w = bgr.shape[:2]
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        results = self.landmarker.detect(mp_image)
        if not results.face_landmarks:
            return None
        best = None
        best_area = -1.0
        for face in results.face_landmarks:
            arr = np.array([[p.x * w, p.y * h] for p in face], dtype=np.float64)
            area = (arr[:, 0].max() - arr[:, 0].min()) * (arr[:, 1].max() - arr[:, 1].min())
            if area > best_area:
                best_area = area
                best = arr
        return best

    # ---- 几何计算 ----

    def _width_band(self, oval: np.ndarray, top: float, fh: float,
                    lo: float, hi: float) -> float:
        sel = oval[(oval[:, 1] >= top + lo * fh) & (oval[:, 1] <= top + hi * fh)]
        if len(sel) < 2:
            return 0.0
        return float(sel[:, 0].max() - sel[:, 0].min())

    @staticmethod
    def _eye_geometry(eye_pts: np.ndarray, center_x: float):
        min_x, max_x = float(eye_pts[:, 0].min()), float(eye_pts[:, 0].max())
        ew = max_x - min_x
        leftmost = eye_pts[eye_pts[:, 0].argmin()]
        rightmost = eye_pts[eye_pts[:, 0].argmax()]
        if abs(leftmost[0] - center_x) < abs(rightmost[0] - center_x):
            inner, outer = leftmost, rightmost
        else:
            inner, outer = rightmost, leftmost
        mid = eye_pts[(eye_pts[:, 0] >= min_x + 0.22 * ew) & (eye_pts[:, 0] <= min_x + 0.78 * ew)]
        if len(mid) >= 2:
            eh = float(mid[:, 1].max() - mid[:, 1].min())
            upper_y = float(mid[:, 1].min())
            lower_y = float(mid[:, 1].max())
        else:
            eh = float(eye_pts[:, 1].max() - eye_pts[:, 1].min())
            upper_y = float(eye_pts[:, 1].min())
            lower_y = float(eye_pts[:, 1].max())
        # 上挑角：外眼角相对内眼角的抬高角（正=上挑，负=下垂）
        tilt = math.degrees(math.atan2(inner[1] - outer[1], ew))
        return {
            "width": ew, "height": eh, "tilt": tilt,
            "inner": inner, "outer": outer,
            "center": np.array([(min_x + max_x) / 2, (upper_y + lower_y) / 2]),
            "upper_y": upper_y, "lower_y": lower_y,
            "min_x": min_x, "max_x": max_x,
        }

    @staticmethod
    def _brow_geometry(brow_pts: np.ndarray, upper_ids: List[int], lower_ids: List[int],
                       center_x: float, eye: dict):
        upper_all = brow_pts[upper_ids]
        lower_all = brow_pts[lower_ids]
        all_pts = np.vstack([upper_all, lower_all])
        bl = float(all_pts[:, 0].max() - all_pts[:, 0].min())
        upper = upper_all[np.argsort(upper_all[:, 0])]
        lower = lower_all[np.argsort(lower_all[:, 0])]

        def inner_outer(arr):
            return (arr[0], arr[-1]) if abs(arr[0, 0] - center_x) < abs(arr[-1, 0] - center_x) \
                else (arr[-1], arr[0])

        inner_u, outer_u = inner_outer(upper)
        inner_l, outer_l = inner_outer(lower)
        if abs(outer_u[0] - inner_u[0]) > 1e-6:
            line_y = inner_u[1] + (outer_u[1] - inner_u[1]) * \
                     (upper[:, 0] - inner_u[0]) / (outer_u[0] - inner_u[0])
            arch = max(0.0, float(np.max(line_y - upper[:, 1])))
        else:
            arch = 0.0
        x0 = max(float(upper[0, 0]), float(lower[0, 0]))
        x1 = min(float(upper[-1, 0]), float(lower[-1, 0]))
        if x1 > x0:
            xs = np.linspace(x0, x1, 9)
            uy = np.interp(xs, upper[:, 0], upper[:, 1])
            ly = np.interp(xs, lower[:, 0], lower[:, 1])
            thickness = float(np.mean(np.maximum(0.0, ly - uy)))
            lower_mid_y = float(np.mean(ly))
        else:
            thickness = float(np.mean(lower[:, 1] - upper[:, 1]))
            lower_mid_y = float(np.mean(lower[:, 1]))
        inner_y = (inner_u[1] + inner_l[1]) / 2
        outer_y = (outer_u[1] + outer_l[1]) / 2
        tilt = math.degrees(math.atan2(inner_y - outer_y, bl))
        gap = eye["upper_y"] - lower_mid_y
        return {
            "length": bl, "arch": arch, "tilt": tilt,
            "thickness": thickness, "gap": gap,
            "inner": inner_u, "outer": outer_u,
        }

    def _measure(self, lm: np.ndarray) -> Tuple[FaceMetrics, Dict[str, Any]]:
        m = FaceMetrics()
        oval = lm[self.OVAL]
        top = float(oval[:, 1].min())
        bottom = float(oval[:, 1].max())
        left = float(oval[:, 0].min())
        right = float(oval[:, 0].max())
        center_x = (left + right) / 2
        m.face_width = right - left
        m.face_height = bottom - top
        m.ratio_h_w = m.face_height / max(m.face_width, 1e-6)

        m.forehead_width = self._width_band(oval, top, m.face_height, 0.15, 0.30)
        m.cheek_width = self._width_band(oval, top, m.face_height, 0.35, 0.55)
        m.jaw_width = self._width_band(oval, top, m.face_height, 0.66, 0.84)
        m.chin_width = self._width_band(oval, top, m.face_height, 0.91, 0.99)
        m.jaw_to_cheek = m.jaw_width / max(m.cheek_width, 1e-6)
        m.forehead_to_cheek = m.forehead_width / max(m.cheek_width, 1e-6)
        m.chin_to_jaw = m.chin_width / max(m.jaw_width, 1e-6)

        e_img_left = self._eye_geometry(lm[self.EYE_IMG_LEFT], center_x)
        e_img_right = self._eye_geometry(lm[self.EYE_IMG_RIGHT], center_x)
        eyes = [e_img_left, e_img_right]
        m.eye_width = float(np.mean([e["width"] for e in eyes]))
        m.eye_height = float(np.mean([e["height"] for e in eyes]))
        m.eye_ratio = m.eye_width / max(m.eye_height, 1e-6)
        m.eye_tilt_deg = float(np.mean([e["tilt"] for e in eyes]))
        m.intercanthal = abs(float(e_img_left["inner"][0] - e_img_right["inner"][0]))
        m.interpupillary = abs(float(e_img_left["center"][0] - e_img_right["center"][0]))
        m.eye_to_face = m.eye_width / max(m.face_width, 1e-6)

        b_img_left = self._brow_geometry(lm, self.BROW_L_UPPER, self.BROW_L_LOWER, center_x, e_img_left)
        b_img_right = self._brow_geometry(lm, self.BROW_R_UPPER, self.BROW_R_LOWER, center_x, e_img_right)
        brows = [b_img_left, b_img_right]
        m.brow_length = float(np.mean([b["length"] for b in brows]))
        m.brow_arch = float(np.mean([b["arch"] for b in brows]))
        m.brow_arch_ratio = m.brow_arch / max(m.brow_length, 1e-6)
        m.brow_tilt_deg = float(np.mean([b["tilt"] for b in brows]))
        m.brow_thickness = float(np.mean([b["thickness"] for b in brows]))
        m.brow_eye_gap = float(np.mean([b["gap"] for b in brows]))
        m.brow_eye_gap_ratio = m.brow_eye_gap / max(m.eye_height, 1e-6)

        nose_tip = lm[1]
        nasion = lm[168]
        ala_l = lm[98]
        ala_r = lm[327]
        tip_l = lm[129]
        tip_r = lm[358]
        m.nose_length = abs(float(nose_tip[1] - nasion[1]))
        m.nose_length_ratio = m.nose_length / max(m.face_height, 1e-6)
        m.alar_width = abs(float(ala_l[0] - ala_r[0]))
        m.alar_to_intercanthal = m.alar_width / max(m.intercanthal, 1e-6)
        m.nose_tip_width = abs(float(tip_l[0] - tip_r[0]))
        m.nose_tip_to_alar = m.nose_tip_width / max(m.alar_width, 1e-6)

        lips = lm[self.LIPS]
        mouth_left = lips[lips[:, 0].argmin()]
        mouth_right = lips[lips[:, 0].argmax()]
        m.mouth_width = abs(float(mouth_right[0] - mouth_left[0]))
        m.mouth_height = float(lips[:, 1].max() - lips[:, 1].min())
        m.mouth_width_ratio = m.mouth_width / max(m.face_width, 1e-6)
        m.mouth_thickness_ratio = m.mouth_height / max(m.mouth_width, 1e-6)
        seam_y = float((lm[13][1] + lm[14][1]) / 2)
        m.upper_lip = max(0.0, seam_y - float(lips[:, 1].min()))
        m.lower_lip = max(0.0, float(lips[:, 1].max()) - seam_y)
        # 嘴角上扬角（正=微笑唇，负=下垂）
        eye_line_tilt = math.degrees(math.atan2(
            (e_img_right["center"][1] - e_img_left["center"][1]),
            max(e_img_right["center"][0] - e_img_left["center"][0], 1e-6)))
        mouth_line_tilt = math.degrees(math.atan2(
            (mouth_right[1] - mouth_left[1]),
            max(mouth_right[0] - mouth_left[0], 1e-6)))
        m.mouth_tilt_deg = eye_line_tilt - mouth_line_tilt

        brow_y = float(np.mean([b["inner"][1] for b in brows]))
        m.upper_third = brow_y - top
        m.middle_third = nose_tip[1] - brow_y
        m.lower_third = bottom - nose_tip[1]
        ideal = max((m.upper_third + m.middle_third + m.lower_third) / 3, 1e-6)
        m.third_balance = float(np.std([m.upper_third, m.middle_third, m.lower_third]) / ideal)
        m.five_eye_units = m.face_width / max(m.eye_width, 1e-6)

        eye_mid_x = float((e_img_left["center"][0] + e_img_right["center"][0]) / 2)
        m.yaw_index = abs(float(nose_tip[0] - eye_mid_x)) / max(m.interpupillary, 1e-6)
        m.roll_deg = abs(eye_line_tilt)

        geo = {
            "oval": oval, "eyes": eyes, "brows": brows, "lips": lips,
            "nose_tip": nose_tip, "nasion": nasion, "ala_l": ala_l, "ala_r": ala_r,
            "forehead_y": top, "brow_y": brow_y, "nose_base_y": float(nose_tip[1]),
            "chin_y": bottom, "center_x": center_x,
            "top": top, "bottom": bottom, "left": left, "right": right,
        }
        return m, geo

    # ---- 肤色 / 肤质客观测量（用于逐人定制底妆与配色冷暖） ----

    @staticmethod
    def _measure_skin(bgr: np.ndarray, lm: np.ndarray, geo: Dict[str, Any]) -> Dict[str, Any]:
        """在额中、双颊、下巴取不受五官干扰的小块皮肤，测得明度、冷暖与匀净度。"""
        h, w = bgr.shape[:2]
        top, bottom = geo["top"], geo["bottom"]
        cx = geo["center_x"]
        fw = float(geo["right"] - geo["left"])
        fh = max(bottom - top, 1.0)
        brow_y = geo["brow_y"]
        rad = max(3, int(round(0.022 * fw)))
        spots = [
            (cx, brow_y - 0.42 * (brow_y - top)),            # 额中（眉上、发际线下）
            (cx - 0.29 * fw, top + 0.60 * fh),                # 左颊
            (cx + 0.29 * fw, top + 0.60 * fh),                # 右颊
            (cx, bottom - 0.11 * fh),                         # 下巴
        ]
        samples, patch_std = [], []
        for sx, sy in spots:
            x0, x1 = int(sx - rad), int(sx + rad)
            y0, y1 = int(sy - rad), int(sy + rad)
            if x0 < 0 or y0 < 0 or x1 > w or y1 > h:
                continue
            patch = bgr[y0:y1, x0:x1].astype(np.float32) / 255.0
            rgb = patch[..., ::-1]
            samples.append(np.median(rgb.reshape(-1, 3), axis=0))
            luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
            patch_std.append(float(luma.std()))
        if not samples:
            return {"brightness": 0.70, "warmth": 0.12, "evenness": 0.6,
                    "tone": "自然肤色", "evidence": "肤色采样不足，采用中性默认值"}
        arr = np.array(samples, dtype=np.float32)
        base = np.median(arr, axis=0)
        brightness = float(0.299 * base[0] + 0.587 * base[1] + 0.114 * base[2])
        warmth = float(base[0] - base[2])              # 红-蓝差：越大越暖黄
        uneven = float(np.std(arr.mean(axis=1))) + 0.55 * float(np.mean(patch_std))
        evenness = float(np.clip(1.0 - uneven / 0.16, 0.0, 1.0))
        if brightness >= 0.78 and warmth < 0.14:
            tone = "冷调白皙皮"
        elif brightness >= 0.74:
            tone = "明亮暖白皮" if warmth >= 0.14 else "明亮中性皮"
        elif warmth >= 0.20:
            tone = "暖黄皮"
        elif warmth < 0.11:
            tone = "冷调自然皮"
        else:
            tone = "中性自然皮"
        return {
            "brightness": round(brightness, 3),
            "warmth": round(warmth, 3),
            "evenness": round(evenness, 3),
            "tone": tone,
            "evidence": "明度 %.2f、冷暖(R-B) %.2f、匀净度 %.2f" % (brightness, warmth, evenness),
        }

    # ---- 分类判定 ----

    @staticmethod
    def classify_face_shape(m: FaceMetrics) -> Tuple[str, float, Dict[str, float]]:
        s = {
            "圆脸": (1.5 * _gauss(m.ratio_h_w, 1.16, 0.13)
                     + 1.4 * _gauss(m.jaw_to_cheek, 0.94, 0.09)
                     + 0.7 * _gauss(m.chin_to_jaw, 0.72, 0.14)),
            "方脸": (1.3 * _gauss(m.ratio_h_w, 1.25, 0.14)
                     + 1.6 * _gauss(m.jaw_to_cheek, 0.97, 0.065)
                     + 0.8 * _gauss(m.chin_to_jaw, 0.68, 0.13)),
            "鹅蛋脸": (1.5 * _gauss(m.ratio_h_w, 1.38, 0.11)
                       + 1.4 * _gauss(m.jaw_to_cheek, 0.79, 0.075)
                       + 0.8 * _gauss(m.forehead_to_cheek, 0.98, 0.08)),
            "瓜子脸/心形脸": (1.2 * _gauss(m.ratio_h_w, 1.42, 0.14)
                             + 1.6 * _gauss(m.jaw_to_cheek, 0.64, 0.085)
                             + 1.0 * _gauss(m.forehead_to_cheek, 1.05, 0.08)
                             + 0.6 * _gauss(m.chin_to_jaw, 0.45, 0.16)),
            "长脸": (1.8 * _gauss(m.ratio_h_w, 1.62, 0.12)
                     + 0.9 * _gauss(m.jaw_to_cheek, 0.80, 0.10)),
            "菱形脸": (1.5 * _gauss(m.forehead_to_cheek, 0.86, 0.07)
                       + 1.4 * _gauss(m.jaw_to_cheek, 0.80, 0.08)
                       + 0.8 * _gauss(m.ratio_h_w, 1.38, 0.14)),
        }
        name, conf = _pick_best(s)
        return name, conf, {k: _r(v) for k, v in s.items()}

    @staticmethod
    def classify_eye(m: FaceMetrics) -> Tuple[str, float, List[str], Dict[str, float]]:
        s = {
            "圆眼": 1.6 * _gauss(m.eye_ratio, 2.05, 0.28),
            "杏眼": 1.6 * _gauss(m.eye_ratio, 2.55, 0.28),
            "丹凤眼": 1.4 * _gauss(m.eye_ratio, 3.10, 0.35) + 0.5 * _gauss(m.eye_tilt_deg, 7.0, 5.0),
            "细长眼": 1.5 * _gauss(m.eye_ratio, 3.35, 0.40) + 0.4 * _gauss(m.eye_height / max(m.face_height, 1e-6), 0.035, 0.012),
        }
        name, conf = _pick_best(s)
        tags = []
        if m.eye_tilt_deg > 4:
            tags.append("眼尾上挑")
        elif m.eye_tilt_deg < -4:
            tags.append("眼尾下垂")
        if m.eye_to_face < 0.175:
            tags.append("偏小眼型")
        elif m.eye_to_face > 0.215:
            tags.append("偏大眼型")
        if m.brow_eye_gap_ratio < 0.85:
            tags.append("眉眼间距偏近")
        elif m.brow_eye_gap_ratio > 1.65:
            tags.append("眉眼间距偏宽")
        return name, conf, tags, {k: _r(v) for k, v in s.items()}

    @staticmethod
    def classify_nose(m: FaceMetrics) -> Tuple[str, float, List[str], Dict[str, float]]:
        s = {
            "小巧精致鼻": (1.5 * _gauss(m.alar_to_intercanthal, 0.82, 0.10)
                           + 1.0 * _gauss(m.nose_length_ratio, 0.31, 0.035)),
            "标准直鼻": (1.3 * _gauss(m.alar_to_intercanthal, 0.98, 0.10)
                         + 1.2 * _gauss(m.nose_length_ratio, 0.34, 0.035)),
            "宽鼻翼": (1.7 * _gauss(m.alar_to_intercanthal, 1.18, 0.10)
                       + 0.5 * _gauss(m.nose_tip_to_alar, 0.62, 0.12)),
            "长鼻": (1.6 * _gauss(m.nose_length_ratio, 0.40, 0.035)
                     + 0.6 * _gauss(m.alar_to_intercanthal, 0.92, 0.12)),
            "短鼻": (1.6 * _gauss(m.nose_length_ratio, 0.28, 0.030)
                     + 0.5 * _gauss(m.alar_to_intercanthal, 1.02, 0.12)),
            "圆润蒜头鼻": (1.4 * _gauss(m.nose_tip_to_alar, 0.78, 0.09)
                           + 0.8 * _gauss(m.alar_to_intercanthal, 1.08, 0.12)),
        }
        name, conf = _pick_best(s)
        tags = []
        if m.alar_to_intercanthal > 1.12:
            tags.append("鼻翼偏宽")
        if m.nose_length_ratio > 0.38:
            tags.append("鼻梁偏长")
        elif m.nose_length_ratio < 0.29:
            tags.append("鼻梁偏短")
        if m.nose_tip_to_alar > 0.74:
            tags.append("鼻头圆润")
        tags.append("鼻梁高度需侧脸确认")
        return name, conf, tags, {k: _r(v) for k, v in s.items()}

    @staticmethod
    def classify_mouth(m: FaceMetrics) -> Tuple[str, float, List[str], Dict[str, float]]:
        s = {
            "樱桃小嘴": (1.6 * _gauss(m.mouth_width_ratio, 0.34, 0.035)
                         + 0.7 * _gauss(m.mouth_thickness_ratio, 0.28, 0.07)),
            "饱满厚唇": (1.6 * _gauss(m.mouth_thickness_ratio, 0.38, 0.055)
                         + 0.6 * _gauss(m.lower_lip / max(m.upper_lip, 1e-6), 1.45, 0.30)),
            "薄唇": (1.6 * _gauss(m.mouth_thickness_ratio, 0.23, 0.035)
                     + 0.5 * _gauss(m.mouth_width_ratio, 0.42, 0.05)),
            "标准唇形": (1.3 * _gauss(m.mouth_width_ratio, 0.42, 0.04)
                         + 1.2 * _gauss(m.mouth_thickness_ratio, 0.30, 0.04)),
            "宽唇": 1.5 * _gauss(m.mouth_width_ratio, 0.49, 0.035),
        }
        name, conf = _pick_best(s)
        tags = []
        ul_ll = m.lower_lip / max(m.upper_lip, 1e-6)
        if ul_ll > 1.45:
            tags.append("下唇比上唇饱满")
        elif ul_ll < 0.95:
            tags.append("上唇偏厚")
        if m.mouth_tilt_deg > 2.5:
            tags.append("嘴角微扬/微笑唇")
        elif m.mouth_tilt_deg < -2.5:
            tags.append("嘴角偏下垂")
        return name, conf, tags, {k: _r(v) for k, v in s.items()}

    @staticmethod
    def classify_brow(m: FaceMetrics) -> Tuple[str, float, List[str], Dict[str, float]]:
        s = {
            "平眉/一字眉": (1.5 * _gauss(m.brow_tilt_deg, 0.0, 3.5)
                            + 1.2 * _gauss(m.brow_arch_ratio, 0.055, 0.035)),
            "弯月眉/柳叶眉": (1.5 * _gauss(m.brow_arch_ratio, 0.135, 0.045)
                             + 0.8 * _gauss(m.brow_thickness / max(m.eye_height, 1e-6), 0.55, 0.18)),
            "上挑眉/剑眉": (1.4 * _gauss(m.brow_tilt_deg, 9.0, 4.5)
                            + 1.0 * _gauss(m.brow_arch_ratio, 0.14, 0.05)),
            "下垂眉/八字眉": 1.6 * _gauss(m.brow_tilt_deg, -8.0, 4.5),
            "柔和自然眉": (1.2 * _gauss(m.brow_arch_ratio, 0.095, 0.04)
                           + 1.0 * _gauss(m.brow_tilt_deg, 1.5, 4.0)),
        }
        name, conf = _pick_best(s)
        tags = []
        if m.brow_thickness / max(m.eye_height, 1e-6) > 0.85:
            tags.append("眉形偏粗")
        elif m.brow_thickness / max(m.eye_height, 1e-6) < 0.45:
            tags.append("眉形偏细")
        if m.brow_eye_gap_ratio < 0.9:
            tags.append("眉眼偏近")
        elif m.brow_eye_gap_ratio > 1.6:
            tags.append("眉眼偏疏")
        return name, conf, tags, {k: _r(v) for k, v in s.items()}

    # ---- 标注可视化 ----

    def _annotate(self, bgr: np.ndarray, pts: np.ndarray, geo: Dict[str, Any],
                  result: Dict[str, Any]) -> str:
        img = bgr.copy()
        # 关键轮廓加粗绘制（OpenCV 使用 BGR 通道顺序）
        for edges, color in [(self.OVAL_EDGES, (230, 180, 72)),
                             (self.LIPS_EDGES, (155, 120, 235)),
                             (self.EYE_L_EDGES, (220, 165, 90)),
                             (self.EYE_R_EDGES, (220, 165, 90)),
                             (self.BROW_L_EDGES, (205, 140, 95)),
                             (self.BROW_R_EDGES, (205, 140, 95))]:
            for a, b in edges:
                cv2.line(img, tuple(np.int32(pts[a])), tuple(np.int32(pts[b])),
                         color, 2, cv2.LINE_AA)
        for i in (1, 168, 98, 327):
            cv2.circle(img, tuple(np.int32(pts[i])), 3, (80, 150, 240), -1, cv2.LINE_AA)
        lx, rx = geo["left"] - 12, geo["right"] + 12
        for y, color in [(geo["brow_y"], (120, 190, 120)),
                         (geo["nose_base_y"], (120, 190, 120))]:
            for x in range(int(lx), int(rx), 14):
                cv2.line(img, (x, int(y)), (min(x + 7, int(rx)), int(y)), color, 1, cv2.LINE_AA)

        font_path = _chinese_font()
        if font_path:
            from PIL import Image, ImageDraw, ImageFont
            pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(pil, "RGBA")
            try:
                f_title = ImageFont.truetype(font_path, 18)
                f_body = ImageFont.truetype(font_path, 15)
            except Exception:
                f_title = ImageFont.load_default()
                f_body = f_title
            lines = [
                ("脸型  " + result["face_shape"]["name"], (30, 120, 200, 255)),
                ("眼型  " + result["features"]["eye"]["name"], (70, 110, 160, 255)),
                ("鼻型  " + result["features"]["nose"]["name"], (70, 110, 160, 255)),
                ("嘴型  " + result["features"]["mouth"]["name"], (70, 110, 160, 255)),
                ("眉形  " + result["features"]["brow"]["name"], (70, 110, 160, 255)),
            ]
            pad = 12
            box_w, box_h = 205, pad * 2 + 26 + len(lines) * 26
            H, W = img.shape[:2]
            candidates = []
            if H - geo["bottom"] - 16 >= box_h:
                candidates.append((16, int(geo["bottom"]) + 12))
            if W - geo["right"] - 24 >= box_w:
                candidates.append((int(geo["right"]) + 16, 16))
            if geo["left"] - 24 >= box_w:
                candidates.append((max(16, int(geo["left"]) - box_w - 16), 16))
            if geo["top"] - 20 >= box_h:
                candidates.append((16, 16))
            bx, by = candidates[0] if candidates else (16, 16)
            bx = min(bx, max(16, W - box_w - 16))
            by = min(by, max(16, H - box_h - 16))
            draw.rounded_rectangle((bx, by, bx + box_w, by + box_h), radius=12,
                                   fill=(255, 255, 255, 230), outline=(200, 215, 230, 255), width=1)
            draw.text((bx + pad, by + pad), "面部特征分析结果", font=f_title, fill=(30, 50, 80, 255))
            for i, (text, color) in enumerate(lines):
                draw.text((bx + pad, by + pad + 28 + i * 26), text, font=f_body, fill=color)
            img = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
        else:
            cv2.putText(img, result["face_shape"]["name"], (16, 36),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (30, 120, 200), 2, cv2.LINE_AA)

        ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
        return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")

    # ---- 对外主入口 ----

    def analyze(self, bgr: np.ndarray, lm: Optional[np.ndarray] = None) -> Dict[str, Any]:
        lm = self.detect(bgr) if lm is None else lm
        if lm is None:
            return {"ok": False, "error": "未检测到人脸，请上传清晰的正面素颜照片（光线均匀、无遮挡、无重度滤镜）。"}
        m, geo = self._measure(lm)
        face_name, face_conf, face_scores = self.classify_face_shape(m)
        eye_name, eye_conf, eye_tags, eye_scores = self.classify_eye(m)
        nose_name, nose_conf, nose_tags, nose_scores = self.classify_nose(m)
        mouth_name, mouth_conf, mouth_tags, mouth_scores = self.classify_mouth(m)
        brow_name, brow_conf, brow_tags, brow_scores = self.classify_brow(m)

        thirds = [m.upper_third, m.middle_third, m.lower_third]
        t_sum = sum(thirds) or 1.0
        third_pct = [round(v / t_sum * 100, 1) for v in thirds]
        if m.third_balance < 0.07:
            third_eval = "三庭比例均衡，接近标准 1:1:1"
        elif thirds[0] > thirds[1] * 1.2 and thirds[0] > thirds[2] * 1.2:
            third_eval = "上庭偏长，可通过刘海/发际线粉修饰额高"
        elif thirds[1] > thirds[0] * 1.2 and thirds[1] > thirds[2] * 1.2:
            third_eval = "中庭偏长，可用腮红与鼻影视觉缩短"
        elif thirds[2] > thirds[0] * 1.2 and thirds[2] > thirds[1] * 1.2:
            third_eval = "下庭偏长，适合横向唇形与下颌修容"
        else:
            third_eval = "三庭略有偏差，属正常个体差异"

        warnings = []
        if m.yaw_index > 0.32:
            warnings.append("头部偏转较明显，脸型与对称度判断可能偏差，建议上传正脸照")
        if m.roll_deg > 10:
            warnings.append("头部有倾斜，眼尾/嘴角倾斜判断可能受影响")
        if m.face_height / max(bgr.shape[:2][0], 1) < 0.25:
            warnings.append("人脸在画面中占比较小，建议使用面部更近的照片")
        if warnings:
            warnings.append("鼻梁高度、肿眼泡与肤色冷暖无法仅凭正面 2D 照片精确判定，如需更精准建议补充侧脸与自然光照片")

        result: Dict[str, Any] = {
            "ok": True,
            "face_shape": {
                "name": face_name, "confidence": face_conf,
                "evidence": f"长宽比 {_r(m.ratio_h_w, 2)}，下颌/颧骨 {_r(m.jaw_to_cheek, 2)}，额头/颧骨 {_r(m.forehead_to_cheek, 2)}",
                "scores": face_scores,
            },
            "features": {
                "eye": {"name": eye_name, "confidence": eye_conf, "tags": eye_tags,
                        "evidence": f"眼裂长宽比 {_r(m.eye_ratio, 2)}，眼尾上挑角 {_r(m.eye_tilt_deg, 1)}°",
                        "scores": eye_scores},
                "nose": {"name": nose_name, "confidence": nose_conf, "tags": nose_tags,
                         "evidence": f"鼻翼/内眼角距 {_r(m.alar_to_intercanthal, 2)}，鼻长/脸长 {_r(m.nose_length_ratio, 2)}",
                         "scores": nose_scores},
                "mouth": {"name": mouth_name, "confidence": mouth_conf, "tags": mouth_tags,
                          "evidence": f"唇宽/脸宽 {_r(m.mouth_width_ratio, 2)}，唇厚/唇宽 {_r(m.mouth_thickness_ratio, 2)}",
                          "scores": mouth_scores},
                "brow": {"name": brow_name, "confidence": brow_conf, "tags": brow_tags,
                         "evidence": f"眉峰拱高比 {_r(m.brow_arch_ratio, 2)}，眉尾上挑角 {_r(m.brow_tilt_deg, 1)}°",
                         "scores": brow_scores},
            },
            "proportions": {
                "three_courts_pct": third_pct,
                "three_courts_eval": third_eval,
                "three_courts_deviation": _r(m.third_balance),
                "five_eye_units": _r(m.five_eye_units, 2),
                "five_eye_eval": ("接近标准五眼" if 4.6 <= m.five_eye_units <= 5.4
                                  else ("眼距视觉偏宽" if m.five_eye_units < 4.6 else "眼距视觉偏窄")),
                "eye_distance_ratio": _r(m.intercanthal / max(m.eye_width, 1e-6), 2),
                "brow_eye_gap_ratio": _r(m.brow_eye_gap_ratio, 2),
                "upper_to_lower_lip": _r(m.lower_lip / max(m.upper_lip, 1e-6), 2),
            },
            "landmark_positions": {
                "brow_center_y": _r((geo["brow_y"] - geo["top"]) / m.face_height),
                "eye_center_y": _r((float(np.mean([e["center"][1] for e in geo["eyes"]])) - geo["top"]) / m.face_height),
                "nose_tip_y": _r((geo["nose_base_y"] - geo["top"]) / m.face_height),
                "mouth_center_y": _r((float(lm[self.LIPS][:, 1].mean()) - geo["top"]) / m.face_height),
                "chin_y": 1.0,
                "face_center_x": _r((geo["center_x"] - geo["left"]) / m.face_width),
                "nose_offset_x": _r((float(lm[1][0]) - geo["center_x"]) / m.face_width),
            },
            "metrics": asdict(m),
            "skin": self._measure_skin(bgr, lm, geo),
            "quality": {
                "yaw_index": _r(m.yaw_index),
                "roll_deg": _r(m.roll_deg, 1),
                "warnings": warnings,
                "face_count": 1,
            },
        }
        result["annotated_image"] = self._annotate(bgr, lm, geo, result)
        return result
