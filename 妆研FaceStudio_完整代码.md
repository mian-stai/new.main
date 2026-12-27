# 妆研 Face Studio · 完整源代码

> 生成时间：2026-12-28 00:47　|　版本：Git `4f1f7b8`　|　共 10 个源码文件
> 本文件包含软件全部可读源码的完整内容；按下方目录结构原样保存即可运行。

---

## 一、目录结构

```text
妆研FaceStudio/
├── app.py                    # Flask 后端入口
├── face_analyzer.py          # 478 关键点检测与客观五官测量
├── makeup_advisor.py         # 12 套妆容原型 / 色板 / 手法库 / 推荐逻辑
├── makeup_renderer.py        # 虚拟上妆渲染引擎
├── face_landmarker.task      # MediaPipe 模型文件（二进制，无法写入本文档）
├── requirements.txt          # Python 依赖
├── start.bat                 # Windows 一键启动
├── .gitignore
├── templates/
│   └── index.html            # 页面结构（含进入画面）
└── static/
    ├── app.js                # 前端交互
    └── style.css             # 全部样式与动画
```

## 二、运行方式

```bash
pip install -r requirements.txt
python app.py
```

浏览器打开 `http://127.0.0.1:5000`。Windows 下也可双击 `start.bat`。

**唯一无法写进本文件的依赖**：`face_landmarker.task`（约 3.6 MB 的 MediaPipe
FaceLandmarker 二进制模型），需放在项目根目录，可从 MediaPipe 官方模型库下载，
或直接使用同目录下的 `妆研FaceStudio_完整项目.zip`（已包含该模型）。

## 三、功能概览

- 上传素颜照 → MediaPipe 478 关键点 → 脸型/眼型/鼻型/唇型/眉形 + 三庭五眼 + 肤色冷暖匀净度
- 把客观测量编码成 10 维特征向量，从 12 套妆容原型中加权最近匹配，逐人给出 7 步方案、色板与避雷清单
- 基于关键点把妆真实画到照片上，素颜/妆后拖动对比、妆效浓淡 0~120% 实时调节
- 「再出一版不同风格」可在同一张脸上切换 12 套原型重新上妆；客观画像与匹配距保持真实
- 眉形按推荐目标重塑（淡化原生眉 + 重画上/下缘 + 毛流），眼影/眼线/睫毛/卧蚕/修容/腮红/唇妆逐层合成
- 动画进入画面、特征点标注图下载、完整报告 JSON 导出与打印
- 照片仅在本机分析，不上传云端

---

## 四、完整源码

### 1. `app.py`

> Flask 后端入口：路由、上传解析、风格切换与重渲染

```python
# -*- coding: utf-8 -*-
"""
素颜人脸分析 & 妆容推荐系统 —— Flask 后端入口

启动：
    python app.py
然后浏览器打开 http://127.0.0.1:5000
"""

from __future__ import annotations

import base64
import os
import traceback

import cv2
import numpy as np
from flask import Flask, jsonify, render_template, request

from face_analyzer import FaceAnalyzer, HAS_MEDIAPIPE
from makeup_advisor import ARCHETYPES, PALETTES, recommend
from makeup_renderer import render_makeup

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

ALLOWED = {"image/jpeg", "image/png", "image/webp", "image/bmp"}
_analyzer: FaceAnalyzer | None = None
_last_ctx: dict = {}  # 缓存最近一次上传，供妆效浓淡滑块快速重渲染


def get_analyzer() -> FaceAnalyzer:
    global _analyzer
    if _analyzer is None:
        _analyzer = FaceAnalyzer(min_detection_confidence=0.45)
    return _analyzer


def decode_image(raw: bytes):
    arr = np.frombuffer(raw, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return None
    h, w = img.shape[:2]
    max_side = 1500
    if max(h, w) > max_side:
        scale = max_side / float(max(h, w))
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def _clamp_strength(v, default: float = 1.1) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(x, 1.2))


def _style_list(result: dict) -> list:
    """风格清单：按本张脸的客观匹配距排序，并标出系统最匹配的一套。"""
    pf = ((result or {}).get("makeup") or {}).get("face_profile") or {}
    dist = {x["key"]: x["distance"] for x in pf.get("ranking", []) if x.get("key")}
    auto = pf.get("auto_archetype")
    out = []
    for key, a in ARCHETYPES.items():
        out.append({
            "key": key, "name": a["name"], "tagline": a["tagline"],
            "palette": a["palette"], "occasion": a["occasion"], "difficulty": a["difficulty"],
            "distance": dist.get(key), "is_best": key == auto,
            "swatch": next((c["hex"] for c in PALETTES[a["palette"]]
                            if "唇色" in c["use"]), "#C98B82"),
        })
    out.sort(key=lambda s: (s["distance"] is None, s["distance"] or 9.9))
    return out


def run_analysis(img, strength: float = 1.1, style: str = None):
    global _last_ctx
    analyzer = get_analyzer()
    lm = analyzer.detect(img)
    result = analyzer.analyze(img, lm=lm)
    if result.get("ok"):
        key = style if style in ARCHETYPES else None
        result["makeup"] = recommend(result, key)
        result["makeup_preview"] = render_makeup(img, lm, result, result["makeup"], strength)
        result["styles"] = _style_list(result)
        _last_ctx = {"img": img, "lm": lm, "result": result,
                     "strength": strength, "style": result["makeup"]["style"]["key"]}
    return result


@app.after_request
def add_headers(resp):
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/favicon.ico")
def favicon():
    return "", 204


@app.route("/api/health")
def health():
    return jsonify({
        "ok": True,
        "mediapipe": HAS_MEDIAPIPE,
        "message": "服务运行正常" if HAS_MEDIAPIPE else "MediaPipe 未安装",
    })


@app.route("/api/analyze", methods=["POST"])
def analyze():
    if not HAS_MEDIAPIPE:
        return jsonify({"ok": False, "error": "服务端缺少 MediaPipe 依赖，请执行 pip install mediapipe 后重启。"}), 500
    # 兼容前端以 JSON base64 方式提交（内置预览面板更稳定）
    if request.is_json:
        payload = request.get_json(silent=True) or {}
        data_url = str(payload.get("image", ""))
        strength = _clamp_strength(payload.get("strength", 1.1))
        style = str(payload.get("style") or "")
        if "," in data_url:
            data_url = data_url.split(",", 1)[1]
        try:
            raw = base64.b64decode(data_url)
        except Exception:
            return jsonify({"ok": False, "error": "图片编码无效。"}), 400
        if not raw:
            return jsonify({"ok": False, "error": "上传的图片为空。"}), 400
        img = decode_image(raw)
        if img is None:
            return jsonify({"ok": False, "error": "无法解析图片，请换一张 JPG 或 PNG 照片。"}), 400
        try:
            return jsonify(run_analysis(img, strength, style))
        except Exception as exc:
            traceback.print_exc()
            return jsonify({"ok": False, "error": "分析过程出错：%s" % exc}), 500

    if "image" not in request.files:
        return jsonify({"ok": False, "error": "未收到图片，请使用 image 字段上传。"}), 400
    file = request.files["image"]
    if not file or file.filename == "":
        return jsonify({"ok": False, "error": "请选择一张照片。"}), 400
    if file.mimetype and file.mimetype not in ALLOWED:
        return jsonify({"ok": False, "error": "仅支持 JPG / PNG / WEBP / BMP 格式的图片。"}), 400
    raw = file.read()
    if not raw:
        return jsonify({"ok": False, "error": "上传的文件为空。"}), 400
    img = decode_image(raw)
    if img is None:
        return jsonify({"ok": False, "error": "无法解析图片，请换一张 JPG 或 PNG 照片。"}), 400
    try:
        result = run_analysis(img)
        if not result.get("ok"):
            return jsonify(result), 422
        return jsonify(result)
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"ok": False, "error": "分析过程出错：%s" % exc}), 500


@app.route("/api/styles", methods=["GET"])
def styles():
    """返回全部妆容风格；已上传照片时附带本张脸的客观匹配距与最匹配标记。"""
    result = _last_ctx.get("result") if _last_ctx else None
    return jsonify({"ok": True, "styles": _style_list(result),
                    "active": _last_ctx.get("style") if _last_ctx else None,
                    "has_face": bool(result)})


@app.route("/api/restyle", methods=["POST"])
def restyle():
    """同一张脸换一版妆容风格：重算配方并重上妆，不重复跑关键点分析。"""
    if not _last_ctx:
        return jsonify({"ok": False, "error": "请先上传照片。"}), 400
    payload = request.get_json(silent=True) or {}
    key = str(payload.get("style") or "")
    if key not in ARCHETYPES:
        return jsonify({"ok": False, "error": "未知的妆容风格。"}), 400
    strength = _clamp_strength(payload.get("strength", _last_ctx.get("strength", 1.1)))
    try:
        img, lm = _last_ctx["img"], _last_ctx["lm"]
        result = dict(_last_ctx["result"])
        result["makeup"] = recommend(result, key)
        result["makeup_preview"] = render_makeup(img, lm, result, result["makeup"], strength)
        result["styles"] = _style_list(result)
        _last_ctx.update({"result": result, "style": key, "strength": strength})
        return jsonify(result)
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"ok": False, "error": "切换风格出错：%s" % exc}), 500


@app.route("/api/rerender", methods=["POST"])
def rerender():
    """仅按新妆效强度重渲染，不重复跑关键点分析，供滑块实时调节。"""
    if not _last_ctx:
        return jsonify({"ok": False, "error": "请先上传照片。"}), 400
    payload = request.get_json(silent=True) or {}
    strength = _clamp_strength(payload.get("strength", 1.1))
    try:
        _last_ctx["strength"] = strength
        preview = render_makeup(_last_ctx["img"], _last_ctx["lm"],
                                _last_ctx["result"], _last_ctx["result"]["makeup"], strength)
        return jsonify({"ok": True, "makeup_preview": preview})
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"ok": False, "error": "重渲染出错：%s" % exc}), 500


@app.errorhandler(413)
def too_large(_e):
    return jsonify({"ok": False, "error": "图片过大（上限 20MB），请压缩后再上传。"}), 413


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    print("=" * 56)
    print("  素颜面部分析 & 妆容推荐系统")
    print("  请在浏览器打开: http://127.0.0.1:%d" % port)
    print("  按 Ctrl+C 停止服务")
    print("=" * 56)
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
```

### 2. `face_analyzer.py`

> MediaPipe 478 关键点检测、脸型/五官/三庭五眼/肤色客观测量

```python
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
```

### 3. `makeup_advisor.py`

> 妆容规则库：12 套原型、10 套色板、五官画像、7 步手法与避雷清单

```python
# -*- coding: utf-8 -*-
"""
妆容推荐规则库
根据脸型、眼型、鼻型、嘴型、眉形与三庭五眼分析结果，组合生成
风格定位、配色方案、分步妆容建议与避雷清单。
"""

from __future__ import annotations

from typing import Dict, Any, List


PALETTES: Dict[str, List[Dict[str, str]]] = {
    "清透奶茶系": [
        {"name": "象牙白", "hex": "#F6EDE2", "use": "底妆/提亮"},
        {"name": "燕麦奶", "hex": "#E5CFBA", "use": "眼影打底"},
        {"name": "焦糖奶茶", "hex": "#C79B78", "use": "眼影加深/鼻影"},
        {"name": "杏仁棕", "hex": "#9C7056", "use": "眼线/眉色"},
        {"name": "裸粉杏", "hex": "#E8B9AE", "use": "腮红"},
        {"name": "豆沙奶咖", "hex": "#C98B82", "use": "唇色"},
    ],
    "元气桃杏系": [
        {"name": "奶油白", "hex": "#FFF1E6", "use": "底妆/卧蚕"},
        {"name": "蜜桃浅杏", "hex": "#F7C8A8", "use": "眼影打底"},
        {"name": "珊瑚橘", "hex": "#EE9372", "use": "眼影主色"},
        {"name": "暖栗棕", "hex": "#8D5B42", "use": "眼线/眉色"},
        {"name": "元气蜜桃", "hex": "#F3968B", "use": "腮红"},
        {"name": "水蜜桃釉", "hex": "#E96F6E", "use": "唇色"},
    ],
    "温柔玫瑰系": [
        {"name": "瓷白", "hex": "#F7EFEA", "use": "底妆/提亮"},
        {"name": "浅藕粉", "hex": "#E8C6C8", "use": "眼影打底"},
        {"name": "干枯玫瑰", "hex": "#C48C93", "use": "眼影主色"},
        {"name": "灰棕", "hex": "#7E625F", "use": "眼线/眉色"},
        {"name": "玫瑰豆沙", "hex": "#D9929A", "use": "腮红"},
        {"name": "雾面豆沙", "hex": "#B96B74", "use": "唇色"},
    ],
    "复古港风系": [
        {"name": "暖象牙", "hex": "#F3E3D0", "use": "底妆"},
        {"name": "焦糖棕", "hex": "#B57B4E", "use": "眼影打底"},
        {"name": "红棕", "hex": "#8A4A38", "use": "眼影加深"},
        {"name": "深棕黑", "hex": "#3B2823", "use": "眼线/眉色"},
        {"name": "砖红棕", "hex": "#C46B56", "use": "腮红"},
        {"name": "复古正红", "hex": "#B53337", "use": "唇色"},
    ],
    "清冷灰粉系": [
        {"name": "冷瓷白", "hex": "#F3F0F2", "use": "底妆/提亮"},
        {"name": "雾灰粉", "hex": "#DDCDD2", "use": "眼影打底"},
        {"name": "烟灰紫", "hex": "#A693A3", "use": "眼影加深"},
        {"name": "炭灰棕", "hex": "#5C5158", "use": "眼线/眉色"},
        {"name": "冷调樱粉", "hex": "#E6A0AE", "use": "腮红"},
        {"name": "灰调梅子", "hex": "#A45D6C", "use": "唇色"},
    ],
    "新中式古典系": [
        {"name": "玉瓷白", "hex": "#F7F1E8", "use": "底妆/提亮"},
        {"name": "浅茶褐", "hex": "#D8BCA6", "use": "眼影打底"},
        {"name": "檀木棕", "hex": "#9A715C", "use": "眼影加深"},
        {"name": "墨棕", "hex": "#4A3730", "use": "眼线/眉色"},
        {"name": "杏绯", "hex": "#DF9E91", "use": "腮红"},
        {"name": "朱砂豆沙", "hex": "#B65450", "use": "唇色"},
    ],
    # 淡颜小眼 + 短宽脸的定制色板：瓷白奶油底妆、粉杏团状腮红、水光蜜桃唇
    "奶油粉杏系": [
        {"name": "瓷白奶油", "hex": "#FCF2EC", "use": "底妆/提亮"},
        {"name": "浅杏粉", "hex": "#F1D8CC", "use": "眼影打底"},
        {"name": "暖粉棕", "hex": "#C68E7B", "use": "眼影加深/鼻影"},
        {"name": "柔和栗棕", "hex": "#8A6659", "use": "眼线/眉色"},
        {"name": "粉杏团", "hex": "#F3AFA9", "use": "腮红"},
        {"name": "水光蜜桃", "hex": "#D88483", "use": "唇色"},
    ],
    # 风格切换新增色板：色相与明度拉开差距，保证「换一版风格」在脸上看得出不同
    "赤陶枫叶系": [
        {"name": "暖瓷白", "hex": "#F5E6D6", "use": "底妆/提亮"},
        {"name": "赤陶浅棕", "hex": "#D9A27F", "use": "眼影打底"},
        {"name": "枫叶红棕", "hex": "#9C4B3C", "use": "眼影加深"},
        {"name": "浓墨棕", "hex": "#3A2622", "use": "眼线/眉色"},
        {"name": "砖橘", "hex": "#D8795F", "use": "腮红"},
        {"name": "枫叶红", "hex": "#A83332", "use": "唇色"},
    ],
    "琥珀焦糖系": [
        {"name": "蜜糖瓷白", "hex": "#F6E4CE", "use": "底妆/提亮"},
        {"name": "香槟金", "hex": "#E2BE8C", "use": "眼影打底"},
        {"name": "焦糖深棕", "hex": "#A4683C", "use": "眼影加深"},
        {"name": "深可可", "hex": "#4A2E20", "use": "眼线/眉色"},
        {"name": "暖土橘", "hex": "#D98F63", "use": "腮红"},
        {"name": "焦糖奶茶", "hex": "#B46C4E", "use": "唇色"},
    ],
    "莓果微醺系": [
        {"name": "冷月光白", "hex": "#F2EEF4", "use": "底妆/提亮"},
        {"name": "雾紫粉", "hex": "#DCC6DC", "use": "眼影打底"},
        {"name": "灰紫莓", "hex": "#8E6E8C", "use": "眼影加深"},
        {"name": "深紫棕", "hex": "#4B3A4A", "use": "眼线/眉色"},
        {"name": "微醺莓粉", "hex": "#D98DA2", "use": "腮红"},
        {"name": "浆果梅", "hex": "#9C4566", "use": "唇色"},
    ],
}


FACE_SHAPE_RULES: Dict[str, Dict[str, Any]] = {
    "圆脸": {
        "contour": ("纵向提拉修容，造出立体折角", [
            "下颌两侧与颧骨下方用比肤色深 1~2 度的修容粉，由耳前向嘴角方向斜向扫，收窄下半张脸",
            "额头两侧发际线轻扫修容，配合高颅顶发型拉长脸型比例",
            "高光只点在鼻梁、眉骨与下巴中央，避免整片横扫颧骨",
        ]),
        "blush": ("斜向上扬腮红", [
            "从颧骨最高点向太阳穴方向斜扫，角度约 30°，视觉上提拉面部线条",
            "腮红范围不要打在苹果肌正圆形区域，避免显得更圆润",
        ]),
        "base": ("轻薄哑光底妆，强调 T 区立体", "粉底选哑光或半哑光质地，少用过亮的珠光全脸提亮；用遮瑕代替厚粉底。"),
        "avoid": "避免齐刘海、大圆形腮红、全脸高光与横向粗平眉",
    },
    "方脸": {
        "contour": ("柔化下颌角，过渡棱角", [
            "在下颌角突出的骨头处用阴影粉打圆润过渡，沿下颌线向下巴方向晕染开",
            "颧骨上方与太阳穴用柔和提亮，把视觉重心上移",
            "下巴中央纵向提亮，弱化方正感",
        ]),
        "blush": ("椭圆柔和腮红，靠上不靠下", [
            "在苹果肌偏上位置横向轻扫成柔和椭圆，边缘充分晕开",
            "不要贴着下颌角打腮红，会强调骨骼感",
        ]),
        "base": ("柔焦雾面底妆，弱化骨相硬度", "妆前做好保湿，用柔焦妆前乳填平毛孔，底妆选雾面带微光泽更显柔和。"),
        "avoid": "避免生硬直线条眉、过深修容轮廓与高饱和大面积腮红",
    },
    "鹅蛋脸": {
        "contour": ("轻量修容，保留自然骨相", [
            "只需在颧骨下方与鼻影处做极淡的阴影过渡，维持原本流畅线条",
            "T 区与苹果肌轻扫提亮即可，不必大面积改变脸型",
        ]),
        "blush": ("苹果肌自然渐层", ["从苹果肌最高点向鬓角方向轻扫，形状自然散开，百搭不挑色。"]),
        "base": ("清透奶油肌", "底妆以轻薄服帖为主，保留皮肤通透质感，妆效越干净越显高级。"),
        "avoid": "避免过重修容破坏原本均衡比例",
    },
    "瓜子脸/心形脸": {
        "contour": ("收额头、补下颌，平衡上宽下窄", [
            "额角与太阳穴用阴影轻压，发际线处可修出柔和弧度",
            "下巴两侧与上颌缘用浅色高光/提亮色略微丰盈，避免下巴显得过尖",
            "鼻影保持清淡，不要把下半脸修得更窄",
        ]),
        "blush": ("横向扩散腮红，增加下半脸量感", [
            "在苹果肌偏下位置横向轻扫，略微向脸颊外侧延展",
            "可选带细闪的浅粉/杏色，增加柔和丰润感",
        ]),
        "base": ("水润光泽底妆", "用带微光泽的粉底或提亮液打造通透感，弱化锋利的下颌线条。"),
        "avoid": "避免过尖的下巴修容、过细高挑眉与全脸哑光过度干瘪",
    },
    "长脸": {
        "contour": ("横向打亮、纵向压短", [
            "在颧骨外侧、太阳穴横向扫高光/浅色提亮，增加脸部宽度感",
            "额头顶部发际线与下巴尖轻扫阴影，视觉上缩短上下长度",
            "鼻影不要拉得过长，避免进一步拉长中庭",
        ]),
        "blush": ("横向平扫腮红", [
            "从鼻翼水平高度向耳朵方向横向扫开，宽度略大于长度",
            "避免竖长条或向上斜扫的腮红，会把脸拉得更长",
        ]),
        "base": ("柔润半哑光底妆 + 刘海/碎发配合", "底妆保持自然光泽；搭配空气刘海或八字刘海修饰额头最有效。"),
        "avoid": "避免高颅顶扎发、中分大背头、竖长修容与过长的下垂眉",
    },
    "菱形脸": {
        "contour": ("弱化颧骨、丰盈额头与下颌", [
            "颧骨最宽处用阴影向内晕染压平，切忌在颧骨上打高光",
            "太阳穴、额角与下颌角用提亮色填补凹陷，让脸型轮廓更顺滑",
            "下巴保持圆润提亮",
        ]),
        "blush": ("苹果肌内侧靠鼻横向晕染", [
            "腮红位置略靠内、略靠下，柔和地过渡颧骨与面中",
            "不要向外扫到颧骨最高点，会放大颧骨宽度",
        ]),
        "base": ("服帖柔雾底妆", "重点是面部平整度，用遮瑕与柔焦妆前乳处理凹凸，底妆别太厚。"),
        "avoid": "避免颧骨高光、晒伤妆与过短上挑眉",
    },
}

EYE_RULES: Dict[str, Dict[str, Any]] = {
    "圆眼": {
        "title": "纵向放大 + 横向拉长眼尾",
        "detail": "圆眼本身可爱有神，重点是拉长眼裂、增加利落感，避免显得过于幼态或浮肿。",
        "tips": [
            "眼影选大地色/奶茶色，用哑光深色在眼尾向外晕染，横向延长眼型",
            "眼线从瞳孔外缘开始向后平直拉出 3~5mm，眼尾微微上扬并加粗",
            "睫毛以眼尾加长为主，夹翘后刷成放射扇形，不要只夹成圆形",
            "卧蚕用浅哑光提亮 + 极细阴影勾勒，不宜过厚",
        ],
    },
    "杏眼": {
        "title": "清透渐层，保留圆润优势",
        "detail": "杏眼是最标准的眼型，可塑性强，适合干净自然的渐层眼妆或温柔猫眼。",
        "tips": [
            "浅色大面积打底 + 中间色晕染眼窝 + 深色贴近睫毛根部加深",
            "内眼线填满睫毛空隙，外眼线顺着眼型自然延长 2~3mm",
            "下眼睑后半段扫少量深色，眼头与卧蚕提亮",
            "可搭配自然款纤长睫毛，突出清澈感",
        ],
    },
    "丹凤眼": {
        "title": "顺势强化眼尾线条，突出古典韵味",
        "detail": "丹凤眼自带东方气质，妆容宜清忌杂，用利落线条放大特色而不是把眼型改圆。",
        "tips": [
            "眼影以低饱和大地色/茶棕色纵向浅浅晕染，避免大面积亮片",
            "上眼线沿睫毛根部加粗，眼尾顺势拉长并微挑，形成干净羽尾",
            "下眼线只画眼尾 1/3 并用棉签晕开，保持留白",
            "眉形配合柔和眉峰，与眼尾走向平行更显和谐",
        ],
    },
    "细长眼": {
        "title": "纵向增高眼裂 + 制造圆润度",
        "detail": "细长眼容易显清冷或疲惫，重点是增加眼睛纵向高度与卧蚕，让眼神更柔和有神。",
        "tips": [
            "上眼皮用浅珠光/缎光色大面积提亮，增加立体度",
            "眼线在眼球正上方略微加粗、不做过长眼尾，睁眼可见线条",
            "重点画卧蚕：浅色提亮卧蚕主体 + 细阴影勾勒下缘，立刻放大眼睛",
            "下睫毛刷浓密一点，或贴 3~4 簇下睫毛，纵向扩眼效果明显",
        ],
    },
}

NOSE_RULES: Dict[str, Dict[str, Any]] = {
    "小巧精致鼻": ("鼻影极淡即可", "鼻影从眉头向鼻头轻扫、收窄，切勿过重；鼻尖与鼻梁中段点一小笔高光。"),
    "标准直鼻": ("自然立体鼻影", "沿鼻梁两侧由眉头向下渐淡扫阴影，鼻梁中央与鼻尖提亮，保持干净过渡。"),
    "宽鼻翼": ("鼻翼收窄 + 鼻梁提亮", "用阴影精准扫在鼻翼外缘与鼻翼沟，向内收；鼻梁从眉心到鼻尖做细窄高光，把视觉拉向中央。避免横向打亮鼻头。"),
    "长鼻": ("缩短鼻视觉长度", "鼻影只扫鼻梁上 2/3，鼻尖下方不加深；高光停在鼻梁中段，不要一直拉到鼻尖，配合鼻下缘横向柔和腮红缩短中庭。"),
    "短鼻": ("纵向拉长鼻梁", "高光从眉心细窄延伸至鼻尖，鼻影沿鼻梁两侧向下拉长，鼻头下方轻点阴影增加立体度。"),
    "圆润蒜头鼻": ("鼻头收紧 + 弱化圆感", "鼻头两侧与鼻翼下缘用阴影向内收拢，鼻尖只用极细高光点，不要大面积打亮鼻头；眉眼妆适当加重以分散注意力。"),
}

MOUTH_RULES: Dict[str, Dict[str, Any]] = {
    "樱桃小嘴": ("唇釉/镜面扩唇，增加存在感", [
        "用唇线笔或唇刷沿唇缘向外扩 1~2mm，唇峰画圆润，弱化过小感",
        "选水光/镜面质地或带细闪的唇釉，增加丰盈度",
        "颜色可选豆沙、玫瑰、蜜桃等柔和色，避免过深的暗色让嘴更显小",
    ]),
    "饱满厚唇": ("咬唇/雾面收敛，打造精致边界", [
        "选哑光或丝绒质地，避免高光亮面唇釉进一步放大厚度",
        "用遮瑕轻压唇缘，只在上唇内侧与下唇中央上色做咬唇渐变",
        "唇线勾勒清晰干净，颜色宜选豆沙、奶茶、砖红等低饱和色",
    ]),
    "薄唇": ("丰唇画法 + 光泽质地", [
        "唇线笔向外微微扩出，上唇描出柔和 M 形唇峰，下唇画饱满弧度",
        "选镜面唇釉或带丰唇效果的唇蜜点涂唇中央，视觉增厚",
        "避免过浅裸色与哑光干涸质地，会显得更薄",
    ]),
    "标准唇形": ("强化唇峰与轮廓", [
        "用与唇色接近的唇线笔修饰唇峰与嘴角，保持干净边界",
        "哑光、缎光、镜面皆可，按整体风格选色即可",
        "下唇中央点一点高光增加立体感",
    ]),
    "宽唇": ("收窄唇角 + 模糊外缘", [
        "唇线在嘴角内侧 1~2mm 收笔，避免把颜色涂到嘴角最外侧",
        "用指腹把唇缘晕染柔和，做雾面渐层，不要勾勒锐利全唇线",
        "选低饱和豆沙、奶茶色，避开高饱和大红与亮面丰唇",
    ]),
}

BROW_RULES: Dict[str, Dict[str, Any]] = {
    "平眉/一字眉": {
        "title": "柔和微弧，避免呆板",
        "detail": "平眉显温柔减龄，但过于笔直易显生硬，可在眉尾加入轻微下垂或柔和弧度。",
        "tips": [
            "眉头淡、眉腰平、眉尾略微收细并轻轻下垂，整体保留自然毛流感",
            "眉色比发色浅 1 度，用眉笔一根根填补空缺后以眉刷梳开",
            "圆脸/方脸可在眉峰处加一点柔和角度，帮助修饰脸型",
        ],
    },
    "弯月眉/柳叶眉": {
        "title": "顺其自然，突出柔美弧度",
        "detail": "弯月眉自带温婉气质，修饰时保持流畅曲线，不要把弧度修得过陡。",
        "tips": [
            "用眉笔沿原有弧度轻描，重点补眉尾空缺，眉头保持虚化",
            "眉峰位置控制在眉长 2/3 处，弧度圆润不生硬",
            "搭配同样柔和的眼影渐层与豆沙色唇，整体更协调",
        ],
    },
    "上挑眉/剑眉": {
        "title": "弱化锋利感，保留英气",
        "detail": "上挑眉有气场但易显凌厉，日常妆可略微压低眉峰、柔化眉尾线条。",
        "tips": [
            "眉头用眉刷向下梳平，降低起点高度，缓和攻击感",
            "眉尾不要拉得过长过细，长度与外眼角垂直对齐即可",
            "用眉粉/染眉膏降低颜色浓度，搭配柔和眼妆平衡气场",
        ],
    },
    "下垂眉/八字眉": {
        "title": "抬高眉尾，提振神情",
        "detail": "眉尾下垂容易显疲惫或委屈，可通过修眉与画法把眉尾轻轻抬起。",
        "tips": [
            "修掉眉尾下缘多余毛发，把眉尾终点提高至与眉头基本齐平或略高",
            "画眉时从眉腰向眉尾轻轻上扬，避免压低眉尾",
            "配合眼尾上扬眼线，整体更显精神",
        ],
    },
    "柔和自然眉": {
        "title": "野生毛流感，清爽干净",
        "detail": "原生眉形条件好，以整理和轻补为主，越自然越高级。",
        "tips": [
            "只修杂毛，保留原本眉形骨架",
            "用透明/浅色眉膏梳理定型，空缺处用极细眉笔轻补",
            "搭配伪素颜或清透妆面最出彩",
        ],
    },
}

STYLE_MATRIX: Dict[tuple, Dict[str, str]] = {
    ("圆脸", "圆眼"): {"name": "元气蜜桃甜妹妆", "tagline": "纵向提拉 + 元气桃杏，甜而不腻", "palette": "元气桃杏系", "occasion": "日常约会 / 出游", "difficulty": "简单"},
    ("圆脸", "杏眼"): {"name": "日系清透氛围妆", "tagline": "干净通透，柔和提拉显精致", "palette": "清透奶茶系", "occasion": "通勤 / 日常", "difficulty": "简单"},
    ("圆脸", "丹凤眼"): {"name": "甜酷微辣妆", "tagline": "利落眼尾配立体修容，甜中带飒", "palette": "复古港风系", "occasion": "聚会 / 拍照", "difficulty": "中等"},
    ("圆脸", "细长眼"): {"name": "柔和猫系妆", "tagline": "卧蚕扩眼 + 斜扫腮红，柔和又有神", "palette": "温柔玫瑰系", "occasion": "日常 / 约会", "difficulty": "中等"},
    ("方脸", "圆眼"): {"name": "韩系柔焦妆", "tagline": "柔化下颌 + 圆眼放大，温柔减龄", "palette": "温柔玫瑰系", "occasion": "通勤 / 约会", "difficulty": "简单"},
    ("方脸", "杏眼"): {"name": "温柔知性妆", "tagline": "雾面柔焦，突出端庄骨相", "palette": "清透奶茶系", "occasion": "职场 / 正式场合", "difficulty": "简单"},
    ("方脸", "丹凤眼"): {"name": "港风复古妆", "tagline": "强化古典眼韵，柔化轮廓不减气场", "palette": "复古港风系", "occasion": "晚宴 / 拍照", "difficulty": "中等"},
    ("方脸", "细长眼"): {"name": "高级御姐妆", "tagline": "清冷线条配利落修容，气场全开", "palette": "清冷灰粉系", "occasion": "职场 / 晚间活动", "difficulty": "中等"},
    ("鹅蛋脸", "圆眼"): {"name": "清甜日常妆", "tagline": "保留灵动大眼，轻透自然", "palette": "元气桃杏系", "occasion": "日常 / 约会", "difficulty": "简单"},
    ("鹅蛋脸", "杏眼"): {"name": "伪素颜奶油妆", "tagline": "干净到像没化妆，气质取胜", "palette": "清透奶茶系", "occasion": "通勤 / 面试", "difficulty": "简单"},
    ("鹅蛋脸", "丹凤眼"): {"name": "新中式清雅妆", "tagline": "留白与线条感，凸显东方韵味", "palette": "新中式古典系", "occasion": "国风拍摄 / 聚会", "difficulty": "中等"},
    ("鹅蛋脸", "细长眼"): {"name": "清冷猫系妆", "tagline": "卧蚕扩眼 + 雾感唇，淡颜高级感", "palette": "清冷灰粉系", "occasion": "日常 / 轻社交", "difficulty": "中等"},
    ("瓜子脸/心形脸", "圆眼"): {"name": "女团精致甜妆", "tagline": "丰盈下半脸 + 明媚大眼", "palette": "元气桃杏系", "occasion": "约会 / 拍照", "difficulty": "中等"},
    ("瓜子脸/心形脸", "杏眼"): {"name": "精致千金妆", "tagline": "平衡上宽下窄，温润贵气", "palette": "温柔玫瑰系", "occasion": "宴会 / 约会", "difficulty": "中等"},
    ("瓜子脸/心形脸", "丹凤眼"): {"name": "古典媚眼妆", "tagline": "细挑眼线配柔润唇，古典耐看", "palette": "新中式古典系", "occasion": "拍摄 / 正式场合", "difficulty": "中等"},
    ("瓜子脸/心形脸", "细长眼"): {"name": "清冷氛围妆", "tagline": "补足面中量感，疏离又高级", "palette": "清冷灰粉系", "occasion": "日常 / 摄影", "difficulty": "中等"},
    ("长脸", "圆眼"): {"name": "法式慵懒妆", "tagline": "横向腮红压短脸型，圆眼添灵动", "palette": "温柔玫瑰系", "occasion": "日常 / 咖啡约会", "difficulty": "简单"},
    ("长脸", "杏眼"): {"name": "文艺清透妆", "tagline": "刘海配合横扫腮红，柔和比例", "palette": "清透奶茶系", "occasion": "通勤 / 校园", "difficulty": "简单"},
    ("长脸", "丹凤眼"): {"name": "清冷古典妆", "tagline": "留白眼妆 + 横向提亮，气质沉静", "palette": "新中式古典系", "occasion": "拍摄 / 正式", "difficulty": "中等"},
    ("长脸", "细长眼"): {"name": "清冷厌世妆", "tagline": "低饱和雾感，突出高级疏离气质", "palette": "清冷灰粉系", "occasion": "时尚拍摄 / 晚间", "difficulty": "中等"},
    ("菱形脸", "圆眼"): {"name": "柔雾元气妆", "tagline": "柔化颧骨 + 圆眼减龄，亲和力强", "palette": "元气桃杏系", "occasion": "日常 / 约会", "difficulty": "中等"},
    ("菱形脸", "杏眼"): {"name": "柔雾高级妆", "tagline": "平整面中 + 干净眼妆，低调有质感", "palette": "清透奶茶系", "occasion": "通勤 / 正式", "difficulty": "中等"},
    ("菱形脸", "丹凤眼"): {"name": "复古骨相妆", "tagline": "凸显眼韵与骨相，避开颧骨高光", "palette": "复古港风系", "occasion": "聚会 / 拍照", "difficulty": "中等"},
    ("菱形脸", "细长眼"): {"name": "轻欧式立体妆", "tagline": "填补凹陷 + 卧蚕扩眼，立体柔和", "palette": "清冷灰粉系", "occasion": "晚间 / 摄影", "difficulty": "进阶"},
}


# ---------------------------------------------------------------------------
# 妆容原型库：每个原型 = 一组「五官条件 → 妆容手法」的专业配方
# target 为该原型最适配的客观特征向量（0~1），weight 为各维度在匹配时的重要性。
# 逐人用加权最近原型判定，而不是把所有淡颜小眼归成同一套妆。
# ---------------------------------------------------------------------------
ARCHETYPES: Dict[str, Dict[str, Any]] = {
    "doll": {
        "name": "网感洋娃娃浓眼妆",
        "tagline": "极小眼裂的极致放大：深眼窝 + 粗眼线 + 簇状浓睫 + 立体面中",
        "palette": "元气桃杏系", "occasion": "写真 / 上镜 / 约会", "difficulty": "进阶",
        "why": "眼裂占脸宽最小、五眼指数最高，需要最强的纵向放大；中庭偏长配合立体面中，浓眼妆才压得住。",
        "target": {"eye_small": 0.95, "face_wide": 0.78, "mid_long": 0.84, "lower_long": 0.38,
                   "gap_wide": 0.28, "mid_flat": 0.38, "phoenix": 0.15, "lip_full": 1.0,
                   "skin_dull": 0.05, "skin_warm": 0.75},
        "weight": {"eye_small": 2.2, "mid_long": 1.4, "lip_full": 1.1, "gap_wide": 0.8,
                   "mid_flat": 0.8, "face_wide": 0.6, "lower_long": 0.7},
        "emphasis": {"shadow_depth": 1.35, "liner_weight": 1.35, "lash_density": 1.40,
                     "blush_sat": 1.05, "lip_sat": 0.85, "contour_depth": 1.15,
                     "nose_define": 1.30, "aegyo": 1.15, "brow_depth": 0.95},
    },
    "cream": {
        "name": "韩系奶油甜颜妆",
        "tagline": "丹凤眼 + 长下庭：柔化眉眼、粉杏团状腮红、水光蜜桃唇",
        "palette": "奶油粉杏系", "occasion": "日常精致妆 / 约会 / 拍照", "difficulty": "中等",
        "why": "眼裂偏小但眼型带古典上挑感，眉眼距与下庭偏长、面中偏平；靠柔和眉眼 + 面中粉杏团状腮红提气色最讨巧。",
        "target": {"eye_small": 0.68, "face_wide": 0.84, "mid_long": 0.62, "lower_long": 0.82,
                   "gap_wide": 0.58, "mid_flat": 0.75, "phoenix": 1.0, "lip_full": 0.15,
                   "skin_dull": 0.32, "skin_warm": 0.80},
        "weight": {"phoenix": 2.0, "lip_full": 1.6, "gap_wide": 1.3, "lower_long": 1.2,
                   "eye_small": 1.0, "mid_flat": 0.9, "face_wide": 0.6, "skin_dull": 0.5},
        "emphasis": {"shadow_depth": 0.55, "liner_weight": 0.95, "lash_density": 1.05,
                     "blush_sat": 1.25, "lip_sat": 1.10, "contour_depth": 0.80,
                     "nose_define": 0.80, "aegyo": 1.05, "brow_depth": 0.75},
    },
    "pure": {
        "name": "清冷纯欲氛围妆",
        "tagline": "极短宽脸 + 面中最平：浅粉眼窝、晒伤感团状腮红、雾面玫瑰唇",
        "palette": "清冷灰粉系", "occasion": "日常 / 写真 / 轻社交", "difficulty": "简单",
        "why": "脸型最短宽、眉眼距近、鼻翼窄且面中平，适合低饱和氛围妆；靠粉感腮红与浅眼窝制造柔和的「纯欲」层次，不宜浓眼线。",
        "target": {"eye_small": 0.66, "face_wide": 0.96, "mid_long": 0.82, "lower_long": 0.42,
                   "gap_wide": 0.15, "mid_flat": 0.85, "phoenix": 0.15, "lip_full": 1.0,
                   "skin_dull": 0.14, "skin_warm": 0.70},
        "weight": {"face_wide": 1.6, "gap_wide": 1.6, "mid_flat": 1.5, "mid_long": 1.1,
                   "phoenix": 1.0, "eye_small": 0.9, "lower_long": 0.7},
        "emphasis": {"shadow_depth": 0.40, "liner_weight": 0.60, "lash_density": 0.80,
                     "blush_sat": 1.35, "lip_sat": 0.75, "contour_depth": 0.65,
                     "nose_define": 0.85, "aegyo": 0.95, "brow_depth": 0.60},
    },
    "idol": {
        "name": "精致千金女团妆",
        "tagline": "短宽脸 + 近眉眼距：清晰眼线、分明睫毛、粉杏腮红、水光玫瑰唇",
        "palette": "温柔玫瑰系", "occasion": "约会 / 聚会 / 拍照", "difficulty": "中等",
        "why": "眼裂小、脸短宽但眉眼距近、下庭偏长，眼妆空间有限，适合「线条清晰但不浓重」的精致路子，用光泽唇与团状腮红平衡留白。",
        "target": {"eye_small": 0.90, "face_wide": 0.96, "mid_long": 0.66, "lower_long": 0.70,
                   "gap_wide": 0.10, "mid_flat": 0.74, "phoenix": 0.15, "lip_full": 1.0,
                   "skin_dull": 0.18, "skin_warm": 0.75},
        "weight": {"gap_wide": 1.8, "face_wide": 1.4, "eye_small": 1.5, "lower_long": 1.2,
                   "mid_flat": 1.0, "lip_full": 0.8, "phoenix": 0.8},
        "emphasis": {"shadow_depth": 0.85, "liner_weight": 1.20, "lash_density": 1.25,
                     "blush_sat": 1.15, "lip_sat": 1.20, "contour_depth": 0.95,
                     "nose_define": 1.00, "aegyo": 1.10, "brow_depth": 0.85},
    },
    "cool": {
        "name": "清冷立体猫系妆",
        "tagline": "眼裂大、面中立体：轻眼妆 + 利落眼尾 + 骨相修容，突出原生优势",
        "palette": "清冷灰粉系", "occasion": "通勤 / 时尚拍摄 / 晚间", "difficulty": "中等",
        "why": "眼裂占脸宽大、五眼指数接近标准、面中起伏明显，五官量感已足够；重点是干净底妆与骨相修容，堆浓眼妆反而显脏。",
        "target": {"eye_small": 0.12, "face_wide": 0.65, "mid_long": 0.72, "lower_long": 0.45,
                   "gap_wide": 0.16, "mid_flat": 0.06, "phoenix": 0.85, "lip_full": 0.9,
                   "skin_dull": 0.05, "skin_warm": 0.40},
        "weight": {"eye_small": 2.4, "mid_flat": 1.6, "phoenix": 1.0, "face_wide": 0.7},
        "emphasis": {"shadow_depth": 0.70, "liner_weight": 0.90, "lash_density": 0.70,
                     "blush_sat": 0.70, "lip_sat": 0.85, "contour_depth": 1.10,
                     "nose_define": 0.75, "aegyo": 0.45, "brow_depth": 1.05},
    },
    "fresh": {
        "name": "日系清透氛围妆",
        "tagline": "比例均衡：轻薄底妆、柔和渐层眼影、自然眉，干净耐看",
        "palette": "清透奶茶系", "occasion": "通勤 / 校园 / 日常", "difficulty": "简单",
        "why": "各项客观指标接近标准值，没有需要重点修饰的短板，以质感与配色取胜即可。",
        "target": {"eye_small": 0.42, "face_wide": 0.45, "mid_long": 0.42, "lower_long": 0.45,
                   "gap_wide": 0.40, "mid_flat": 0.40, "phoenix": 0.20, "lip_full": 0.55,
                   "skin_dull": 0.20, "skin_warm": 0.55},
        "weight": {k: 0.9 for k in ("eye_small", "face_wide", "mid_long", "lower_long", "gap_wide", "mid_flat")},
        "emphasis": {"shadow_depth": 0.60, "liner_weight": 0.70, "lash_density": 0.75,
                     "blush_sat": 0.85, "lip_sat": 0.80, "contour_depth": 0.60,
                     "nose_define": 0.70, "aegyo": 0.60, "brow_depth": 0.70},
    },
    "chinese": {
        "name": "新中式清雅妆",
        "tagline": "丹凤眼 + 长脸：留白眼妆、细挑眼线、朱砂豆沙唇，凸显东方韵味",
        "palette": "新中式古典系", "occasion": "国风拍摄 / 正式场合", "difficulty": "进阶",
        "why": "丹凤眼与偏长的脸型适合留白与线条感，重眼影会压掉古典韵味。",
        "target": {"eye_small": 0.52, "face_wide": 0.30, "mid_long": 0.55, "lower_long": 0.55,
                   "gap_wide": 0.60, "mid_flat": 0.45, "phoenix": 1.0, "lip_full": 0.30,
                   "skin_dull": 0.20, "skin_warm": 0.55},
        "weight": {"phoenix": 2.2, "face_wide": 1.6, "gap_wide": 1.0, "lip_full": 0.8},
        "emphasis": {"shadow_depth": 0.65, "liner_weight": 1.05, "lash_density": 0.65,
                     "blush_sat": 0.75, "lip_sat": 1.15, "contour_depth": 0.70,
                     "nose_define": 0.75, "aegyo": 0.40, "brow_depth": 0.90},
    },
    "sweet": {
        "name": "元气蜜桃甜妹妆",
        "tagline": "眉眼距宽 + 下庭长：加粗柔眉、横向蜜桃腮红、微扩水光唇",
        "palette": "元气桃杏系", "occasion": "日常 / 出游 / 约会", "difficulty": "简单",
        "why": "眉眼距与下庭偏长，适合把眉眼画紧凑、把唇画横向饱满，用元气桃杏色减龄提气色。",
        "target": {"eye_small": 0.72, "face_wide": 0.70, "mid_long": 0.12, "lower_long": 0.98,
                   "gap_wide": 0.95, "mid_flat": 0.28, "phoenix": 0.85, "lip_full": 0.85,
                   "skin_dull": 0.28, "skin_warm": 0.85},
        "weight": {"gap_wide": 1.8, "lower_long": 1.8, "mid_long": 1.5, "phoenix": 0.9},
        "emphasis": {"shadow_depth": 0.70, "liner_weight": 0.85, "lash_density": 0.95,
                     "blush_sat": 1.20, "lip_sat": 1.05, "contour_depth": 0.75,
                     "nose_define": 0.65, "aegyo": 0.90, "brow_depth": 1.05},
    },
    "cat": {
        "name": "轻欧美立体骨相妆",
        "tagline": "面中立体、眼裂适中：深眼窝折角 + 挑眼尾 + 强修容",
        "palette": "复古港风系", "occasion": "晚宴 / 拍照 / 舞台", "difficulty": "进阶",
        "why": "面中起伏明显、五官量感足，能承托更深的眼窝折角与明确的轮廓修容。",
        "target": {"eye_small": 0.35, "face_wide": 0.45, "mid_long": 0.60, "lower_long": 0.50,
                   "gap_wide": 0.45, "mid_flat": 0.12, "phoenix": 0.55, "lip_full": 0.60,
                   "skin_dull": 0.30, "skin_warm": 0.60},
        "weight": {"mid_flat": 1.6, "eye_small": 1.2, "phoenix": 0.8},
        "emphasis": {"shadow_depth": 1.30, "liner_weight": 1.25, "lash_density": 1.05,
                     "blush_sat": 0.80, "lip_sat": 1.10, "contour_depth": 1.30,
                     "nose_define": 1.20, "aegyo": 0.55, "brow_depth": 1.15},
    },
    # ---- 风格切换新增：三条与原 9 套色相/浓淡明显拉开的路子 ----
    "retro": {
        "name": "港风明媚浓颜妆",
        "tagline": "雾面暖瓷肌 + 赤陶眼窝 + 利落挑眉 + 枫叶红唇，把五官明艳度拉满",
        "palette": "赤陶枫叶系", "occasion": "写真 / 复古派对 / 晚间", "difficulty": "进阶",
        "why": "暖调肤色与中等偏立体的面中能承托赤陶红棕与雾面红唇；相比粉杏系，浓颜路子靠「色彩对比 + 清晰眉眼线条」提气色，而不是靠放大眼裂。",
        "target": {"eye_small": 0.22, "face_wide": 0.32, "mid_long": 0.72, "lower_long": 0.45,
                   "gap_wide": 0.72, "mid_flat": 0.22, "phoenix": 0.80, "lip_full": 0.95,
                   "skin_dull": 0.38, "skin_warm": 0.95},
        "weight": {"eye_small": 1.8, "mid_flat": 1.5, "skin_warm": 1.2, "face_wide": 1.1, "gap_wide": 0.9},
        "emphasis": {"shadow_depth": 1.20, "liner_weight": 1.30, "lash_density": 0.95,
                     "blush_sat": 0.90, "lip_sat": 1.40, "contour_depth": 1.05,
                     "nose_define": 1.00, "aegyo": 0.55, "brow_depth": 1.30},
    },
    "thai": {
        "name": "轻泰式混血立体妆",
        "tagline": "蜜糖底妆 + 香槟金眼窝 + 野生挑眉 + 焦糖土橘唇，暖调立体感",
        "palette": "琥珀焦糖系", "occasion": "度假 / 派对 / 时尚拍摄", "difficulty": "进阶",
        "why": "眉眼距偏宽、面中有一定起伏且肤色偏暖时，焦糖金棕的深浅层次比粉调更能立起骨相，配合野生眉与土橘腮红呈现健康的混血感。",
        "target": {"eye_small": 0.30, "face_wide": 0.38, "mid_long": 0.62, "lower_long": 0.55,
                   "gap_wide": 0.88, "mid_flat": 0.18, "phoenix": 0.70, "lip_full": 0.85,
                   "skin_dull": 0.55, "skin_warm": 1.0},
        "weight": {"gap_wide": 1.6, "skin_warm": 1.4, "mid_flat": 1.4, "eye_small": 1.3, "face_wide": 1.0},
        "emphasis": {"shadow_depth": 1.15, "liner_weight": 1.10, "lash_density": 1.05,
                     "blush_sat": 1.10, "lip_sat": 1.00, "contour_depth": 1.35,
                     "nose_define": 1.30, "aegyo": 0.65, "brow_depth": 1.35},
    },
    "fairy": {
        "name": "冷感莓果微醺妆",
        "tagline": "冷月光底妆 + 灰紫眼窝 + 微醺莓粉腮红 + 浆果唇，冷调破碎氛围",
        "palette": "莓果微醺系", "occasion": "约会 / 写真 / 夜间社交", "difficulty": "中等",
        "why": "冷调或偏白肤色、面中偏平、眼裂不大的脸，用灰紫莓色系做低明度层次比暖棕更出氛围；重点在眼窝色块与微醺腮红，唇用浆果色收尾。",
        "target": {"eye_small": 0.58, "face_wide": 0.60, "mid_long": 0.68, "lower_long": 0.40,
                   "gap_wide": 0.35, "mid_flat": 0.70, "phoenix": 0.25, "lip_full": 0.70,
                   "skin_dull": 0.10, "skin_warm": 0.08},
        "weight": {"skin_warm": 1.8, "mid_flat": 1.2, "eye_small": 1.0, "skin_dull": 0.9, "phoenix": 0.8},
        "emphasis": {"shadow_depth": 1.05, "liner_weight": 0.95, "lash_density": 1.00,
                     "blush_sat": 1.35, "lip_sat": 1.20, "contour_depth": 0.75,
                     "nose_define": 0.80, "aegyo": 0.95, "brow_depth": 0.90},
    },
}

_VECTOR_KEYS = ("eye_small", "face_wide", "mid_long", "lower_long", "gap_wide",
                "mid_flat", "phoenix", "lip_full", "skin_dull", "skin_warm")

# 各部位手法库：按「本次测量的单项短板」选择，而不是固定 7 条通用文案
TECHNIQUES: Dict[str, Dict[str, Dict[str, Any]]] = {
    "底妆": {
        "亮": {"title": "匀净提亮：把暗沉与瑕疵先压掉",
               "detail": "实测肤色明度偏低、匀净度一般，素颜显没精神的主因在底妆而非彩妆。",
               "tips": ["先用遮瑕精准盖住黑眼圈、痘印与嘴角暗沉，再薄涂比肤色亮半度的粉底",
                        "面中、T 区、下巴中央纵向提亮，保留一点奶油光泽，定妆只压 T 区"]},
        "中": {"title": "轻薄服帖的匀净底妆",
               "detail": "肤色明度中等，重点在匀净与质感，不需要刻意增白。",
               "tips": ["妆前保湿后薄涂贴近肤色的粉底，局部遮瑕代替全脸厚涂",
                        "面中轻扫浅色提亮，定妆只压容易出油的 T 区"]},
        "净": {"title": "通透瓷白肌：只提质感不加厚",
               "detail": "肤色本身明亮，厚粉底反而会盖掉优势，重点是匀净与光泽。",
               "tips": ["用轻薄粉底或气垫薄拍一层，重点遮盖局部泛红与瑕疵",
                        "T 区与苹果肌点少量提亮液，定妆用散粉轻压即可"]},
    },
    "修容": {
        "收": {"title": "收下颌 + 发际线，把短宽脸拉立体",
               "detail": "脸高/宽偏小、下颌相对颧骨偏宽，需要把视觉重心从横向拉回纵向。",
               "tips": ["下颌线由耳前向嘴角斜扫浅暖棕，向下自然过渡，收窄下半张脸",
                        "额角与发际线两侧轻压阴影，配合八字刘海或碎发修饰额颞",
                        "鼻梁、眉骨、下巴中央只做纵向细高光，避免整片横扫颧骨"]},
        "柔": {"title": "轻量轮廓修容，保留原生线条",
               "detail": "脸型比例接近标准，只需极淡的阴影过渡增加层次。",
               "tips": ["颧骨下方与下颌线极淡带过，边缘充分晕开",
                        "T 区与下巴中央轻点高光，不做大面积改变脸型的修容"]},
        "提": {"title": "纵向提拉 + 面中提亮",
               "detail": "横向留白偏多，靠纵向高光与两侧阴影制造立体折角。",
               "tips": ["两侧下颌与太阳穴浅压阴影，中间 T 区纵向提亮",
                        "苹果肌上方轻扫提亮，把视觉重心上移"]},
    },
    "眉妆": {
        "柔": {"title": "柔和平弯浅棕眉，别抢眼妆重心",
               "detail": "眉眼距偏宽时，柔和略粗的浅棕平弯眉能让眉眼更紧凑。",
               "tips": ["眉色比发色浅 1~2 度，眉粉轻铺、眉笔补空缺，眉头保持虚化",
                        "眉峰放在眉长 2/3 处但弧度圆润，眉尾平缓收细、不要高挑细长"]},
        "紧": {"title": "略压低、略加粗的柔和眉，收紧眉眼距",
               "detail": "眉眼间距近，眉下不宜再压深色，用干净的柔和眉形把眼妆空间留出来。",
               "tips": ["沿原生眉骨轻描、眉峰柔化，眉色比眼线浅一档",
                        "眉下缘保持干净，避免深色眉粉晕到眼窝"]},
        "挑": {"title": "带柔和眉峰的微扬弯眉",
               "detail": "短宽脸需要纵向提拉，眉峰略抬、眉尾微扬能拉长脸型比例。",
               "tips": ["眉腰平缓上扬，眉峰放在眉长 2/3 处带一点柔和角度",
                        "眉尾收细微挑，避免横向粗平眉显脸更圆"]},
    },
    "眼妆": {
        "放大浓": {"title": "纵向放大双眼（这套妆的核心）",
                   "detail": "眼裂占脸宽最小、五眼指数最高，细眼线 + 淡睫毛会被眼皮吃掉，必须靠眼影跨度、簇状睫毛与卧蚕一起撑开眼裂。",
                   "tips": ["蜜桃浅杏大面积铺满眼窝，珊瑚橘从眼尾向眼中晕染加深，眼头轻提亮",
                            "内眼线填满睫毛空隙，上眼线沿睫毛根部由细渐粗、眼球正上方略加粗，眼尾延长 2~3mm 微挑",
                            "上睫毛贴 3~5 簇仙子毛/刷浓密型，眼尾略长；下睫毛刷分明或贴 2~3 簇",
                            "卧蚕浅哑光提亮主体 + 细阴影勾下缘，宽度约 3~4mm"]},
        "放大柔": {"title": "粉杏眼窝 + 睁眼可见的眼线，柔和大眼",
                   "detail": "眼裂偏小但五官偏柔和，用浅色大面积眼窝与加粗眼线放大，避免深色烟熏显凶。",
                   "tips": ["浅杏粉铺满眼窝至眉骨下方，暖粉棕只在眼尾 1/3 加深",
                            "内眼线填满，外眼线眼球正上方加粗到睁眼可见，眼尾顺眼型延长 2~3mm",
                            "上睫毛刷浓密或贴 2~3 簇，下睫毛刷分明",
                            "3~4mm 卧蚕提亮 + 极细下缘阴影，减少眼下留白"]},
        "氛围": {"title": "低饱和浅粉眼窝 + 柔和卧蚕",
                 "detail": "眉眼距近、面中平，浅色氛围眼妆比浓眼线更显干净，重点在色块与卧蚕。",
                 "tips": ["雾灰粉/浅藕粉大面积薄铺眼窝，眼尾极淡加深，不画粗眼线",
                          "内眼线只填睫毛根部空隙，眼尾 1~2mm 自然收尾",
                          "睫毛夹翘刷纤长、上下都根根分明，卧蚕浅色提亮约 3mm"]},
        "清晰": {"title": "线条清晰的精致眼妆",
                 "detail": "眉眼距近、眼妆空间有限，靠清晰的眼线与分明睫毛放大，而不是靠大面积深色眼影。",
                 "tips": ["浅玫瑰色薄铺眼窝，眼尾用干枯玫瑰小范围加深折角",
                          "上眼线由细渐粗、眼尾微挑延长 2~3mm，内眼线填满不留白",
                          "上下睫毛分明不结块，卧蚕提亮约 3mm 并勾极细阴影"]},
        "轻": {"title": "轻眼妆：把原生大眼让出来",
               "detail": "眼裂占脸宽大、五官量感已足，重眼影会显脏，重点是干净渐层与利落眼尾。",
               "tips": ["浅色打底薄铺眼窝，眼尾 1/3 用低饱和深色压出折角",
                        "眼线顺眼型细描、眼尾利落延长，睫毛刷纤长分明即可"]},
        "古典": {"title": "留白眼妆 + 细挑羽尾",
                 "detail": "丹凤眼的优势在利落眼尾，留白与线条感比大面积眼影更显韵味。",
                 "tips": ["浅茶褐薄铺眼窝，眼尾用檀木棕小范围加深",
                          "沿睫毛根部由细渐粗，眼尾拉出干净微挑羽尾，下眼线只画眼尾 1/3"]},
    },
    "鼻妆": {
        "立": {"title": "细窄鼻影 + 鼻梁高光，立起面中",
               "detail": "面中起伏偏平，山根到鼻头的明暗层次是变精致的关键。",
               "tips": ["从眉心沿鼻梁两侧向下扫极细窄浅暖棕，到鼻头前渐淡",
                        "鼻梁中央与鼻尖点细窄高光，高光停在中段不要一路拉到鼻尖",
                        "鼻翼外缘轻微收阴影，鼻头不要大面积打亮"]},
        "轻": {"title": "清淡鼻影，只补层次",
               "detail": "鼻部条件较好，只需极淡的明暗过渡。",
               "tips": ["眉心到鼻梁中段极淡带过，鼻尖点一点细高光",
                        "鼻影长度不要超过鼻梁 2/3，避免拉长中庭"]},
        "收": {"title": "收鼻翼 + 立体鼻梁",
               "detail": "鼻翼相对内眦间距偏宽，需要收窄鼻翼外缘并立起鼻梁。",
               "tips": ["鼻翼两侧与鼻头外缘轻压阴影，鼻梁中央纵向细高光",
                        "鼻影保持细窄，避免把鼻子修得更宽"]},
    },
    "腮红": {
        "团": {"title": "面中团状粉杏腮红，缩短中庭",
               "detail": "中庭占比偏高、面中留白多，斜向上扬腮红会拉长脸，团状横向铺开才能把重心压回面中。",
               "tips": ["打在苹果肌靠内侧、鼻翼水平线附近，横向晕染成柔和团状",
                        "不越过颧骨最高点向外斜扫，边缘与底妆无明显分界",
                        "可在鼻梁中段极轻带一笔，制造微晒伤氛围"]},
        "晒": {"title": "晒伤感粉感腮红，柔和短宽轮廓",
               "detail": "脸型最短宽、眉眼距近，横向粉感腮红能柔化轮廓并增加氛围感。",
               "tips": ["低饱和粉杏横扫苹果肌与鼻梁中段，形成柔和的晒伤感",
                        "范围控制在面中，不向颧骨外侧斜上延展",
                        "边缘充分晕开，与眼下卧蚕自然衔接"]},
        "横": {"title": "横向椭圆腮红，压短下庭",
               "detail": "下庭偏长，横向铺开的腮红与饱满唇能把视觉重心上移。",
               "tips": ["苹果肌偏上位置横向轻扫成柔和椭圆，边缘晕开",
                        "颜色选元气蜜桃/粉杏，避免深色修容感腮红"]},
        "斜": {"title": "斜向上扬腮红，提拉轮廓",
               "detail": "圆润短脸需要纵向提拉，斜扫腮红配合修容显脸更立体。",
               "tips": ["从颧骨最高点向太阳穴方向约 30° 斜扫",
                        "范围不要打成苹果肌正圆形，避免更显圆润"]},
        "赤": {"title": "赤陶砖橘斜晕腮红，衬暖调浓颜",
               "detail": "浓颜妆靠暖色对比提气色，砖橘调腮红从颧骨向面中斜晕，与红棕眼窝、红唇连成一片暖调。",
               "tips": ["选砖橘/赤陶色，从颧骨下方向苹果肌内侧斜向晕开，边缘充分过渡",
                        "浓度比日常妆略高但与修容衔接自然，避免打成两块圆形色块",
                        "不用冷粉或高光型腮红，会破坏暖调统一感"]},
        "土": {"title": "暖土橘横向腮红，呼应蜜糖底妆",
               "detail": "轻泰式妆的暖调立体感来自土橘与焦糖色的呼应，横向铺开还能压短下庭。",
               "tips": ["暖土橘从苹果肌横向扫到面中，与下颌修容同色系",
                        "颧骨上方轻带一笔香槟金提亮，制造日晒感光泽",
                        "避开冷调粉色，否则与金棕眼妆脱节"]},
        "醺": {"title": "微醺莓粉腮红，冷调氛围重点",
               "detail": "冷调莓果妆的层次重心在腮红，微醺感莓粉大面积薄铺眼下与面中，制造破碎氛围。",
               "tips": ["莓粉从眼下向苹果肌薄铺，鼻梁中段极轻带一笔",
                        "范围可略高于常规腮红，与灰紫眼窝自然衔接",
                        "保持低明度雾感，不要叠高光或暖橘调"]},
    },
    "唇妆": {
        "水光": {"title": "水光蜜桃唇，柔化唇峰微微扩唇",
                 "detail": "素颜唇色淡、唇缘不够清晰，水光质地能增加五官存在感又不抢眼妆。",
                 "tips": ["选镜面/水光蜜桃豆沙色，唇峰画圆润、沿唇缘微扩 1mm",
                          "下唇中央点一点高光增加饱满度，唇周用遮瑕干净收边"]},
        "雾面": {"title": "雾面玫瑰唇，收敛厚唇量感",
                 "detail": "唇形饱满，哑光/雾面低饱和色能收敛量感、突出眼妆重心。",
                 "tips": ["用雾面玫瑰豆沙薄涂全唇，唇缘略微向内收",
                          "避免镜面高光涂满全唇，中央点极少量光泽即可"]},
        "横向": {"title": "横向饱满水光唇，平衡下庭",
                 "detail": "下庭偏长，唇妆画横向饱满能平衡比例、增加明艳度。",
                 "tips": ["水光桃杏色沿唇形横向铺开，唇峰圆润",
                          "下唇中央点高光，嘴角干净不向外扩太多"]},
        "渐": {"title": "柔和渐变唇，保持清冷氛围",
               "detail": "整体走低饱和氛围妆，唇妆不宜高饱和抢戏。",
               "tips": ["灰调梅子/玫瑰色由唇中央向外晕开，唇缘柔化",
                        "轻微点光，避免清晰全唇线"]},
        "枫": {"title": "雾面枫叶红唇，定住浓颜重心",
               "detail": "港风浓颜妆的明艳度由红唇收尾，雾面质地配清晰唇线，与赤陶眼窝形成暖调对比。",
               "tips": ["先用唇线笔修出清晰唇峰与唇角，再薄涂枫叶红/砖红棕雾面唇",
                        "唇缘干净不外扩，中央不加高光，保留哑光质感",
                        "眼妆已够重时唇色可略压暗，避免整张脸都是高饱和"]},
        "焦": {"title": "焦糖奶茶唇，平衡暖调立体妆",
               "detail": "金棕眼窝与土橘腮红已是暖调重点，唇用焦糖奶茶收尾，既有存在感又不抢骨相。",
               "tips": ["焦糖奶茶/土棕调沿唇形铺开，唇峰圆润略横向",
                        "唇缘用遮瑕干净收边，中央点极少量光泽",
                        "避开正红与冷粉，会打断暖调整体感"]},
        "莓": {"title": "浆果梅渐变唇，冷调微醺收尾",
               "detail": "冷感莓果妆用浆果梅由内向外渐变，与灰紫眼窝、微醺腮红统一在冷调氛围里。",
               "tips": ["浆果梅色点在唇中央向外晕开，唇缘柔化不做锐利唇线",
                        "叠极少量透明光泽即可，避免亮片或暖橘调",
                        "唇色比腮红略深一档，压住整体明度"]},
    },
}


def _proportion_tips(analysis: Dict[str, Any]) -> List[str]:
    tips: List[str] = []
    p = analysis["proportions"]
    upper, middle, lower = p["three_courts_pct"]
    if upper > 37:
        tips.append("上庭偏长（%.0f%%）：用空气刘海、八字刘海或发际线粉压低额高，比修容更有效。" % upper)
    elif upper < 29:
        tips.append("上庭偏短（%.0f%%）：把眉毛略微上挑、避免厚重齐刘海，可露出额头拉长上庭。" % upper)
    if middle > 37:
        tips.append("中庭偏长（%.0f%%）：鼻影不要过长，腮红位置略抬高并向横延展，可视觉缩短中庭。" % middle)
    elif middle < 29:
        tips.append("中庭偏短（%.0f%%）：鼻梁高光细长延伸、鼻影纵向拉长，帮助拉长中庭。" % middle)
    if lower > 37:
        tips.append("下庭偏长（%.0f%%）：唇妆画得更横向饱满，下巴中央轻扫阴影，避免尖长下巴修容。" % lower)
    elif lower < 29:
        tips.append("下庭偏短（%.0f%%）：下巴中央纵向提亮，唇形略收窄，避免横向过宽的唇妆。" % lower)
    if p["five_eye_units"] < 4.6:
        tips.append("眼距偏宽：眉头可适度向中间靠拢 1~2mm，眼头加深、眼尾不外拉太长。")
    elif p["five_eye_units"] > 5.4:
        tips.append("眼距偏窄：眉头略向外舒展，眼头留白、眼影向外晕染，让五官更舒展。")
    if p["brow_eye_gap_ratio"] < 0.9:
        tips.append("眉眼间距偏近：眉下方避免深色眼影，用浅色打底并保持眉色清淡，会显得更舒展。")
    elif p["brow_eye_gap_ratio"] > 1.6:
        tips.append("眉眼间距偏宽：可略微加粗眉毛下缘或加深眉骨阴影，让眉眼更紧凑有神。")
    if not tips:
        tips.append("三庭五眼比例均衡（%s / 五眼指数 %.1f），无需刻意调整比例，把重点放在质感与配色上即可。" %
                    ("/".join("%.0f%%" % x for x in p["three_courts_pct"]), p["five_eye_units"]))
    return tips


def face_profile(analysis: Dict[str, Any], archetype: str = None) -> Dict[str, Any]:
    """把一张脸的客观测量编码成特征向量，匹配最合适的妆容原型并输出数值化处方。

    与渲染器共用 strategy 系数，保证「推荐什么妆，就画出什么妆」。
    每一步妆容手法都按本张脸的单项短板选择，不同人脸不会拿到同一套方案。
    archetype 为空时自动加权最近匹配；传入原型 key 则切换风格（仍保留客观画像与匹配距供参考）。
    """
    m = analysis.get("metrics", {}) or {}
    p = analysis.get("proportions", {}) or {}
    skin = analysis.get("skin", {}) or {}
    f = analysis["features"]
    eye = f["eye"]["name"]
    mouth = f["mouth"]["name"]
    nose = f["nose"]["name"]
    brow = f["brow"]["name"]
    face = analysis["face_shape"]["name"]

    def _num(key: str, default: float) -> float:
        v = m.get(key, p.get(key, default))
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
        return max(lo, min(hi, x))

    ratio = _num("ratio_h_w", 1.40)
    e2f = _num("eye_to_face", 0.22)
    fe = _num("five_eye_units", 5.0)
    gap = _num("brow_eye_gap_ratio", 1.2)
    alar = _num("alar_to_intercanthal", 1.0)
    jaw = _num("jaw_to_cheek", 0.90)
    third = p.get("three_courts_pct", [33.0, 34.0, 33.0])
    upper, mid, lower = (float(x) for x in third)
    bright = float(skin.get("brightness", 0.70))
    warmth = float(skin.get("warmth", 0.15))
    evenness = float(skin.get("evenness", 0.65))
    tone = str(skin.get("tone", "中性自然皮"))

    lip_full = {"饱满厚唇": 1.0, "宽唇": 1.0, "标准唇形": 0.55,
                "薄唇": 0.15, "樱桃小嘴": 0.15}.get(mouth, 0.55)
    phoenix = {"丹凤眼": 1.0, "细长眼": 0.60, "杏眼": 0.15, "圆眼": 0.0}.get(eye, 0.2)
    v = {
        "eye_small": _clamp((0.232 - e2f) / 0.055) * 0.62 + _clamp((fe - 4.75) / 0.95) * 0.38,
        "face_wide": _clamp((1.40 - ratio) / 0.30),
        "mid_long": _clamp((mid - 33.0) / 11.0),
        "lower_long": _clamp((lower - 33.0) / 12.0),
        "gap_wide": _clamp((gap - 0.95) / 1.10),
        "mid_flat": _clamp((1.05 - alar) / 0.28),
        "phoenix": phoenix,
        "lip_full": lip_full,
        "skin_dull": _clamp((0.76 - bright) / 0.28),
        "skin_warm": _clamp((warmth - 0.06) / 0.18),
    }

    # 加权最近原型：不同特征组合会落到不同原型，而不是统一覆盖成一套妆
    ranking = []
    for key, arch in ARCHETYPES.items():
        tw = arch["weight"]
        d = sum(tw.get(k, 0.35) * (v[k] - arch["target"].get(k, 0.5)) ** 2 for k in _VECTOR_KEYS)
        d /= sum(tw.get(k, 0.35) for k in _VECTOR_KEYS)
        ranking.append((d, key))
    ranking.sort()
    best_d, auto_key = ranking[0]
    # 用户切换风格时只换「妆容配方」，客观画像与匹配距仍如实保留
    arch_key = archetype if (archetype in ARCHETYPES) else auto_key
    arch = ARCHETYPES[arch_key]
    emph = arch["emphasis"]
    is_auto = arch_key == auto_key
    chosen_d = dict((k, d) for d, k in ranking).get(arch_key, best_d)

    def _s(x: float, hi: float = 1.5) -> float:
        return round(_clamp(x, 0.0, hi), 3)

    eye_enlarge = _s(0.25 + 1.25 * v["eye_small"])
    strategy = {
        "eye_enlarge": eye_enlarge,
        "lash_cluster": _s(eye_enlarge * emph["lash_density"]),
        "aegyo": _s(eye_enlarge * 0.9 * emph["aegyo"]),
        "blush_round": _s(0.25 + 0.85 * v["mid_long"] + 0.35 * v["face_wide"]),
        "jaw_slim": _s((0.25 + 0.95 * v["face_wide"]) * (1.10 if jaw > 0.82 else 0.85)),
        "midface_glow": _s(0.25 + 0.90 * v["mid_flat"] + 0.30 * v["mid_long"]),
        "nose_define": _s((0.20 + 0.90 * v["mid_flat"]) * emph["nose_define"]),
        "base_bright": _s(0.35 + 0.60 * v["skin_dull"] + 0.40 * (1.0 - evenness) + 0.25 * v["eye_small"]),
        "lip_gloss": _s(0.55 if mouth in ("饱满厚唇", "宽唇") else 1.0),
        # 新增：按原型调手法强度，让不同妆容在脸上真的不一样
        "shadow_depth": _s((0.30 + 0.85 * v["eye_small"]) * emph["shadow_depth"]),
        "liner_weight": _s((0.45 + 0.70 * v["eye_small"] + 0.25 * v["phoenix"]) * emph["liner_weight"]),
        "lash_density": _s(emph["lash_density"]),
        "blush_sat": _s((0.40 + 0.60 * v["mid_long"] + 0.30 * v["face_wide"]) * emph["blush_sat"]),
        "lip_sat": _s(emph["lip_sat"]),
        "contour_depth": _s((0.30 + 0.80 * v["face_wide"]) * emph["contour_depth"]),
        "brow_depth": _s(emph["brow_depth"]),
        "aegyo_shadow": _s(0.35 + 0.75 * v["eye_small"]),
    }

    # 逐人画像：每条都带本张脸的实测数字
    traits: List[Dict[str, str]] = []
    traits.append({
        "name": "脸型与轮廓",
        "finding": "脸高/宽 %.2f、下颌/颧骨 %.2f，判定「%s」" % (ratio, jaw, face),
        "impact": ("横向留白多、轮廓不够收，清淡妆会更显脸平" if v["face_wide"] > 0.6
                   else "轮廓比例接近标准，无需大改骨相"),
        "fix": ("下颌与发际线纵向修容收窄，面中 T 区纵向提亮" if v["face_wide"] > 0.6
                else "轻量修容保留原生线条，只补层次"),
    })
    traits.append({
        "name": "眼裂与眼型",
        "finding": "眼宽占脸宽 %.1f%%，五眼指数 %.2f，眉眼距/眼高 %.2f，眼型「%s」" % (e2f * 100, fe, gap, eye),
        "impact": ("五官量感小、眼神容易无神，是变好看的第一优先级" if v["eye_small"] > 0.6
                   else "眼裂够大、五官量感足，重眼影反而显脏"),
        "fix": ("浅色大面积眼窝 + 睁眼可见眼线 + 簇状上下睫毛 + 卧蚕纵向放大" if v["eye_small"] > 0.6
                else "轻眼妆 + 利落眼尾，突出原生眼型优势"),
    })
    traits.append({
        "name": "三庭与面中",
        "finding": "上/中/下庭 %.1f%% / %.1f%% / %.1f%%，鼻翼/内眦间距 %.2f，鼻型「%s」" % (upper, mid, lower, alar, nose),
        "impact": ("中庭偏长、面中留白多，斜扫腮红会进一步拉长" if v["mid_long"] > 0.6
                   else "三庭比例尚可，面中层次靠鼻影高光补足"),
        "fix": ("面中团状/横向腮红缩短中庭，鼻影与高光暂停在鼻梁中段" if v["mid_long"] > 0.6
                else "细窄鼻影 + 鼻梁细高光立起面中"),
    })
    traits.append({
        "name": "眉眼间距",
        "finding": "眉眼距/眼高 %.2f，原生眉形「%s」" % (gap, brow),
        "impact": ("眉眼略松散，但眼影可向上晕染的空间较大" if v["gap_wide"] > 0.45
                   else "眉眼紧凑，眼妆空间有限，需靠线条清晰度取胜"),
        "fix": ("眼影晕染至眉骨下方，眉形略压低加粗让眉眼更紧凑" if v["gap_wide"] > 0.45
                else "眉下缘保持干净，眼线睫毛分明，避免大面积深色眼影"),
    })
    traits.append({
        "name": "唇形与肤色",
        "finding": "唇型「%s」，肤色「%s」（明度 %.2f、冷暖 %.2f、匀净度 %.2f）" % (mouth, tone, bright, warmth, evenness),
        "impact": ("唇部饱满、深色镜面唇会抢走眼妆重心" if lip_full >= 0.9
                   else "唇部存在感偏弱，需要水光质地与微扩唇"),
        "fix": ("雾面低饱和玫瑰/桃杏色，唇缘略内收" if lip_full >= 0.9
                else "水光蜜桃豆沙，唇峰圆润微扩、下唇点高光"),
    })

    # 优先级：按偏离标准的程度排序，决定这套妆先解决什么
    focus_map = [
        ("放大双眼", v["eye_small"]), ("收窄轮廓", v["face_wide"]),
        ("缩短中庭", v["mid_long"]), ("平衡下庭", v["lower_long"]),
        ("立起面中", v["mid_flat"]), ("收紧眉眼", v["gap_wide"]),
        ("提亮底妆", v["skin_dull"]),
    ]
    focus = [n for n, val in sorted(focus_map, key=lambda x: -x[1])[:3] if val > 0.35]
    if not focus:
        focus = ["质感与配色"]

    signature = "%s · %s · %s" % (
        "短宽脸" if v["face_wide"] > 0.6 else "均衡脸型",
        "小眼裂" if v["eye_small"] > 0.6 else "大眼裂",
        "面中偏平" if v["mid_flat"] > 0.6 else "面中立体")
    head = ("实测画像「%s」：脸高/宽 %.2f、眼宽占脸宽 %.1f%%、五眼指数 %.2f、中庭 %.1f%%、肤色%s。" %
            (signature, ratio, e2f * 100, fe, mid, tone))
    if is_auto:
        note = (head + "系统从 %d 套妆容原型中匹配到「%s」——%s 本张脸的妆容重心依次为：%s。" %
                (len(ARCHETYPES), arch["name"], arch["why"], " > ".join(focus)))
        switch_note = ""
    else:
        note = (head + "系统最匹配的是「%s」（匹配距 %.4f）；当前按你的选择切换到「%s」（匹配距 %.4f）——%s "
                "客观短板不变，只是换一套色彩与手法路子，妆容重心仍为：%s。" %
                (ARCHETYPES[auto_key]["name"], best_d, arch["name"], chosen_d, arch["why"],
                 " > ".join(focus)))
        switch_note = ("这套风格在你脸上的客观适配度为匹配距 %.4f，最适配的是「%s」（%.4f）；"
                       "切换后保留放大双眼/收窄轮廓等必要修饰，只改变配色、浓淡与眉眼线条。" %
                       (chosen_d, ARCHETYPES[auto_key]["name"], best_d))
    return {
        "traits": traits, "strategy": strategy, "note": note,
        "custom": True, "keywords": [signature, arch["name"]],
        "vector": {k: round(float(x), 3) for k, x in v.items()},
        "archetype": arch_key, "archetype_name": arch["name"],
        "auto_archetype": auto_key, "auto_archetype_name": ARCHETYPES[auto_key]["name"],
        "is_auto": is_auto, "distance": round(chosen_d, 4),
        "auto_distance": round(best_d, 4), "switch_note": switch_note,
        "why": arch["why"], "focus": focus, "signature": signature,
        "ranking": [{"name": ARCHETYPES[k]["name"], "key": k, "distance": round(d, 4)}
                    for d, k in ranking],
    }


def make_steps(analysis: Dict[str, Any], profile: Dict[str, Any]) -> List[Dict[str, Any]]:
    """按本张脸的单项短板，从手法库中逐部位选配方，生成 7 步妆容方案。"""
    v = profile["vector"]
    a = profile["archetype"]
    m = analysis.get("metrics", {}) or {}
    p = analysis.get("proportions", {}) or {}
    skin = analysis.get("skin", {}) or {}
    alar = float(m.get("alar_to_intercanthal", 1.0))
    gap = float(p.get("brow_eye_gap_ratio", 1.2))
    evenness = float(skin.get("evenness", 0.65))
    lower = float(p.get("three_courts_pct", [33.0, 34.0, 33.0])[2])
    lip_full = v["lip_full"]

    # 底妆：按肤色明度与匀净度
    if v["skin_dull"] > 0.45 or evenness < 0.55:
        base_k = "亮"
    elif v["skin_dull"] < 0.12 and evenness > 0.75:
        base_k = "净"
    else:
        base_k = "中"
    # 修容：按短宽程度
    contour_k = "收" if v["face_wide"] > 0.70 else ("提" if v["face_wide"] > 0.45 else "柔")
    # 眉妆：按眉眼距与脸型
    brow_k = "柔" if v["gap_wide"] > 0.45 else ("紧" if v["gap_wide"] < 0.22 else "挑")
    # 眼妆：按原型 + 眼裂大小
    eye_k = {
        "doll": "放大浓", "cream": "放大柔", "pure": "氛围", "idol": "清晰",
        "cool": "轻", "fresh": "氛围", "chinese": "古典", "sweet": "放大柔", "cat": "放大浓",
        "retro": "放大浓", "thai": "放大柔", "fairy": "氛围",
    }.get(a, "清晰")
    # 鼻妆：按面中立体度与鼻翼
    nose_k = "立" if v["mid_flat"] > 0.6 else ("收" if alar > 1.02 else "轻")
    # 腮红：按中庭 / 下庭 / 原型（新原型有专属手法）
    arch_blush = {"retro": "赤", "thai": "土", "fairy": "醺"}
    if a in arch_blush:
        blush_k = arch_blush[a]
    elif a == "pure":
        blush_k = "晒"
    elif v["mid_long"] > 0.6 or v["face_wide"] > 0.7:
        blush_k = "团"
    elif lower > 39:
        blush_k = "横"
    else:
        blush_k = "斜"
    # 唇妆：按唇形与原型
    arch_lip = {"retro": "枫", "thai": "焦", "fairy": "莓"}
    if a in arch_lip:
        lip_k = arch_lip[a]
    elif a == "pure":
        lip_k = "渐"
    elif lip_full >= 0.9:
        lip_k = "雾面"
    elif lower > 40:
        lip_k = "横向"
    else:
        lip_k = "水光"

    keys = [("底妆", base_k), ("修容", contour_k), ("眉妆", brow_k), ("眼妆", eye_k),
            ("鼻妆", nose_k), ("腮红", blush_k), ("唇妆", lip_k)]
    steps = []
    for part, k in keys:
        t = TECHNIQUES[part][k]
        steps.append({"part": part, "title": t["title"], "detail": t["detail"], "tips": list(t["tips"])})
    return steps


def eye_brow_plan(analysis: Dict[str, Any], strategy: Dict[str, float] = None,
                  profile: Dict[str, Any] = None) -> Dict[str, Any]:
    """结合眼型、眉形、脸型、眉眼比例与匹配到的妆容原型，逐项判断眼线/睫毛/卧蚕/眉形。"""
    face = analysis["face_shape"]["name"]
    eye = analysis["features"]["eye"]["name"]
    brow = analysis["features"]["brow"]["name"]
    p = analysis["proportions"]

    # 眼线：是否需要 + 依据 + 画法
    liner = {
        "圆眼": ("建议画（横向拉长）", "圆眼眼裂偏圆，用平直微扬的眼线向外延长可增加利落感、显眼睛更长",
                 "从瞳孔外缘起笔，向后平直拉出 3~5mm，眼尾微微上扬并略加粗，下眼线留白"),
        "杏眼": ("建议画（自然细线）", "杏眼比例标准，细眼线能放大清澈感而不破坏原生圆润优势",
                 "内眼线填满睫毛根部空隙，外眼线顺眼型自然延长 2~3mm，粗细不超过 2mm"),
        "丹凤眼": ("建议画（强化羽尾）", "丹凤眼的优势在利落眼尾，顺着眼型描画能放大古典韵味",
                   "沿睫毛根部由细渐粗，眼尾顺势拉长并微挑成干净羽尾，下眼线只画眼尾 1/3 并晕开"),
        "细长眼": ("需要，但换画法", "细长眼不宜再拉长眼尾，应在眼球正上方加粗以增高眼裂、显更有神",
                   "眼球正上方略微加粗、睁眼可见线条，眼尾不延长或仅 1~2mm，避免更显狭长"),
    }.get(eye)

    # 睫毛：是否需要 + 依据 + 画法
    lash = {
        "圆眼": ("建议刷（眼尾放射）", "圆眼适合把睫毛向眼尾放射状梳开，配合眼线拉长眼型、不显圆肿",
                 "夹翘后以眼尾加长为主，刷成放射扇形，下睫毛轻刷即可"),
        "杏眼": ("建议刷（自然纤长）", "杏眼搭配自然纤长睫毛最显清澈干净，无需浓密夸张",
                 "夹出自然弧度，刷纤长型睫毛膏，根根分明、不结块"),
        "丹凤眼": ("可淡刷（不宜过卷）", "丹凤眼线条本身清利，睫毛过密过卷会削弱古典清冷感",
                   "只轻刷一层纤长型、不夹成太阳花，下睫毛基本省略"),
        "细长眼": ("重点刷（含下睫毛）", "细长眼要用上下睫毛同时增加纵向高度，放大效果最明显",
                   "上睫毛夹翘刷浓密，下睫毛刷浓或贴 3~4 簇下睫毛，纵向扩眼"),
    }.get(eye)

    # 卧蚕：是否需要 + 依据 + 画法
    aegyo = {
        "圆眼": ("可省略或极淡", "圆眼本身偏圆润，卧蚕画厚容易显浮肿，只需极淡提亮",
                 "如要画，用浅哑光在下眼睑中段轻点提亮，阴影几乎省略"),
        "杏眼": ("建议淡画", "淡卧蚕能增加温柔灵动感，与杏眼的清透气质相衬",
                 "下眼睑前半段浅色提亮，下方用极细阴影勾勒，宽度不超过 3mm"),
        "丹凤眼": ("不建议明显卧蚕", "过圆过厚的卧蚕会削弱丹凤眼的古典眼韵，保持眼下留白更高级",
                   "可省略；若画仅用极浅珠光带过，不勾阴影"),
        "细长眼": ("重点画", "卧蚕是细长眼纵向放大、柔化清冷感的关键一步",
                   "浅哑光提亮卧蚕主体 + 细阴影勾勒下缘，立刻增加眼睛高度与柔和度"),
    }.get(eye)

    # 按「本张脸需要放大双眼的程度」分级覆盖通用眼型规则：
    # 小眼裂的脸若沿用「淡刷睫毛 / 不建议卧蚕 / 细眼线」会等于白画，但程度随人而异。
    st = strategy or {}
    ee = st.get("eye_enlarge", 0.0)
    arch = (profile or {}).get("archetype", "")
    if arch in ("doll", "cat", "retro") and ee >= 1.05:
        liner = ("建议画（粗而清晰的加粗眼线）",
                 "眼裂占脸宽最小、五眼指数最高，细眼线睁眼会被眼皮吃掉；加粗到睁眼可见才能真正放大双眼",
                 "内眼线填满，上眼线沿睫毛根部由细渐粗、眼球正上方明显加粗，眼尾延长 2~3mm 微挑")
        lash = ("重点贴簇状浓睫（含下睫毛）",
                "这套妆放大双眼最关键的一步：浓密簇状上睫毛 + 分明下睫毛，纵向把眼裂撑开",
                "上睫毛夹翘后贴 3~5 簇仙子毛或刷浓密型、眼尾略长；下睫毛刷分明或贴 2~3 簇")
        aegyo = ("重点画卧蚕",
                 "卧蚕纵向增加眼睛高度、柔化中庭留白，是小眼放大与减龄的核心",
                 "浅哑光提亮卧蚕主体，下方用极细阴影勾一条柔和卧蚕线，宽度约 3~4mm")
    elif arch in ("cream", "idol", "sweet", "doll", "cat", "retro", "thai", "fairy") and ee >= 0.85:
        liner = ("建议画（睁眼可见的眼线）",
                 "眼裂偏小、五官量感低，眼线要加粗到睁眼可见，但不必走浓妆路线",
                 "沿睫毛根部由细渐粗，眼球正上方略加粗，眼尾顺眼型延长 2~3mm，内眼线填满不留白")
        lash = ("建议刷浓密 / 贴 2~3 簇（含下睫毛）",
                "上下睫毛同时增加纵向高度，是小眼放大最有效的一步",
                "上睫毛夹翘刷浓密或贴 2~3 簇，眼尾略长；下睫毛刷分明、根根不结块")
        aegyo = ("建议画卧蚕",
                 "卧蚕能增加眼睛高度、减少眼下留白，与团状腮红衔接更减龄",
                 "浅色提亮卧蚕主体，下方极细阴影勾下缘，宽度约 3mm")
    elif arch in ("pure", "fresh") or ee >= 0.60:
        liner = ("建议画（细但清晰）",
                 "眼裂条件尚可，重点在线条干净而非加粗",
                 "内眼线填满睫毛空隙，外眼线顺眼型细描、眼尾自然延长 1~2mm")
        lash = ("建议刷（纤长分明）",
                 "纤长分明的上下睫毛比浓密假睫更贴合这套氛围妆",
                 "夹翘后刷纤长型，上下都根根分明，不结块")
        aegyo = ("建议淡画卧蚕",
                 "浅卧蚕增加柔和灵动感，不宜画厚显肿",
                 "下眼睑中段浅色提亮、极细阴影勾下缘，宽度不超过 3mm")

    # 眉形：结合脸型与原生眉形，给出「画什么形状」
    face_brow = {
        "圆脸": ("略带眉峰的柔和微扬弯眉", "圆脸线条柔和，眉峰略抬、眉尾微扬可纵向拉长脸型，避免平粗一字眉显脸更圆",
                 "眉头淡、眉腰平缓上扬，眉峰放在眉长 2/3 处带一点柔和角度，眉尾收细微挑"),
        "方脸": ("圆润弯月眉 / 柔和弧形眉", "方脸下颌棱角明显，用圆润弧线眉柔化硬朗轮廓，避免剑眉加重方正感",
                 "眉峰圆润不锐利、弧度流畅，眉尾顺滑收细，长度与外眼角对齐"),
        "鹅蛋脸": ("顺原生眉形的柔和自然眉", "鹅蛋脸比例均衡、百搭，顺着原生骨架轻描最干净高级",
                   "只修杂毛、轻补空缺，保留自然毛流感，眉色比发色浅 1 度"),
        "瓜子脸/心形脸": ("柔和平弯眉 / 野生自然眉", "下巴尖、上宽下窄，眉形宜柔和舒展，避免眉尾过挑显刻薄",
                          "眉头略淡、眉腰平顺、眉尾轻柔收细，不要拉得过长过细"),
        "长脸": ("平缓一字眉 / 柔和平眉", "长脸需要横向拓宽上庭视觉、压低眉峰以缩短脸长，避免高挑弯眉",
                 "眉腰基本水平、眉峰压低并柔化，眉尾略向两侧延展，整体平缓"),
        "菱形脸": ("柔和略平的自然眉", "菱形脸颧骨突出，眉形宜柔和略平以弱化上半脸的尖锐感、平衡颧骨",
                   "眉头到眉腰平缓、眉峰不锐利，眉尾自然收细，避免过细过挑"),
    }.get(face, ("柔和自然眉", "", ""))
    brow_shape, brow_face_reason, brow_face_how = face_brow

    # 叠加原生眉形的修正提醒
    brow_fix = {
        "下垂眉/八字眉": "；你原生眉尾偏下垂，画时把眉尾终点抬高至与眉头齐平或略高，提振神情",
        "上挑眉/剑眉": "；原生眉峰偏锐，画时略压低眉峰、柔化眉尾，收敛凌厉感",
        "平眉/一字眉": "；原生眉较平直，可在眉峰加一点柔和角度避免呆板",
        "弯月眉/柳叶眉": "；顺着原生弧度描画即可，不要修得过陡",
        "柔和自然眉": "；原生眉条件好，以整理补空为主、尽量少改形状",
    }.get(brow, "")
    brow_reason = brow_face_reason + brow_fix
    brow_how = brow_face_how
    # 同一脸型+原生眉形，在不同妆容原型下眉妆手法也不同
    arch_brow = {
        "doll": "清晰微扬弯眉（衬托浓眼妆）", "cream": "柔和平弯浅棕眉",
        "pure": "雾感柔和自然眉", "idol": "柔和略挑的精致弯眉",
        "cool": "带眉峰的利落自然眉", "fresh": "顺原生眉形的自然眉",
        "chinese": "细挑柳叶眉", "sweet": "略粗的柔和平弯眉", "cat": "清晰拱形眉",
        "retro": "浓色利落挑眉", "thai": "毛流感野生挑眉", "fairy": "柔和浅紫棕平弯眉",
    }
    if arch in arch_brow:
        brow_shape = arch_brow[arch]
        brow_how = brow_face_how + "；本次「%s」原型下眉色与眉峰力度按该风格微调" % (
            (profile or {}).get("archetype_name", "妆容"))

    # 目标眉形几何参数（与渲染器共用，保证"推荐什么形状就画什么形状"）
    # arch 眉峰拱高 / peak_pos 眉峰位置 / tail_dy 眉尾相对原位的高度偏移(负=抬高) / thick 粗细 / cover 原生眉遮盖力度
    face_brow_geo = {
        "圆脸": {"arch": 0.080, "peak_pos": 0.68, "tail_dy": -0.045, "thick": 0.085, "cover": 0.78},
        "方脸": {"arch": 0.100, "peak_pos": 0.62, "tail_dy": -0.010, "thick": 0.088, "cover": 0.72},
        "鹅蛋脸": {"arch": 0.055, "peak_pos": 0.66, "tail_dy": -0.010, "thick": 0.082, "cover": 0.45},
        "瓜子脸/心形脸": {"arch": 0.045, "peak_pos": 0.64, "tail_dy": 0.010, "thick": 0.078, "cover": 0.55},
        "长脸": {"arch": 0.018, "peak_pos": 0.58, "tail_dy": 0.000, "thick": 0.084, "cover": 0.82},
        "菱形脸": {"arch": 0.038, "peak_pos": 0.62, "tail_dy": -0.005, "thick": 0.080, "cover": 0.60},
    }
    shape = dict(face_brow_geo.get(face, face_brow_geo["鹅蛋脸"]))
    brow_delta = {
        "下垂眉/八字眉": {"tail_dy": -0.080, "arch": 0.020, "cover": 0.90},  # 明显抬高眉尾
        "上挑眉/剑眉": {"tail_dy": 0.055, "arch": -0.030, "cover": 0.86},    # 压低眉峰与眉尾
        "平眉/一字眉": {"arch": 0.055, "cover": 0.78},                       # 加出柔和眉峰
        "弯月眉/柳叶眉": {"arch": 0.025, "cover": 0.52},
        "柔和自然眉": {"cover": 0.38},
    }.get(brow, {})
    for k, v in brow_delta.items():
        if k == "cover":
            shape[k] = max(shape[k], v)
        else:
            shape[k] += v
    shape["arch"] = max(0.012, shape["arch"])
    shape["cover"] = min(0.92, max(0.35, shape["cover"]))
    # 按原型微调眉形几何：氛围/甜颜妆柔化压低，骨相/古典妆保留眉峰
    if arch in ("cream", "pure", "idol", "sweet"):
        shape["arch"] = max(0.028, shape["arch"] - 0.028)
        shape["tail_dy"] = max(shape["tail_dy"], -0.032)
        shape["thick"] = max(shape["thick"], 0.090)
    elif arch in ("cool", "cat", "chinese"):
        shape["arch"] = max(0.050, shape["arch"] + 0.014)
        shape["thick"] = min(shape["thick"], 0.082)
    elif arch in ("retro", "thai"):
        # 浓颜 / 混血路子：眉峰更明确、眉尾更挑、眉色更浓
        shape["arch"] = max(0.065, shape["arch"] + 0.025)
        shape["tail_dy"] = min(shape["tail_dy"], -0.045)
        shape["thick"] = max(shape["thick"], 0.095)
        shape["cover"] = min(0.92, shape["cover"] + 0.10)
    elif arch == "fairy":
        shape["arch"] = max(0.022, shape["arch"] - 0.020)
        shape["thick"] = max(shape["thick"], 0.088)
    shape["name"] = brow_shape

    items = [
        {"part": "眼线", "need": liner[0], "reason": liner[1], "how": liner[2]},
        {"part": "睫毛", "need": lash[0], "reason": lash[1], "how": lash[2]},
        {"part": "卧蚕", "need": aegyo[0], "reason": aegyo[1], "how": aegyo[2]},
        {"part": "眉形", "need": brow_shape, "reason": brow_reason, "how": brow_how},
    ]
    note = "依你的「%s + %s + %s」特征（原型：%s）：眼线%s、睫毛%s、卧蚕%s；眉毛建议画「%s」。" % (
        face, eye, brow, (profile or {}).get("archetype_name", "通用"),
        liner[0], lash[0], aegyo[0], brow_shape)
    return {"items": items, "note": note, "shape": shape}


def suggest_moles(analysis: Dict[str, Any]) -> Dict[str, Any]:
    """结合脸型、唇形、眉眼比例判断是否需要点缀氛围感美痣，以及点在哪里。"""
    face = analysis["face_shape"]["name"]
    mouth = analysis["features"]["mouth"]["name"]
    brow = analysis["features"]["brow"]["name"]
    p = analysis["proportions"]
    if analysis.get("quality", {}).get("yaw_index", 0.0) > 0.32:
        return {"items": [], "note": "头部偏转较明显，为保证位置准确，本次未添加痣修饰。"}

    moles: List[Dict[str, str]] = []
    if face in ("圆脸", "鹅蛋脸", "瓜子脸/心形脸", "长脸", "菱形脸"):
        side = "left" if face in ("圆脸", "鹅蛋脸") else "right"
        moles.append({
            "type": "tear", "side": side, "name": "泪痣", "position": "外眼角下方",
            "reason": "眼下泪痣能提升灵动与氛围感，与「%s」的柔和轮廓很衬" % face,
        })
        if mouth in ("樱桃小嘴", "薄唇", "标准唇形"):
            other = "right" if side == "left" else "left"
            moles.append({
                "type": "lip", "side": other, "name": "唇角痣", "position": "嘴角外上方",
                "reason": "「%s」在唇角斜上方点一颗小痣，慵懒精致，且与泪痣错开左右不显杂乱" % mouth,
            })
    elif face == "方脸":
        if p.get("brow_eye_gap_ratio", 1.0) > 1.35:
            moles.append({
                "type": "brow", "side": "right", "name": "眉下痣", "position": "眉尾正下方",
                "reason": "眉眼间距偏宽，眉尾下方一颗小痣可填补留白、柔化利落骨相",
            })

    if moles:
        note = "依你的「%s + %s」特征，点缀 %s。" % (
            face, mouth, "、".join(m["name"] + "（" + m["position"] + "）" for m in moles))
    else:
        note = "你的「%s」线条干净利落，五官本身辨识度足够，不建议额外加痣修饰。" % face
    return {"items": moles, "note": note}


def recommend(analysis: Dict[str, Any], archetype: str = None) -> Dict[str, Any]:
    """archetype 为空 → 按客观五官自动匹配；指定 key → 同一张脸换一版风格重新出妆。"""
    face = analysis["face_shape"]["name"]
    eye = analysis["features"]["eye"]["name"]
    nose = analysis["features"]["nose"]["name"]
    mouth = analysis["features"]["mouth"]["name"]
    brow = analysis["features"]["brow"]["name"]

    profile = face_profile(analysis, archetype)
    strategy = profile["strategy"]
    arch = ARCHETYPES[profile["archetype"]]
    # 逐人从原型库选风格：同一类脸型也会因眼裂、眉眼距、唇形、肤色的差异落到不同原型
    style = {
        "name": arch["name"], "tagline": arch["tagline"],
        "palette": arch["palette"], "occasion": arch["occasion"], "difficulty": arch["difficulty"],
    }
    steps = make_steps(analysis, profile)

    v = profile["vector"]
    fr = FACE_SHAPE_RULES.get(face, FACE_SHAPE_RULES["鹅蛋脸"])
    avoid = [fr["avoid"], "避免与「%s」冲突的过深修容或过亮全脸高光" % face]
    # 按本张脸的短板追加避雷项，而不是固定一套
    if v["eye_small"] > 0.6:
        avoid.append("避免「伪素颜清淡裸妆」：实测眼裂占脸宽偏小、五官量感低，淡妆等于没化，放大双眼要到位")
        avoid.append("避免细到睁眼看不见的眼线、只刷上睫毛、完全省略卧蚕")
    else:
        avoid.append("避免堆大面积深色眼影与浓假睫：眼裂条件足够，重眼妆会显脏并压掉原生优势")
    if v["mid_long"] > 0.6 or v["face_wide"] > 0.7:
        avoid.append("避免颧骨外侧斜向上扬腮红：会把中庭与脸型拉得更长更宽，改用面中团状/横向腮红")
    if v["mid_flat"] > 0.6:
        avoid.append("避免整片横扫颧骨高光与发灰过重修容：面中偏平，会显脏、显脸更平")
    if v["skin_dull"] > 0.45:
        avoid.append("避免厚哑光深色粉底与不遮瑕直接上彩妆：肤色明度偏低，先匀净提亮才显气色")
    if profile["archetype"] in ("pure", "cream", "fresh", "fairy"):
        avoid.append("避免深色哑光/正红唇与锐利全唇线：显成熟且抢走妆容重心")
    eye_avoid = {
        "圆眼": "避免只画圆圆的下至眼线和横向粗眼影，容易显得眼睛更圆更肿",
        "细长眼": "避免眼尾拉得过长、眼线过细，会显得更狭长或无神",
        "丹凤眼": "避免大面积亮片与过圆卧蚕，会削弱原本的古典眼韵",
        "杏眼": "避免过重烟熏，破坏清透优势",
    }
    if eye in eye_avoid:
        avoid.append(eye_avoid[eye])
    mouth_avoid = {
        "薄唇": "避免哑光裸色与不扩唇直接涂满",
        "饱满厚唇": "避免镜面高光唇釉涂满全唇",
        "樱桃小嘴": "避免深色收窄唇线的画法",
        "宽唇": "避免高饱和正红涂到嘴角最外缘",
        "标准唇形": "避免模糊唇线导致轮廓显散",
    }
    if mouth in mouth_avoid:
        avoid.append(mouth_avoid[mouth])

    palette = _personalize_palette(PALETTES[style["palette"]], analysis.get("skin", {}) or {})
    return {
        "style": {
            "name": style["name"], "tagline": style["tagline"],
            "palette_name": style["palette"], "occasion": style["occasion"],
            "difficulty": style["difficulty"],
            "key": profile["archetype"], "is_auto": profile["is_auto"],
            "auto_name": profile["auto_archetype_name"],
            "distance": profile["distance"], "auto_distance": profile["auto_distance"],
            "switch_note": profile["switch_note"],
            "keywords": [face, eye, brow, mouth, profile["archetype_name"]],
        },
        "palette": palette,
        "steps": steps,
        "proportion_tips": _proportion_tips(analysis),
        "avoid": avoid,
        "moles": suggest_moles(analysis),
        "eye_brow": eye_brow_plan(analysis, strategy, profile),
        "face_profile": profile,
        "strategy": strategy,
        "summary": ("实测画像「%s」，从 %d 套妆容原型中%s「%s」：%s 妆容重心依次为 %s，主色系%s。" %
                    (profile["signature"], len(ARCHETYPES),
                     "匹配到" if profile["is_auto"] else "切换到", style["name"], arch["why"],
                     " > ".join(profile["focus"]), style["palette"])),
    }


def _personalize_palette(palette: List[Dict[str, str]], skin: Dict[str, Any]) -> List[Dict[str, str]]:
    """按实测肤色冷暖/明度给色板做轻微个体化偏移，让同一原型的两个人也不完全同色。"""
    warmth = float(skin.get("warmth", 0.15))
    bright = float(skin.get("brightness", 0.70))
    w = max(-0.040, min(0.040, (warmth - 0.18) * 0.28))   # 轻微个体偏移，避免盖掉原型色板差异
    b = max(-0.030, min(0.030, (bright - 0.72) * 0.18))
    out = []
    for c in palette:
        h = str(c.get("hex", "#CCCCCC")).lstrip("#")
        if len(h) != 6:
            out.append(dict(c))
            continue
        rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        rgb[0] = max(0.0, min(1.0, rgb[0] + w * 0.9 + b))
        rgb[1] = max(0.0, min(1.0, rgb[1] + w * 0.15 + b))
        rgb[2] = max(0.0, min(1.0, rgb[2] - w * 0.9 + b))
        new_hex = "#%02X%02X%02X" % tuple(int(round(x * 255)) for x in rgb)
        d = dict(c)
        d["hex"] = new_hex
        out.append(d)
    return out
```

### 4. `makeup_renderer.py`

> 基于关键点的虚拟上妆渲染：底妆/修容/眉/眼/腮红/唇

```python
# -*- coding: utf-8 -*-
"""
虚拟试妆渲染引擎
依据 MediaPipe FaceLandmarker 478 个关键点与妆容推荐色板，
把「底妆 / 修容 / 高光 / 鼻影 / 眉妆 / 眼影 / 眼线 / 睫毛 / 卧蚕 / 腮红 / 唇妆」
按五官几何位置精准叠加到原始素颜照片上，输出上妆效果图。

所有蒙版均由关键点驱动（非固定贴纸），并按脸型、眼型、唇形、
鼻型、眉形动态调节位置、角度与浓淡，边缘充分羽化以保留原生纹理。
"""

from __future__ import annotations

import base64
import math
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np

from face_analyzer import (
    OVAL_IDS,
    LIPS_OUTER_IDS,
    LIPS_INNER_IDS,
    EYE_IMG_LEFT_IDS,
    EYE_IMG_RIGHT_IDS,
    BROW_IMG_LEFT_UPPER,
    BROW_IMG_LEFT_LOWER,
    BROW_IMG_RIGHT_UPPER,
    BROW_IMG_RIGHT_LOWER,
)


# ---------------------------------------------------------------------------
# 各脸型 / 眼型 / 唇形对应的化妆几何参数
# ---------------------------------------------------------------------------

# 修容：jaw 下颌两侧 / temple 太阳穴 / top 发际线 / chin 下巴尖 / cheek 颧骨 / hl_cheek 苹果肌横向提亮
CONTOUR_CFG: Dict[str, Dict[str, float]] = {
    "圆脸": {"jaw": 0.18, "temple": 0.10, "top": 0.06, "chin": 0.06, "cheek": 0.07, "hl_cheek": 0.04},
    "方脸": {"jaw": 0.19, "temple": 0.06, "top": 0.05, "chin": 0.07, "cheek": 0.06, "hl_cheek": 0.09},
    "鹅蛋脸": {"jaw": 0.05, "temple": 0.03, "top": 0.02, "chin": 0.02, "cheek": 0.04, "hl_cheek": 0.06},
    "瓜子脸/心形脸": {"jaw": 0.02, "temple": 0.13, "top": 0.14, "chin": 0.02, "cheek": 0.03, "hl_cheek": 0.08},
    "长脸": {"jaw": 0.03, "temple": 0.05, "top": 0.17, "chin": 0.16, "cheek": 0.02, "hl_cheek": 0.13},
    "菱形脸": {"jaw": 0.08, "temple": 0.03, "top": 0.02, "chin": 0.03, "cheek": 0.18, "hl_cheek": 0.02},
}

# 腮红：angle 上扬角度(度) / dx,dy 相对位置 / rx,ry 相对脸宽 / alpha 浓度（透光不结块）
BLUSH_CFG: Dict[str, Dict[str, float]] = {
    "圆脸": {"angle": 30, "dx": 1.02, "dy": -0.02, "rx": 0.155, "ry": 0.078, "alpha": 0.42},
    "方脸": {"angle": 4, "dx": 0.98, "dy": -0.05, "rx": 0.150, "ry": 0.088, "alpha": 0.36},
    "鹅蛋脸": {"angle": 14, "dx": 1.00, "dy": 0.00, "rx": 0.150, "ry": 0.084, "alpha": 0.38},
    "瓜子脸/心形脸": {"angle": -4, "dx": 1.05, "dy": 0.07, "rx": 0.168, "ry": 0.090, "alpha": 0.40},
    "长脸": {"angle": 0, "dx": 1.05, "dy": -0.02, "rx": 0.182, "ry": 0.078, "alpha": 0.40},
    "菱形脸": {"angle": 8, "dx": 0.80, "dy": 0.06, "rx": 0.135, "ry": 0.078, "alpha": 0.36},
}

# 眼影：lift 向上晕染高度(眼高倍数) / outer 向外延展(眼宽倍数) / depth 根部浓度 / shimmer 提亮
SHADOW_CFG: Dict[str, Dict[str, float]] = {
    "圆眼": {"lift": 0.85, "outer": 0.14, "depth": 0.46, "shimmer": 0.04},
    "杏眼": {"lift": 1.00, "outer": 0.09, "depth": 0.40, "shimmer": 0.06},
    "丹凤眼": {"lift": 0.80, "outer": 0.12, "depth": 0.38, "shimmer": 0.02},
    "细长眼": {"lift": 1.25, "outer": 0.05, "depth": 0.36, "shimmer": 0.12},
}

# 眼线：thick 相对眼高 / ext 眼尾延长(眼宽倍数) / lift 眼尾上挑(眼宽倍数)
LINER_CFG: Dict[str, Dict[str, float]] = {
    "圆眼": {"thick": 0.12, "ext": 0.08, "lift": 0.018},
    "杏眼": {"thick": 0.11, "ext": 0.05, "lift": 0.008},
    "丹凤眼": {"thick": 0.12, "ext": 0.09, "lift": 0.025},
    "细长眼": {"thick": 0.15, "ext": 0.025, "lift": 0.002},
}

# 唇妆：expand 唇形缩放 / alpha 浓度 / gloss 下唇高光 / inner 咬唇(只涂内侧)
LIP_CFG: Dict[str, Dict[str, float]] = {
    "樱桃小嘴": {"expand": 1.04, "alpha": 0.44, "gloss": 0.08, "inner": 0.0},
    "饱满厚唇": {"expand": 0.96, "alpha": 0.38, "gloss": 0.03, "inner": 0.50},
    "薄唇": {"expand": 1.06, "alpha": 0.45, "gloss": 0.10, "inner": 0.0},
    "标准唇形": {"expand": 1.00, "alpha": 0.44, "gloss": 0.07, "inner": 0.0},
    "宽唇": {"expand": 0.95, "alpha": 0.40, "gloss": 0.04, "inner": 0.12},
}

# 鼻影：width 宽度(脸宽倍数) / alpha / extend 高光延伸(1.0 到鼻尖, 0.65 停在中段)
NOSE_CFG: Dict[str, Dict[str, float]] = {
    "小巧精致鼻": {"width": 0.024, "alpha": 0.09, "extend": 0.90},
    "标准直鼻": {"width": 0.028, "alpha": 0.13, "extend": 1.00},
    "宽鼻翼": {"width": 0.032, "alpha": 0.17, "extend": 1.00},
    "长鼻": {"width": 0.026, "alpha": 0.12, "extend": 0.65},
    "短鼻": {"width": 0.028, "alpha": 0.14, "extend": 1.10},
    "圆润蒜头鼻": {"width": 0.030, "alpha": 0.16, "extend": 0.95},
}

# 妆容策略由 recommender 的客观五官画像给出，渲染器按系数调整上妆手法
_STRATEGY_KEYS = ("eye_enlarge", "lash_cluster", "aegyo", "blush_round", "jaw_slim",
                  "midface_glow", "nose_define", "base_bright", "lip_gloss",
                  "shadow_depth", "liner_weight", "lash_density", "blush_sat",
                  "lip_sat", "contour_depth", "brow_depth", "aegyo_shadow")


def _strategy_of(makeup: Dict[str, Any]) -> Dict[str, float]:
    """读取逐人妆容处方系数（由 recommender 依据客观五官画像生成）。"""
    st = (makeup or {}).get("strategy") or {}
    return {k: max(0.0, min(1.5, float(st.get(k, 0.0)))) for k in _STRATEGY_KEYS}

# 手法库默认强度（用于无策略数据时的兜底）
_DEFAULT_TECH = {"shadow_depth": 0.85, "liner_weight": 1.0, "lash_density": 1.0,
                 "blush_sat": 1.0, "lip_sat": 1.0, "contour_depth": 1.0,
                 "brow_depth": 1.0, "aegyo_shadow": 0.8}


def _tech(st: Dict[str, float], key: str) -> float:
    return float(st.get(key, _DEFAULT_TECH.get(key, 1.0)))


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------

def _hex_rgb(value: str) -> np.ndarray:
    h = str(value).lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return np.array([r, g, b], dtype=np.float32) / 255.0


def _color(palette: List[Dict[str, str]], keyword: str, fallback: str) -> np.ndarray:
    for c in palette:
        if keyword in str(c.get("use", "")):
            return _hex_rgb(c["hex"])
    return _hex_rgb(fallback)


def _poly_mask(shape: Tuple[int, int], poly: np.ndarray, blur: float = 0.0) -> np.ndarray:
    h, w = shape
    m = np.zeros((h, w), dtype=np.float32)
    pts = np.round(poly).astype(np.int32).reshape((-1, 1, 2))
    cv2.fillPoly(m, [pts], 1.0, lineType=cv2.LINE_AA)
    if blur > 0:
        k = max(1, int(round(blur)) | 1)
        m = cv2.GaussianBlur(m, (k, k), 0)
    return m


def _soft_ellipse(shape: Tuple[int, int], cx: float, cy: float,
                  rx: float, ry: float, angle_deg: float = 0.0) -> np.ndarray:
    """柔和椭圆径向渐变（中心 1，边缘平滑衰减，无硬边）。只在局部 ROI 计算以保证速度。"""
    h, w = shape
    out = np.zeros((h, w), dtype=np.float32)
    r = 2.6 * max(rx, ry)  # exp(-2.3 * 2.6^2) ≈ 4e-7，可忽略
    x0, x1 = max(0, int(cx - r)), min(w, int(cx + r) + 1)
    y0, y1 = max(0, int(cy - r)), min(h, int(cy + r) + 1)
    if x1 <= x0 or y1 <= y0:
        return out
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    rad = np.deg2rad(angle_deg)
    ca, sa = float(np.cos(rad)), float(np.sin(rad))
    dx, dy = xx - cx, yy - cy
    u = (dx * ca + dy * sa) / max(rx, 1.0)
    v = (-dx * sa + dy * ca) / max(ry, 1.0)
    out[y0:y1, x0:x1] = np.exp(-2.3 * (u * u + v * v))
    return out


def _resample_polyline(poly: np.ndarray, count: int) -> np.ndarray:
    """按弧长等距重采样折线，用于沿眼睑生成足够密度的睫毛根点。"""
    poly = np.asarray(poly, dtype=np.float32)
    if len(poly) < 2:
        return poly.copy()
    seg = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(poly[:, 0]), np.diff(poly[:, 1])))])
    if seg[-1] <= 1e-6:
        return poly.copy()
    ts = np.linspace(0.0, seg[-1], max(2, int(count)))
    return np.column_stack([np.interp(ts, seg, poly[:, 0]),
                            np.interp(ts, seg, poly[:, 1])]).astype(np.float32)


def _blend(base: np.ndarray, color: np.ndarray, mask: np.ndarray,
           mode: str = "soft", strength: float = 1.0) -> np.ndarray:
    """在 float RGB 空间按混合模式叠加颜色，mask 控制区域与强度（原地修改以提速）。"""
    a = np.clip(mask * strength, 0.0, 1.0)
    ys, xs = np.nonzero(a > 1e-4)
    if len(ys) == 0:
        return base
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    sub = base[y0:y1, x0:x1]
    aa = a[y0:y1, x0:x1, None]
    if mode == "multiply":
        out = sub * (1.0 - aa) + (sub * color) * aa
    elif mode == "screen":
        out = sub * (1.0 - aa) + (1.0 - (1.0 - sub) * (1.0 - color)) * aa
    elif mode == "soft":
        # 按原图亮度调制彩妆颜色，保留皮肤/唇部纹理与立体感；抬亮暗部避免发脏
        luma = (0.299 * sub[..., 0:1] + 0.587 * sub[..., 1:2] + 0.114 * sub[..., 2:3])
        tinted = np.clip(color * (0.56 + 0.78 * luma), 0.0, 1.0)
        out = sub * (1.0 - aa) + tinted * aa
    else:
        out = sub * (1.0 - aa) + color * aa
    base[y0:y1, x0:x1] = np.clip(out, 0.0, 1.0)
    return base


# MediaPipe 478 点标准上/下眼睑序列（按 x 单调、平滑，避免分桶抖动）
EYE_LEFT_UPPER = [33, 246, 161, 160, 159, 158, 157, 173, 133]
EYE_LEFT_LOWER = [33, 7, 163, 144, 145, 153, 154, 155, 133]
EYE_RIGHT_UPPER = [362, 382, 381, 380, 374, 373, 390, 249, 263]
EYE_RIGHT_LOWER = [362, 398, 384, 385, 386, 387, 388, 466, 263]


def _eye_rails_exact(lm: np.ndarray, upper_ids: List[int], lower_ids: List[int],
                     n: int = 16) -> Tuple[np.ndarray, np.ndarray]:
    """用标准眼睑索引插值出平滑的上下眼睑折线。"""
    u = lm[upper_ids].astype(np.float32)
    l = lm[lower_ids].astype(np.float32)
    u = u[np.argsort(u[:, 0])]
    l = l[np.argsort(l[:, 0])]
    x0 = max(float(u[0, 0]), float(l[0, 0]))
    x1 = min(float(u[-1, 0]), float(l[-1, 0]))
    xs = np.linspace(x0, x1, n)
    uy = np.interp(xs, u[:, 0], u[:, 1])
    ly = np.interp(xs, l[:, 0], l[:, 1])
    return np.column_stack([xs, uy]).astype(np.float32), np.column_stack([xs, ly]).astype(np.float32)


def _eye_rails(eye_pts: np.ndarray, n_bins: int = 12) -> Tuple[np.ndarray, np.ndarray]:
    """按 x 分桶求上/下眼睑折线，避免依赖关键点排列顺序。"""
    min_x, max_x = float(eye_pts[:, 0].min()), float(eye_pts[:, 0].max())
    edges = np.linspace(min_x, max_x, n_bins + 1)
    upper: List[Tuple[float, float]] = []
    lower: List[Tuple[float, float]] = []
    for i in range(n_bins):
        sel = eye_pts[(eye_pts[:, 0] >= edges[i]) & (eye_pts[:, 0] <= edges[i + 1])]
        if len(sel):
            x = float((edges[i] + edges[i + 1]) / 2)
            upper.append((x, float(sel[:, 1].min())))
            lower.append((x, float(sel[:, 1].max())))
    if len(upper) < 3:
        upper = [(float(p[0]), float(p[1])) for p in eye_pts]
        lower = upper
    return np.array(upper, dtype=np.float32), np.array(lower, dtype=np.float32)


def _brow_rails(upper_ids: np.ndarray, lower_ids: np.ndarray, n: int = 14):
    """把眉毛上/下缘关键点插值成两条等长折线。"""
    u = upper_ids[np.argsort(upper_ids[:, 0])]
    l = lower_ids[np.argsort(lower_ids[:, 0])]
    x0 = max(float(u[0, 0]), float(l[0, 0]))
    x1 = min(float(u[-1, 0]), float(l[-1, 0]))
    if x1 <= x0:
        x0, x1 = float(min(u[0, 0], l[0, 0])), float(max(u[-1, 0], l[-1, 0]))
    xs = np.linspace(x0, x1, n)
    uy = np.interp(xs, u[:, 0], u[:, 1])
    ly = np.interp(xs, l[:, 0], l[:, 1])
    return np.column_stack([xs, uy]).astype(np.float32), np.column_stack([xs, ly]).astype(np.float32)


def _to_data_url(rgb: np.ndarray, quality: int = 92) -> str:
    bgr = cv2.cvtColor(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


# ---------------------------------------------------------------------------
# 分部位上妆
# ---------------------------------------------------------------------------

def _do_base_and_contour(base: np.ndarray, lm: np.ndarray, analysis: Dict[str, Any],
                         palette: List[Dict[str, str]], strength: float = 1.0,
                         st: Dict[str, float] = None) -> np.ndarray:
    """底妆匀净 + 按脸型定位的修容阴影与高光（st 为五官画像策略）。"""
    st = st or {}
    bb = st.get("base_bright", 0.0)
    js = st.get("jaw_slim", 0.0)
    mg = st.get("midface_glow", 0.0)
    h, w = base.shape[:2]
    oval = lm[OVAL_IDS]
    fw = float(oval[:, 0].max() - oval[:, 0].min())
    fh = float(oval[:, 1].max() - oval[:, 1].min())
    cx = float((oval[:, 0].max() + oval[:, 0].min()) / 2)
    top = float(oval[:, 1].min())
    bottom = float(oval[:, 1].max())

    face_mask = _poly_mask((h, w), oval, blur=max(3.0, 0.025 * fw))
    # 眼 / 唇 / 眉区域不磨皮、不整体提亮，保持五官清晰
    feature_mask = np.zeros((h, w), dtype=np.float32)
    for ids in (EYE_IMG_LEFT_IDS, EYE_IMG_RIGHT_IDS, LIPS_OUTER_IDS,
                BROW_IMG_LEFT_UPPER, BROW_IMG_RIGHT_UPPER):
        feature_mask = np.maximum(feature_mask, _poly_mask((h, w), lm[ids], blur=4.0))
    feature_keepout = np.clip(feature_mask, 0.0, 1.0)
    skin = face_mask * (1.0 - feature_keepout)
    contour_mask = face_mask * (1.0 - feature_keepout)  # 修容/高光避开眼、唇、眉，不污染五官

    # 保边磨皮 + 匀净提亮：让肤色更通透、气色明显变好，仍保留肤质纹理
    bgr = cv2.cvtColor(np.clip(base * 255, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    smooth = cv2.cvtColor(cv2.bilateralFilter(bgr, 9, 22, 22), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    sm = (0.34 + 0.16 * bb) * strength
    base = base * (1.0 - sm * skin[..., None]) + smooth * (sm * skin[..., None])
    # 匀亮 + 轻微暖调提气色；淡颜暗沉脸按策略额外提亮，暗部提得更明显
    lift = (0.030 + 0.040 * bb + (0.58 - base) * (0.085 + 0.10 * bb)) * strength
    base = np.clip(base + skin[..., None] * lift, 0.0, 1.0)

    face = analysis["face_shape"]["name"]
    cfg = CONTOUR_CFG.get(face, CONTOUR_CFG["鹅蛋脸"])
    highlight = _color(palette, "底妆/提亮", "#F6EDE2")
    shadow_color = np.array([0.52, 0.40, 0.34], dtype=np.float32)  # 暖棕修容，立体不发灰
    cf = 1.55 * strength * (0.55 + 0.55 * _tech(st, "contour_depth"))  # 修容力度随妆容原型变化

    def shade(cx_, cy_, rx, ry, ang, alpha, boost=1.0):
        nonlocal base
        m = _soft_ellipse((h, w), cx_, cy_, rx * 1.06, ry * 1.06, ang) * contour_mask * min(alpha * cf * boost, 0.95)
        base = _blend(base, shadow_color, m, "multiply")

    def glow(cx_, cy_, rx, ry, ang, alpha, boost=1.0):
        nonlocal base
        m = _soft_ellipse((h, w), cx_, cy_, rx, ry, ang) * contour_mask * min(alpha * cf * boost, 0.95)
        base = _blend(base, highlight, m, "screen")

    eye_y = float(np.mean([lm[EYE_IMG_LEFT_IDS][:, 1].mean(), lm[EYE_IMG_RIGHT_IDS][:, 1].mean()]))
    nose_y = float(lm[1][1])

    slim_b = 1.0 + 0.65 * js   # 短宽脸：收窄轮廓的阴影更强
    glow_b = 1.0 + 0.35 * mg   # 面中纵向提亮更强（克制，避免一条白鼻梁）

    # 下颌两侧阴影（收窄下半脸，沿下颌线方向倾斜）
    if cfg["jaw"] > 0:
        for s in (-1, 1):
            shade(cx + s * 0.33 * fw, bottom - 0.18 * fh, 0.14 * fw, 0.20 * fh,
                  -s * 22, cfg["jaw"], slim_b)
    # 颧骨下方阴影（弱化骨感）
    if cfg["cheek"] > 0:
        for s in (-1, 1):
            shade(cx + s * 0.38 * fw, nose_y - 0.02 * fh, 0.12 * fw, 0.13 * fh,
                  -s * 15, cfg["cheek"], slim_b)
    # 太阳穴 / 额角阴影（收窄上半脸）
    if cfg["temple"] > 0:
        for s in (-1, 1):
            shade(cx + s * 0.42 * fw, top + 0.22 * fh, 0.12 * fw, 0.18 * fh,
                  s * 12, cfg["temple"], slim_b)
    # 发际线顶部阴影（压低额高）
    if cfg["top"] > 0:
        shade(cx, top + 0.03 * fh, 0.36 * fw, 0.075 * fh, 0, cfg["top"], slim_b)
    # 下巴尖阴影（压短下庭）
    if cfg["chin"] > 0:
        shade(cx, bottom - 0.015 * fh, 0.11 * fw, 0.065 * fh, 0, cfg["chin"])

    # 苹果肌 / 颧骨横向提亮（长脸、方脸增加宽度感）
    if cfg["hl_cheek"] > 0:
        for s in (-1, 1):
            glow(cx + s * 0.30 * fw, eye_y + 0.16 * fh, 0.15 * fw, 0.08 * fh,
                 -s * 8, cfg["hl_cheek"])
    # 额头中央 + 下巴中央 + 眉骨 + 苹果肌提亮（立体光泽感）
    glow(cx, top + 0.14 * fh, 0.17 * fw, 0.11 * fh, 0, 0.14, glow_b)
    glow(cx, bottom - 0.09 * fh, 0.10 * fw, 0.065 * fh, 0, 0.16, glow_b)
    for s in (-1, 1):
        glow(cx + s * 0.21 * fw, float(lm[BROW_IMG_LEFT_UPPER if s < 0 else BROW_IMG_RIGHT_UPPER][:, 1].mean()) - 0.015 * fh,
             0.09 * fw, 0.040 * fh, 0, 0.16, glow_b)
    # 面中纵向细高光：把视觉重心从横向拉回纵向，配合鼻影立体面中
    if mg > 0.35:
        glow(cx, eye_y + 0.20 * fh, 0.070 * fw, 0.16 * fh, 0, 0.07 * mg)
    return base


def _do_nose(base: np.ndarray, lm: np.ndarray, analysis: Dict[str, Any],
             palette: List[Dict[str, str]], strength: float = 1.0,
             st: Dict[str, float] = None) -> np.ndarray:
    """鼻影 + 鼻梁高光，随鼻型调整宽窄与长短。"""
    st = st or {}
    nd = st.get("nose_define", 0.0)
    h, w = base.shape[:2]
    oval = lm[OVAL_IDS]
    fw = float(oval[:, 0].max() - oval[:, 0].min())
    nasion = lm[168]
    tip = lm[1]
    ala_l, ala_r = lm[98], lm[327]
    nose = analysis["features"]["nose"]["name"]
    cfg = NOSE_CFG.get(nose, NOSE_CFG["标准直鼻"])
    shadow = np.array([0.52, 0.41, 0.35], dtype=np.float32)
    hl = _color(palette, "底妆/提亮", "#F6EDE2")
    nf = (1.45 + 0.75 * nd) * strength  # 面中偏平：鼻影与高光都更明确

    n_top = float(nasion[1])
    n_bot = float(tip[1])
    n_len = max(n_bot - n_top, 1.0)
    n_cx = float((ala_l[0] + ala_r[0]) / 2)
    half_w = max(abs(float(ala_r[0] - ala_l[0])) / 2, 0.05 * fw)

    # 鼻梁两侧纵向阴影（由眉头向鼻头渐淡）
    for s in (-1, 1):
        for t in (0.15, 0.50, 0.85):
            y = n_top + t * n_len
            x = n_cx + s * (half_w * (0.72 + 0.36 * t))
            n_strength = min(cfg["alpha"] * (1.0 - 0.40 * t) * nf, 0.70)
            m = _soft_ellipse((h, w), x, y, cfg["width"] * fw, 0.30 * n_len,
                              -s * 6) * n_strength
            base = _blend(base, shadow, m, "multiply")
    # 宽鼻翼 / 蒜头鼻：鼻翼外缘与鼻头两侧额外收紧
    if nose in ("宽鼻翼", "圆润蒜头鼻"):
        for s in (-1, 1):
            m = _soft_ellipse((h, w), n_cx + s * half_w * 1.02, n_bot - 0.06 * n_len,
                              0.035 * fw, 0.08 * n_len, 0) * min(0.34 * nf, 0.6)
            base = _blend(base, shadow, m, "multiply")
        if nose == "圆润蒜头鼻":
            for s in (-1, 1):
                m = _soft_ellipse((h, w), n_cx + s * half_w * 0.45, n_bot + 0.04 * n_len,
                                  0.025 * fw, 0.05 * n_len, 0) * min(0.28 * nf, 0.55)
                base = _blend(base, shadow, m, "multiply")
    # 鼻梁细窄高光
    hl_end = n_top + min(cfg["extend"], 1.15) * n_len
    for t in np.linspace(0.10, 0.90, 7):
        y = n_top + t * (hl_end - n_top)
        x = n_cx + (float(tip[0]) - n_cx) * t
        m = _soft_ellipse((h, w), x, y, 0.020 * fw, 0.16 * n_len, 0) * min(0.22 * nf * (1 + 0.5 * nd), 0.6)
        base = _blend(base, hl, m, "screen")
    # 鼻尖小高光
    m = _soft_ellipse((h, w), float(tip[0]), float(tip[1]) - 0.03 * n_len,
                      0.018 * fw, 0.045 * n_len, 0) * min(0.24 * nf * (1 + 0.5 * nd), 0.6)
    base = _blend(base, hl, m, "screen")
    return base


def _do_blush(base: np.ndarray, lm: np.ndarray, analysis: Dict[str, Any],
              palette: List[Dict[str, str]], strength: float = 1.0,
              st: Dict[str, float] = None) -> np.ndarray:
    """按脸型决定角度、位置与形状的腮红；策略命中时改为面中团状。"""
    st = st or {}
    br = st.get("blush_round", 0.0)
    h, w = base.shape[:2]
    oval = lm[OVAL_IDS]
    fw = float(oval[:, 0].max() - oval[:, 0].min())
    fh = float(oval[:, 1].max() - oval[:, 1].min())
    cx = float((oval[:, 0].max() + oval[:, 0].min()) / 2)
    eye_y = float(np.mean([lm[EYE_IMG_LEFT_IDS][:, 1].mean(), lm[EYE_IMG_RIGHT_IDS][:, 1].mean()]))
    nose_y = float(lm[1][1])
    face = analysis["face_shape"]["name"]
    cfg = dict(BLUSH_CFG.get(face, BLUSH_CFG["鹅蛋脸"]))
    color = _color(palette, "腮红", "#E8B9AE")

    # 中庭偏长 / 面中留白多：把斜向上扬腮红改成「面中团状横向」，缩短中庭、减少留白
    if br > 0.55:
        b = min(br, 1.4)
        cfg["angle"] = cfg["angle"] * max(0.10, 1.0 - 0.80 * b)
        cfg["dx"] = cfg["dx"] - 0.14 * b          # 向面中内侧收
        cfg["dy"] = cfg["dy"] - 0.030 * b        # 略上移靠近眼下，进一步缩短中庭
        cfg["rx"] = cfg["rx"] * (1.0 + 0.16 * b)
        cfg["ry"] = cfg["ry"] * (1.0 + 0.42 * b)  # 更圆润的团状
        cfg["alpha"] = cfg["alpha"] * (1.0 + 0.20 * b)

    # 基准位置：苹果肌（眼尾下方、鼻翼水平附近）
    base_y = eye_y + 0.52 * (nose_y - eye_y) + cfg["dy"] * fh
    base_dx = cfg["dx"] * 0.295 * fw
    for s in (-1, 1):
        bx = cx + s * base_dx
        # 左右镜像：圆脸斜向上扬、长脸横向平扫
        ang = s * cfg["angle"]
        m = _soft_ellipse((h, w), bx, base_y, cfg["rx"] * fw, cfg["ry"] * fw, ang)
        # 让中心达到目标浓度、边缘仍是柔和渐隐（不产生硬边）
        m = np.clip(m * 1.20, 0.0, 1.0)
        # 面中团状腮红用 normal 显色（soft 会把粉杏色在白底妆上冲淡），椭圆渐变仍保证无硬边
        mode = "normal" if br > 0.55 else "soft"
        base = _blend(base, color, m, mode,
                      min(cfg["alpha"] * 1.05 * strength * (0.55 + 0.45 * _tech(st, "blush_sat")), 0.55))
    return base


def _do_brows(base: np.ndarray, lm: np.ndarray, analysis: Dict[str, Any],
              palette: List[Dict[str, str]], makeup: Dict[str, Any] = None,
              strength: float = 1.0) -> np.ndarray:
    """按推荐的目标眉形重塑眉毛：淡化原生眉 → 生成目标轮廓 → 填色并加毛流感。"""
    if strength <= 0.01:
        return base  # 素颜档：完全保留原生眉毛
    h, w = base.shape[:2]
    oval = lm[OVAL_IDS]
    fw = float(oval[:, 0].max() - oval[:, 0].min())
    fh = float(oval[:, 1].max() - oval[:, 1].min())
    cx = float((oval[:, 0].max() + oval[:, 0].min()) / 2)
    brow = analysis["features"]["brow"]["name"]
    shape = ((makeup or {}).get("eye_brow") or {}).get("shape") or {
        "arch": 0.055, "peak_pos": 0.65, "tail_dy": -0.01, "thick": 0.082, "cover": 0.55,
    }
    arch = float(shape["arch"])
    peak_pos = float(shape["peak_pos"])
    tail_dy = float(shape["tail_dy"])
    thick = float(shape["thick"])
    cover = min(float(shape["cover"]), 0.55) * min(strength, 1.2)  # 浓淡联动，淡妆不过度擦除

    color = _color(palette, "眼线/眉色", "#9C7056")
    # 眉色为柔和的暖棕（比眼线浅），避免平涂成一条灰色硬条
    color = np.clip(color * 0.45 + np.array([0.060, 0.038, 0.026], dtype=np.float32), 0, 1)
    alpha = {"柔和自然眉": 0.66, "平眉/一字眉": 0.74, "弯月眉/柳叶眉": 0.72,
             "上挑眉/剑眉": 0.76, "下垂眉/八字眉": 0.74}.get(brow, 0.72)
    # 眉色浓淡随妆容原型：氛围妆浅柔、骨相/古典妆更清晰
    brow_depth = _tech((makeup or {}).get("strategy") or {}, "brow_depth")
    alpha *= (0.60 + 0.50 * brow_depth)

    # 先把原生眉毛区域做肤色修补，便于重塑形状（保留皮肤纹理，不生硬）
    bgr_u8 = np.clip(base * 255, 0, 255).astype(np.uint8)
    erase_mask = np.zeros((h, w), dtype=np.uint8)

    brows = []
    for u_ids, l_ids in ((BROW_IMG_LEFT_UPPER, BROW_IMG_LEFT_LOWER),
                         (BROW_IMG_RIGHT_UPPER, BROW_IMG_RIGHT_LOWER)):
        upper, lower = _brow_rails(lm[u_ids], lm[l_ids])
        poly = np.vstack([upper, lower[::-1]])
        m = _poly_mask((h, w), poly, blur=max(1.5, 0.005 * fw))
        erase_mask = np.maximum(erase_mask, (np.clip(m * 1.6, 0, 1) * 255).astype(np.uint8))
        brows.append((upper, lower))

    if cover > 0.05:
        skin = cv2.inpaint(bgr_u8, erase_mask, 4, cv2.INPAINT_TELEA)
        skin = skin.astype(np.float32) / 255.0
        a = (erase_mask.astype(np.float32) / 255.0) * cover
        base = base * (1.0 - a[..., None]) + skin * a[..., None]

    # 按目标眉形几何生成新的眉身上/下缘
    for upper, lower in brows:
        mid = (upper + lower) / 2.0
        # 以靠脸中线的一端为眉头(t=0)，外侧为眉尾(t=1)
        if abs(mid[0, 0] - cx) > abs(mid[-1, 0] - cx):
            mid = mid[::-1]
        head, tail = mid[0], mid[-1]
        blen = abs(float(tail[0] - head[0]))
        if blen < 4:
            continue
        n = 48
        t = np.linspace(0.0, 1.0, n, dtype=np.float32)
        xs = head[0] + (tail[0] - head[0]) * t
        # 基线：眉头到眉尾（眉尾按 tail_dy 抬高/压低）
        base_y = head[1] + (tail[1] - head[1]) * t + tail_dy * blen * (t ** 1.2)
        # 眉峰拱高：在 peak_pos 处达到最大，两端为 0
        bump = np.zeros_like(t)
        for i, ti in enumerate(t):
            if ti <= 0 or ti >= 1:
                continue
            if ti < peak_pos:
                bump[i] = math.sin(0.5 * math.pi * ti / max(peak_pos, 1e-6)) ** 1.6
            else:
                bump[i] = math.sin(0.5 * math.pi * (1.0 - ti) / max(1.0 - peak_pos, 1e-6)) ** 1.6
        center_y = base_y - arch * blen * bump
        # 粗细轮廓：眉头略窄、眉腰饱满、眉尾收细
        profile = (0.55 + 0.45 * np.maximum(np.sin(np.pi * t), 0.0) ** 0.7) * (1.0 - 0.45 * t ** 2.2)
        half = 0.5 * thick * blen * profile
        new_upper = np.column_stack([xs, center_y - half]).astype(np.float32)
        new_lower = np.column_stack([xs, center_y + half]).astype(np.float32)
        new_poly = np.vstack([new_upper, new_lower[::-1]])
        m = _poly_mask((h, w), new_poly, blur=max(3.0, 0.014 * fw))
        # 眉头淡入、眉尾收淡
        x_min, x_max = float(xs[0]), float(xs[-1])
        xx = np.linspace(0, 1, w, dtype=np.float32)
        tt = np.clip((xx - x_min) / max(x_max - x_min, 1.0), 0, 1)
        taper = np.clip(tt / 0.18, 0.30, 1.0) * np.clip((1.0 - tt) / 0.16, 0.20, 1.0)
        base = _blend(base, color, m * taper[None, :] * min(alpha * strength, 0.95), "normal")

        # 毛流感：沿眉形方向画细短斜线
        hairs = np.zeros((h, w), dtype=np.float32)
        step = max(1, int(round(n / 46)))
        for i in range(1, n - 1, step):
            px, py = float(new_upper[i, 0]), float(new_lower[i, 1])
            ang = 0.35 if head[0] < tail[0] else -0.35
            length = max(2.0, (0.55 + 0.28 * (0.5 + 0.5 * math.sin(i * 1.73))) * float(half[i]))
            cv2.line(hairs, (int(px), int(py)),
                     (int(px + ang * length), int(py - length)),
                     0.9, 1, cv2.LINE_AA)
        hairs = cv2.GaussianBlur(hairs, (3, 3), 0)
        base = _blend(base, color, hairs * m * 0.42, "normal")
    return base


def _do_eyes(base: np.ndarray, lm: np.ndarray, analysis: Dict[str, Any],
             palette: List[Dict[str, str]], strength: float = 1.0,
             st: Dict[str, float] = None) -> np.ndarray:
    """眼影渐层 + 上眼线 + 睫毛 + 卧蚕，严格贴合上下眼睑关键点。"""
    st = st or {}
    ee = st.get("eye_enlarge", 0.0)
    cluster = st.get("lash_cluster", 0.0)
    asal = st.get("aegyo", 0.0)
    h, w = base.shape[:2]
    oval = lm[OVAL_IDS]
    fw = float(oval[:, 0].max() - oval[:, 0].min())
    fh = float(oval[:, 1].max() - oval[:, 1].min())
    eye_type = analysis["features"]["eye"]["name"]
    sc = dict(SHADOW_CFG.get(eye_type, SHADOW_CFG["杏眼"]))
    lc = dict(LINER_CFG.get(eye_type, LINER_CFG["杏眼"]))
    # 淡颜小眼：加大眼影跨度与浓度、加粗眼线到「睁眼可见」
    if ee > 0.45:
        e = min(ee, 1.5)
        sc["lift"] *= (1.0 + 0.32 * e)
        sc["depth"] *= (1.0 + 0.28 * e)
        sc["outer"] *= (1.0 + 0.18 * e)
        lc["thick"] *= (1.0 + 0.42 * e)
        lc["ext"] *= (1.0 + 0.12 * e)
    base_shadow = _color(palette, "眼影打底", "#E5CFBA")
    deep_shadow = _color(palette, "眼影加深", "#C79B78")
    if "眼影主色" in [c.get("use", "") for c in palette]:
        deep_shadow = _color(palette, "眼影主色", "#C79B78")
    # 眼影浓度由「逐人妆容处方的 shadow_depth」连续控制：
    # 低值(氛围/清冷原型)保留色板浅粉杏原色，高值(洋娃娃/骨相原型)压成深暖棕烟熏，
    # 中间值线性过渡。打底色一律用 normal，soft 会把浅色冲成白。
    sd = _tech(st, "shadow_depth")
    light_shadow = np.clip(deep_shadow * 0.82 + np.array([0.012, 0.007, 0.005], dtype=np.float32), 0, 1)
    dark_shadow = np.clip(deep_shadow * 0.32 + np.array([0.055, 0.028, 0.018], dtype=np.float32), 0, 1)
    if sd <= 0.70:
        deep_shadow = light_shadow
        deep_scale = 1.15 + 0.55 * sd
        root_scale = 0.45 + 0.25 * sd
    else:
        k = min((sd - 0.70) / 0.80, 1.0)
        deep_shadow = light_shadow * (1.0 - k) + dark_shadow * k
        deep_scale = 1.50 + 0.85 * k
        root_scale = 0.60 + 0.35 * k
    shadow_mode = "normal"
    liner_color = _color(palette, "眼线/眉色", "#9C7056")
    liner_color = np.clip(liner_color * 0.14 + np.array([0.015, 0.010, 0.008], dtype=np.float32), 0, 1)
    hl = _color(palette, "底妆/提亮", "#F6EDE2")

    # 同侧眉毛下缘，作为眼影向上晕染的上限（避免画到眉毛上）
    brow_y_left = float(np.mean(lm[BROW_IMG_LEFT_LOWER][:, 1]))
    brow_y_right = float(np.mean(lm[BROW_IMG_RIGHT_LOWER][:, 1]))

    for u_ids, l_ids, side in ((EYE_LEFT_UPPER, EYE_LEFT_LOWER, -1),
                               (EYE_RIGHT_UPPER, EYE_RIGHT_LOWER, 1)):
        upper, lower = _eye_rails_exact(lm, u_ids, l_ids)
        ew = float(max(upper[-1, 0], lower[-1, 0]) - min(upper[0, 0], lower[0, 0]))
        eh = max(float(np.mean(lower[:, 1] - upper[:, 1])), 2.0)
        brow_floor = (brow_y_left if side < 0 else brow_y_right) + max(2.0, 0.06 * eh)
        n = len(upper)
        t = np.linspace(0.0, 1.0, n, dtype=np.float32)  # 0=内眼角侧, 1=外眼角侧（按 x 排序，需按侧别统一）

        # 按画面左右确定内外眼角方向：内侧靠脸中线
        cx_face = float((oval[:, 0].max() + oval[:, 0].min()) / 2)
        if abs(upper[0, 0] - cx_face) > abs(upper[-1, 0] - cx_face):
            upper = upper[::-1]
            lower = lower[::-1]
        # 重新计算：upper[0] = 内眼角, upper[-1] = 外眼角
        outer_dir = 1.0 if upper[-1, 0] > upper[0, 0] else -1.0

        # 1) 眼影渐层：向上晕染到眉骨下方的大面积眼窝，根部深、向上渐浅
        lift = sc["lift"] * eh * 2.1
        ext = sc["outer"] * ew
        # 中段高、两端低的弧度
        arc = np.maximum(np.sin(np.pi * t), 0.0) ** 0.55
        top_y = np.maximum(upper[:, 1] - lift * arc - 0.10 * eh, brow_floor)
        top_edge = np.column_stack([
            upper[:, 0] + outer_dir * ext * (t ** 1.4),
            top_y,
        ]).astype(np.float32)
        shadow_poly = np.vstack([upper, top_edge[::-1]])
        # 大半径羽化 + 两端渐隐，避免眼影变成边界笔直的矩形色块
        shadow_mask = _poly_mask((h, w), shadow_poly, blur=max(5.0, 0.032 * fw))
        xl = min(float(upper[0, 0]), float(upper[-1, 0]))
        xr = max(float(upper[0, 0]), float(upper[-1, 0]))
        feather_w = max(0.16 * (xr - xl), 1.0)
        xf = np.clip((np.arange(w, dtype=np.float32)[None, :] - xl) / feather_w, 0, 1) * \
             np.clip((xr - np.arange(w, dtype=np.float32)[None, :]) / feather_w, 0, 1)
        shadow_mask = shadow_mask * (xf ** 0.55)
        # 垂直渐层：靠近睫毛根部更深，靠近眉骨的上缘必须羽化到 0
        yy = np.arange(h, dtype=np.float32)[:, None]
        order = np.argsort(upper[:, 0])
        u_y = np.interp(np.arange(w, dtype=np.float32),
                        upper[order, 0], upper[order, 1])[None, :]
        # 用「实际」上缘（可能被眉毛下缘截断）而非理论 lift 计算渐层，
        # 否则被截断处仍有残余浓度，会露出一条笔直的色块边
        tp = np.argsort(top_edge[:, 0])
        top_line = np.interp(np.arange(w, dtype=np.float32),
                             top_edge[tp, 0], top_edge[tp, 1])[None, :]
        span = np.maximum(u_y - top_line, 1.0)
        dist = np.clip((u_y - yy) / span, 0.0, 1.0)
        grad = np.exp(-2.1 * dist) * np.clip(1.0 - dist, 0.0, 1.0) ** 0.60
        # 外眼角略加深，内眼角略留白
        x_norm = np.clip((np.arange(w, dtype=np.float32)[None, :] - upper[0, 0]) /
                         max(abs(upper[-1, 0] - upper[0, 0]), 1.0), 0, 1)
        outer_boost = (0.75 + 0.45 * (x_norm if outer_dir > 0 else 1.0 - x_norm))
        ef = (1.55 + 0.70 * ee) * strength
        base = _blend(base, base_shadow,
                      shadow_mask * grad * sc["depth"] * (1.45 + 0.20 * min(ee, 1.5)) * ef, shadow_mode)
        # 深色眼影只用来收眼尾与眼窝折角，保留渐变羽化
        base = _blend(base, deep_shadow,
                      shadow_mask * (grad ** 1.15) * sc["depth"] * outer_boost * deep_scale * ef, "normal")
        # 睫毛根部加深带：贴近上眼睑的一条深色带，放大双眼、增加深邃感
        root_band = np.exp(-5.0 * dist) * shadow_mask
        base = _blend(base, deep_shadow, root_band * min(root_scale * strength, 0.98), "normal")
        if sc["shimmer"] > 0:
            # 眼窝中段浅珠光提亮
            cx_e = float(upper[len(upper) // 2, 0])
            cy_e = float(upper[len(upper) // 2, 1]) - 0.55 * lift
            m = _soft_ellipse((h, w), cx_e, cy_e, 0.30 * ew, 0.42 * lift, 0) * shadow_mask * sc["shimmer"]
            base = _blend(base, hl, m, "screen")

        # 2) 上眼线：沿睫毛根部，由细渐粗，眼尾顺势延长并微挑
        thick = lc["thick"] * eh * 1.85 * (0.55 + 0.55 * _tech(st, "liner_weight"))
        width = np.linspace(0.25, 1.0, n, dtype=np.float32) ** 1.4
        liner_top = np.column_stack([
            upper[:, 0],
            upper[:, 1] - thick * width,
        ]).astype(np.float32)
        liner_poly = np.vstack([upper, liner_top[::-1]])
        liner_mask = _poly_mask((h, w), liner_poly, blur=max(0.8, 0.003 * fw))
        # 眼尾延长线
        ex, ey = float(upper[-1, 0]), float(upper[-1, 1])
        ext_len = lc["ext"] * ew
        tip = np.array([ex + outer_dir * ext_len, ey - lc["lift"] * ew], dtype=np.float32)
        tail_poly = np.array([
            [ex, ey - 0.8 * thick],
            [tip[0], tip[1] - 0.25 * thick],
            [tip[0] + outer_dir * 0.06 * ext_len, tip[1] + 0.35 * thick],
            [ex, ey + 0.20 * thick],
        ], dtype=np.float32)
        liner_mask = np.maximum(liner_mask,
                                _poly_mask((h, w), tail_poly, blur=max(1.0, 0.004 * fw)))
        base = _blend(base, liner_color, liner_mask * min(0.94 * strength, 0.98), "normal")

        # 3) 睫毛：沿眼睑弧长重采样，生成足够密度的簇状上睫毛 + 分明下睫毛
        lashes = np.zeros((h, w), dtype=np.float32)
        n_lash = max(14, min(48, int(ew / max(2.0, 0.055 * fw)) * (1.0 + 0.55 * cluster)))
        roots = _resample_polyline(upper, int(n_lash))
        line_w = 1  # 靠密度与长度取胜，粗线会糊成一片深色带
        for i, p in enumerate(roots):
            tt = i / max(len(roots) - 1, 1)
            # 确定性伪随机：长度与倾角逐根变化，避免整齐如刷子
            wob = math.sin(i * 2.399 + 0.7) * 0.5 + math.sin(i * 0.817) * 0.5
            length = max(2.4, (0.30 + 0.26 * tt) * eh * (1.0 + 0.40 * cluster) * (0.82 + 0.36 * (wob + 1) / 2))
            # 簇状：每 3 根一簇出 1 根特别长，模拟仙子毛/假睫毛
            if cluster > 0.7 and i % 3 == 0:
                length *= 1.40
            spread = outer_dir * (0.24 + 0.22 * (0.5 + 0.5 * math.sin(i * 1.37))) * length
            cv2.line(lashes,
                     (int(p[0]), int(p[1])),
                     (int(p[0] + spread), int(p[1] - length)),
                     max(0.55, 0.85 + 0.25 * wob), line_w, cv2.LINE_AA)
        if cluster > 0.6:
            lr = _resample_polyline(lower, max(10, int(n_lash * 0.70)))
            for i, p in enumerate(lr):
                tt = i / max(len(lr) - 1, 1)
                if math.sin(i * 1.91) < -0.55:
                    continue  # 下睫毛留出稀疏空隙，更接近真人
                length = max(1.6, (0.16 + 0.10 * tt) * eh * (0.70 + 0.40 * cluster) *
                             (0.80 + 0.35 * (0.5 + 0.5 * math.sin(i * 2.71))))
                cv2.line(lashes,
                         (int(p[0]), int(p[1])),
                         (int(p[0] + outer_dir * (0.12 + 0.12 * math.sin(i * 0.93)) * length), int(p[1] + length)),
                         0.8, 1, cv2.LINE_AA)
        lashes = cv2.GaussianBlur(lashes, (3, 3), 0)
        base = _blend(base, liner_color,
                      lashes * min((1.10 + 0.35 * cluster) * strength, 1.0), "normal")

        # 4) 卧蚕 / 下眼睑：提亮主体 + 细柔下缘阴影勾勒（小眼按策略重点画）
        aegyo = min(0.9, 0.28 + 0.34 * asal)
        aegyo_y = lower + max(1.0, 0.26 * eh * (1.0 + 0.45 * asal))
        aegyo_poly = np.vstack([lower, aegyo_y[::-1]])
        aegyo_mask = _poly_mask((h, w), aegyo_poly, blur=max(4.0, 0.020 * fw))
        # 卧蚕下缘羽化，避免出现一条生硬的白亮条
        aegyo_mask *= np.clip(1.0 - np.clip((yy - np.interp(np.arange(w, dtype=np.float32),
                        lower[np.argsort(lower[:, 0]), 0], lower[np.argsort(lower[:, 0]), 1])[None, :]) /
                        max(0.55 * (aegyo_y[:, 1].mean() - lower[:, 1].mean()), 1.0), 0, 1) ** 0.6, 0, 1)
        base = _blend(base, hl, aegyo_mask * min(aegyo * strength, 0.9), "screen")
        crease_y = lower + max(2.0, 0.48 * eh)
        band = max(0.9, 0.055 * eh)
        crease_poly = np.vstack([crease_y - band, (crease_y + band)[::-1]])
        base = _blend(base, deep_shadow,
                      _poly_mask((h, w), crease_poly, blur=max(1.5, 0.005 * fw)) *
                      min((0.26 + 0.16 * asal) * strength, 0.6), "soft")
        # 下眼尾淡影（平衡眼妆）
        tail_x = float(lower[-1, 0])
        tail_y = float(lower[-1, 1]) + 0.10 * eh
        m = _soft_ellipse((h, w), tail_x - outer_dir * 0.12 * ew, tail_y,
                          0.22 * ew, 0.22 * eh, 0) * 0.12
        base = _blend(base, deep_shadow, m, "soft")
    return base


def _do_lips(base: np.ndarray, lm: np.ndarray, analysis: Dict[str, Any],
             palette: List[Dict[str, str]], strength: float = 1.0,
             st: Dict[str, float] = None) -> np.ndarray:
    """唇妆：按唇形微调范围，保留唇纹与唇部立体感，下唇点高光。"""
    st = st or {}
    lg = st.get("lip_gloss", 0.0)
    h, w = base.shape[:2]
    oval = lm[OVAL_IDS]
    fw = float(oval[:, 0].max() - oval[:, 0].min())
    mouth = analysis["features"]["mouth"]["name"]
    cfg = LIP_CFG.get(mouth, LIP_CFG["标准唇形"])
    color = _color(palette, "唇色", "#C98B82")
    hl = _color(palette, "底妆/提亮", "#F6EDE2")

    outer = lm[LIPS_OUTER_IDS].astype(np.float32)
    center = outer.mean(axis=0)
    seam_y = float((lm[13][1] + lm[14][1]) / 2)
    low_y = float(outer[:, 1].max())
    scaled = center + (outer - center) * cfg["expand"]
    mask = _poly_mask((h, w), scaled, blur=max(2.5, 0.014 * fw))

    # 咬唇：向唇中央收缩，边缘淡化
    if cfg["inner"] > 0:
        inner = lm[LIPS_INNER_IDS].astype(np.float32)
        inner_scaled = center + (inner - center) * 1.08
        inner_mask = _poly_mask((h, w), inner_scaled, blur=max(4.0, 0.018 * fw))
        mask = mask * (1.0 - cfg["inner"]) + inner_mask * cfg["inner"]

    # 与原生唇色适度融合，避免口红像贴纸一样突兀
    core = mask > 0.65
    if core.any():
        orig_lip = base[core].mean(axis=0)
        color = np.clip(color * 0.85 + orig_lip * 0.15, 0.0, 1.0)

    # 记录唇部高频纹理（唇纹、唇珠明暗），上色后叠回避免变成纯色块
    luma = 0.299 * base[..., 0] + 0.587 * base[..., 1] + 0.114 * base[..., 2]
    detail = luma - cv2.GaussianBlur(luma, (0, 0), max(2.0, 0.010 * fw))
    base = _blend(base, color, mask, "soft",
                  min(cfg["alpha"] * 1.55 * strength * (1.0 + 0.15 * lg) *
                      (0.55 + 0.55 * _tech(st, "lip_sat")), 0.92))
    base = np.clip(base + detail[..., None] * mask[..., None] * 0.55, 0.0, 1.0)

    # 下唇中央柔光（镜面/水光感）；淡颜按策略加强，避免哑光显干
    gloss = cfg["gloss"] + 0.16 + 0.18 * lg
    if gloss > 0:
        gx = float(center[0])
        gy = seam_y + 0.55 * (low_y - seam_y)
        g = _soft_ellipse((h, w), gx, gy, 0.046 * fw, 0.017 * fw, 0) * mask * min(gloss * strength, 0.6)
        base = _blend(base, hl, g, "screen")
    return base


def _do_moles(base: np.ndarray, lm: np.ndarray, makeup: Dict[str, Any]) -> np.ndarray:
    """按分析结果点缀氛围感美痣（泪痣 / 唇角痣 / 眉下痣），小而柔和、带自然高光。"""
    items = (makeup.get("moles") or {}).get("items") or []
    if not items:
        return base
    h, w = base.shape[:2]
    oval = lm[OVAL_IDS]
    fw = float(oval[:, 0].max() - oval[:, 0].min())
    fh = float(oval[:, 1].max() - oval[:, 1].min())
    mole_color = np.array([0.22, 0.15, 0.12], dtype=np.float32)  # 暖棕黑，避免死黑点
    r = max(1.6, 0.0075 * fw)

    for item in items:
        side = -1.0 if item.get("side") == "left" else 1.0  # 画面左 / 右
        kind = item.get("type")
        if kind == "tear":
            eye_pts = lm[EYE_IMG_LEFT_IDS if side < 0 else EYE_IMG_RIGHT_IDS]
            eh = max(float(eye_pts[:, 1].max() - eye_pts[:, 1].min()), 1.0)
            ew = float(eye_pts[:, 0].max() - eye_pts[:, 0].min())
            outer = int(eye_pts[:, 0].argmin() if side < 0 else eye_pts[:, 0].argmax())
            mx = float(eye_pts[outer, 0]) + side * 0.05 * ew
            my = float(eye_pts[outer, 1]) + 0.82 * eh
            rad = r
        elif kind == "lip":
            lips = lm[LIPS_OUTER_IDS]
            corner = int(lips[:, 0].argmin() if side < 0 else lips[:, 0].argmax())
            mw = float(lips[:, 0].max() - lips[:, 0].min())
            mh = float(lips[:, 1].max() - lips[:, 1].min())
            mx = float(lips[corner, 0]) + side * 0.06 * mw
            my = float(lips[corner, 1]) - 0.18 * mh
            rad = r * 0.85
        elif kind == "brow":
            u = lm[BROW_IMG_LEFT_UPPER if side < 0 else BROW_IMG_RIGHT_UPPER]
            l = lm[BROW_IMG_LEFT_LOWER if side < 0 else BROW_IMG_RIGHT_LOWER]
            tail = int(u[:, 0].argmin() if side < 0 else u[:, 0].argmax())
            mx = float(u[tail, 0])
            my = float((u[tail, 1] + l[tail, 1]) / 2) + 0.24 * fh
            rad = r * 0.90
        else:
            continue
        m = _soft_ellipse((h, w), mx, my, rad, rad * 0.92, 0)
        base = _blend(base, mole_color, m, "normal", 0.66)
        shine = _soft_ellipse((h, w), mx - rad * 0.25, my - rad * 0.25,
                              rad * 0.35, rad * 0.35, 0) * 0.16
        base = _blend(base, np.array([0.85, 0.80, 0.78], dtype=np.float32), shine, "screen")
    return base


def render_makeup(bgr: np.ndarray, lm: np.ndarray,
                  analysis: Dict[str, Any], makeup: Dict[str, Any],
                  strength: float = 1.0) -> str:
    """主入口：返回上妆效果图的 data URL。strength 控制妆效浓淡(0~1.2)。"""
    strength = float(max(0.0, min(strength, 1.2)))
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    palette = makeup["palette"]
    st = _strategy_of(makeup)

    rgb = _do_base_and_contour(rgb, lm, analysis, palette, strength, st)
    rgb = _do_nose(rgb, lm, analysis, palette, strength, st)
    rgb = _do_blush(rgb, lm, analysis, palette, strength, st)
    rgb = _do_brows(rgb, lm, analysis, palette, makeup, strength)
    rgb = _do_eyes(rgb, lm, analysis, palette, strength, st)
    rgb = _do_lips(rgb, lm, analysis, palette, strength, st)
    if strength > 0.05:
        rgb = _do_moles(rgb, lm, makeup)
    return _to_data_url(rgb)
```

### 5. `templates/index.html`

> 页面结构：进入画面、上传、上妆对比、风格切换、报告

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>妆研 Face Studio · 素颜面部分析与妆容推荐</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style.css') }}">
  <script>
    /* 进入画面：本次会话已看过则直接进主界面，避免首屏闪烁 */
    try {
      if (sessionStorage.getItem("fs_entered") !== "1") document.documentElement.className += " splash-active";
      else document.documentElement.className += " no-splash";
    } catch (e) { document.documentElement.className += " splash-active"; }
  </script>
</head>
<body>
  <!-- 进入画面：点「进入 Studio」后淡出，软件功能不变 -->
  <div id="splash" class="splash">
    <div class="sp-glow sp-glow-a"></div>
    <div class="sp-glow sp-glow-b"></div>
    <div class="sp-glow sp-glow-c"></div>
    <div class="sp-inner">
      <div class="sp-top">
        <div class="sp-brand">
          <span class="sp-mark">妆</span>
          <span class="sp-brand-text">妆研 <b>Face Studio</b></span>
        </div>
        <span class="sp-badge"><span class="sp-badge-dot"></span>本机运行 · 照片不上传云端</span>
      </div>

      <div class="sp-main">
        <div class="sp-copy">
          <div class="sp-eyebrow"><span></span>AI 面部分析 × 虚拟试妆</div>
          <h2 class="sp-title">看见<em>更适合你</em>的妆</h2>
          <p class="sp-desc">一张素颜照，478 个关键点读懂你的脸型与五官；从 12 套妆容原型中匹配专属方案，并直接画在照片上，看见真实的上妆变化。</p>
          <div class="sp-feats">
            <div class="sp-feat"><span class="sp-feat-ico">◈</span><div><strong>478 关键点</strong><small>客观五官画像</small></div></div>
            <div class="sp-feat"><span class="sp-feat-ico">◉</span><div><strong>12 套原型</strong><small>逐人匹配不撞妆</small></div></div>
            <div class="sp-feat"><span class="sp-feat-ico">✧</span><div><strong>真实上妆</strong><small>素颜 / 妆后对比</small></div></div>
          </div>
          <button type="button" class="sp-enter" id="splashEnter">
            进入 Studio
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h13M13 6l6 6-6 6"/></svg>
          </button>
          <div class="sp-hint">按 Enter 也可进入 · 无需注册，照片只留在本机</div>
        </div>

        <div class="sp-art">
          <svg class="sp-face" viewBox="0 0 420 480" fill="none" aria-hidden="true">
            <defs>
              <linearGradient id="spLine" x1="60" y1="40" x2="360" y2="440" gradientUnits="userSpaceOnUse">
                <stop stop-color="#e9a6b8"/><stop offset="1" stop-color="#a9bfe0"/>
              </linearGradient>
              <radialGradient id="spBlush"><stop stop-color="#f4a9a4" stop-opacity=".85"/><stop offset="1" stop-color="#f4a9a4" stop-opacity="0"/></radialGradient>
              <radialGradient id="spEye"><stop stop-color="#e7bb9c" stop-opacity=".8"/><stop offset="1" stop-color="#e7bb9c" stop-opacity="0"/></radialGradient>
            </defs>
            <ellipse cx="155" cy="255" rx="52" ry="34" fill="url(#spBlush)"/>
            <ellipse cx="265" cy="255" rx="52" ry="34" fill="url(#spBlush)"/>
            <ellipse cx="155" cy="190" rx="42" ry="22" fill="url(#spEye)"/>
            <ellipse cx="265" cy="190" rx="42" ry="22" fill="url(#spEye)"/>
            <ellipse cx="210" cy="322" rx="30" ry="16" fill="#d88483" opacity=".28"/>
            <g class="sp-lines" stroke="url(#spLine)" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
              <path class="sp-draw" d="M210 62c68 0 118 46 124 126 6 78-34 168-124 212-90-44-130-134-124-212C92 108 142 62 210 62Z"/>
              <path class="sp-draw" d="M126 168c16-12 36-14 54-6M240 162c18-8 38-6 54 6"/>
              <path class="sp-draw" d="M124 196c16-16 38-16 56 0-16 14-38 14-56 0ZM240 196c18-16 40-16 56 0-18 14-40 14-56 0Z"/>
              <path class="sp-draw" d="M210 200v78c0 10-8 16-16 20"/>
              <path class="sp-draw" d="M180 318c18-10 42-10 60 0-16 18-44 18-60 0Z"/>
              <path class="sp-draw" d="M92 236c8 66 44 124 118 164M328 236c-8 66-44 124-118 164" opacity=".45"/>
            </g>
            <g class="sp-points" fill="#d9637d">
              <circle cx="210" cy="62" r="3.4"/><circle cx="92" cy="188" r="3.4"/><circle cx="334" cy="188" r="3.4"/>
              <circle cx="210" cy="400" r="3.4"/><circle cx="152" cy="196" r="3"/><circle cx="268" cy="196" r="3"/>
              <circle cx="180" cy="162" r="2.6"/><circle cx="240" cy="162" r="2.6"/>
              <circle cx="210" cy="278" r="3"/><circle cx="180" cy="318" r="2.6"/><circle cx="240" cy="318" r="2.6"/>
              <circle cx="155" cy="255" r="2.4" opacity=".65"/><circle cx="265" cy="255" r="2.4" opacity=".65"/>
            </g>
            <g stroke="#c9a6c4" stroke-width=".8" opacity=".4">
              <path d="M92 188h242M210 62v338M152 196l56 82 56-82"/>
            </g>
          </svg>
          <div class="sp-swatch-row">
            <span style="background:#FCF2EC"></span><span style="background:#F1D8CC"></span>
            <span style="background:#F3AFA9"></span><span style="background:#D88483"></span>
            <span style="background:#A83332"></span><span style="background:#9C4566"></span>
            <span class="sp-swatch-label">12 套色板 · 随脸切换</span>
          </div>
          <div class="sp-float sp-float-a"><span class="sp-float-dot"></span>韩系奶油甜颜妆<small>匹配距 0.0015</small></div>
          <div class="sp-float sp-float-b">478 点<small>面部关键点已定位</small></div>
        </div>
      </div>

      <div class="sp-foot">妆研 Face Studio · 基于 MediaPipe FaceLandmarker 478 点几何分析</div>
    </div>
  </div>

  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <div class="brand-mark">妆</div>
        <div>
          <h1>妆研 <span>Face Studio</span></h1>
          <p>素颜面部特征分析 · 专属妆容方案推荐</p>
        </div>
      </div>
      <div class="privacy-pill">
        <span class="dot"></span> 照片仅在本机分析，不上传云端
      </div>
    </div>
  </header>

  <main class="container">
    <aside class="left-col">
      <section class="card upload-card">
        <div class="card-head">
          <h2>上传素颜照片</h2>
          <span class="hint">正面 · 光线均匀 · 无遮挡</span>
        </div>

        <div class="browser-tip">
          若「选择照片」点击无反应，请
          <a href="http://127.0.0.1:5000" target="_blank" rel="noopener">在独立浏览器窗口打开</a>
          （预览面板可能限制文件选择）。
        </div>

        <div id="dropzone" class="dropzone" tabindex="0" role="button" aria-label="上传照片">
          <input id="fileInput" class="hidden-input" type="file" accept="image/jpeg,image/png,image/webp,image/bmp">
          <input id="cameraInput" class="hidden-input" type="file" accept="image/*" capture="user">
          <div class="dz-icon">
            <svg viewBox="0 0 48 48" width="46" height="46" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <rect x="6" y="10" width="36" height="28" rx="5"/>
              <circle cx="17" cy="20" r="3.5"/>
              <path d="M8 34l10-9 7 6 6-5 9 8"/>
            </svg>
          </div>
          <p class="dz-title">点击选择 / 拖拽照片到这里</p>
          <p class="dz-sub">也可以 Ctrl + V 粘贴图片 · JPG / PNG / WEBP</p>
          <div class="dz-actions">
            <button type="button" class="btn btn-primary" id="btnPick">选择照片</button>
            <button type="button" class="btn btn-outline" id="btnPaste">粘贴图片</button>
            <button type="button" class="btn btn-outline" id="btnCamera">拍照上传</button>
          </div>
        </div>
        <div id="errorBox" class="error-box" hidden></div>
        <div id="loading" class="loading" hidden>
          <div class="spinner"></div>
          <div>
            <strong>正在分析面部特征…</strong>
            <p>提取 478 个面部关键点并计算五官比例</p>
          </div>
        </div>
      </section>

      <section class="card preview-card" id="previewCard" hidden>
        <div class="card-head">
          <h2>特征点标注图</h2>
          <a id="downloadAnnotated" class="link-btn" download="face-landmarks.jpg">下载图片</a>
        </div>
        <img id="annotatedImg" alt="面部关键点标注结果">
        <p class="caption">蓝线为轮廓与五官定位，绿色虚线为三庭分界，橙点为鼻部关键点</p>
      </section>

      <section class="card tips-card">
        <h3>怎样测得更准？</h3>
        <ul>
          <li>尽量使用<strong>正脸、平视镜头</strong>的素颜或淡妆照片</li>
          <li>光线均匀正面打光，避免侧光、逆光和浓重阴影</li>
          <li>摘掉口罩、墨镜、刘海遮挡，露出眉毛与发际线</li>
          <li>关闭美颜滤镜和大眼/瘦脸特效</li>
        </ul>
        <p class="disclaimer">说明：本工具基于面部几何比例规则分析，鼻梁高度、肿眼泡、肤色冷暖等维度无法仅凭正面 2D 照片精确判定，结果仅供化妆参考。</p>
      </section>
    </aside>

    <section class="right-col" id="report" hidden>
      <div class="summary-banner" id="summaryBanner"></div>

      <section class="card tryon-card" id="tryonCard" hidden>
        <div class="card-head">
          <h2>专属妆容 · 上妆效果图</h2>
          <a id="downloadMakeup" class="link-btn" download="上妆效果图.jpg">下载上妆照</a>
        </div>
        <div class="compare" id="compareBox">
          <img id="beforeImg" class="compare-img" alt="素颜原图">
          <div class="compare-overlay" id="compareOverlay">
            <img id="afterImg" class="compare-img" alt="上妆效果图">
          </div>
          <div class="compare-line" id="compareLine"><span class="compare-handle"></span></div>
          <span class="compare-tag tag-before">素颜</span>
          <span class="compare-tag tag-after">上妆后</span>
          <input id="compareRange" class="compare-range" type="range" min="0" max="100" value="50" aria-label="拖动对比上妆前后">
        </div>
        <p class="caption">按你的 478 个面部关键点精准定位，叠加推荐妆容；左右拖动下方滑块对比素颜与上妆效果。</p>
        <div class="strength-row">
          <span class="strength-label">妆效浓淡</span>
          <input id="strengthRange" type="range" min="0" max="120" value="110" aria-label="调节妆效浓淡">
          <span class="strength-value" id="strengthValue">精致妆</span>
        </div>
        <div class="eye-brow-note" id="eyeBrowNote" hidden></div>
        <div class="mole-note" id="moleNote" hidden></div>
      </section>

      <section class="card switch-card" id="switchCard" hidden>
        <div class="card-head">
          <h2>再出一版不同风格</h2>
          <span class="tag tag-soft" id="switchCount"></span>
        </div>
        <p class="switch-note" id="switchNote"></p>
        <div class="style-grid" id="styleGrid"></div>
        <p class="caption">同一张脸切换妆容配方：客观五官测量与必要修饰不变，只换配色、浓淡、眉眼线条与上妆手法。</p>
      </section>

      <section class="card profile-card" id="profileCard" hidden>
        <div class="card-head"><h2>你的五官画像与定制妆容逻辑</h2><span class="tag tag-soft" id="profileTag"></span></div>
        <p class="profile-note" id="profileNote"></p>
        <div class="profile-decision" id="profileDecision" hidden>
          <div class="pd-arch"><span class="pd-label">匹配到的妆容原型</span><strong id="profileArch"></strong></div>
          <p class="pd-why" id="profileWhy"></p>
          <div class="pd-focus"><span class="pd-label">本张脸的妆容重心</span><span id="profileFocus"></span></div>
          <div class="pd-ranking"><span class="pd-label">原型库比对</span><span id="profileRanking"></span></div>
        </div>
        <div class="profile-traits" id="profileTraits"></div>
      </section>

      <section class="card">
        <div class="card-head"><h2>为你匹配的妆容风格</h2><span class="tag tag-soft" id="difficultyTag"></span></div>
        <div class="style-hero">
          <h3 id="styleName"></h3>
          <p id="styleTagline" class="muted"></p>
          <div class="chips" id="styleKeywords"></div>
          <p class="occasion">适合场合：<strong id="styleOccasion"></strong></p>
        </div>
        <div class="subhead">推荐色板 <span id="paletteName" class="muted"></span></div>
        <div class="palette" id="palette"></div>
      </section>

      <section class="card">
        <div class="card-head"><h2>面部特征识别</h2><span class="hint">共 5 个维度</span></div>
        <div class="feature-grid" id="featureGrid"></div>
      </section>

      <section class="card">
        <div class="card-head"><h2>三庭五眼与五官位置</h2></div>
        <div class="prop-row">
          <div class="prop-label">三庭比例（上 / 中 / 下）</div>
          <div class="three-bar" id="threeBar"></div>
          <p id="threeEval" class="prop-eval"></p>
        </div>
        <div class="prop-stats" id="propStats"></div>
        <div class="proportion-tips" id="proportionTips"></div>
      </section>

      <section class="card">
        <div class="card-head"><h2>分步妆容方案</h2><span class="hint">按顺序上妆</span></div>
        <div class="steps" id="steps"></div>
      </section>

      <section class="card avoid-card">
        <div class="card-head"><h2>避雷清单</h2></div>
        <ul id="avoidList"></ul>
      </section>

      <section class="card quality-card" id="qualityCard" hidden>
        <div class="card-head"><h2>分析质量提示</h2></div>
        <ul id="warningList"></ul>
      </section>

      <div class="report-actions">
        <button type="button" class="btn btn-outline" id="btnExport">下载完整报告 (JSON)</button>
        <button type="button" class="btn btn-outline" id="btnPrint">打印 / 存为 PDF</button>
        <button type="button" class="btn btn-primary" id="btnReset">重新上传</button>
      </div>
    </section>
  </main>

  <footer class="footer">妆研 Face Studio · 基于 MediaPipe FaceLandmarker 478 点几何分析　·　<a href="#" id="splashReplay">重播进入画面</a></footer>
  <script src="{{ url_for('static', filename='app.js') }}"></script>
</body>
</html>
```

### 6. `static/app.js`

> 前端交互：上传、渲染报告、浓淡滑块、风格切换、进入画面

```javascript
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const dropzone = $("dropzone");
  const fileInput = $("fileInput");
  const cameraInput = $("cameraInput");
  const errorBox = $("errorBox");
  const loading = $("loading");
  const strengthRange = $("strengthRange");
  let strengthTimer = null;

  const report = $("report");
  const previewCard = $("previewCard");
  const tryonCard = $("tryonCard");
  const compareRange = $("compareRange");
  const compareOverlay = $("compareOverlay");
  const compareLine = $("compareLine");

  let currentData = null;
  let lastDataUrl = null;
  let currentStrength = 1.1;
  let styleBusy = false;

  function syncCompare() {
    const v = Number(compareRange.value);
    compareOverlay.style.clipPath = "inset(0 0 0 " + v + "%)";
    compareLine.style.left = v + "%";
  }
  compareRange.addEventListener("input", syncCompare);

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
  }
  function showError(msg) { errorBox.textContent = msg; errorBox.hidden = false; }
  function clearError() { errorBox.hidden = true; errorBox.textContent = ""; }
  function setLoading(on) { loading.hidden = !on; }

  function fileToDataUrl(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(new Error("读取图片失败"));
      reader.readAsDataURL(file);
    });
  }

  async function sendDataUrl(dataUrl) {
    currentStrength = 1.1;
    setLoading(true);
    report.hidden = true;
    previewCard.hidden = true;
    tryonCard.hidden = true;
    try {
      const resp = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image: dataUrl, strength: currentStrength })
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        showError(data.error || "分析失败，请换一张照片重试。");
        return;
      }
      currentData = data;
      lastDataUrl = dataUrl;
      render(data);
    } catch (err) {
      showError("无法连接到分析服务，请确认后端已启动（python app.py）。错误信息：" + err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleImageFile(file) {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      showError("请选择图片文件（JPG / PNG / WEBP / BMP）。");
      return;
    }
    if (file.size > 18 * 1024 * 1024) {
      showError("图片超过 18MB，请压缩后再上传。");
      return;
    }
    clearError();
    try {
      const dataUrl = await fileToDataUrl(file);
      await sendDataUrl(dataUrl);
    } catch (e) {
      showError(e.message || "读取图片失败");
    }
  }

  async function pasteFromClipboard() {
    clearError();
    if (!navigator.clipboard || !navigator.clipboard.read) {
      showError("当前环境不支持一键读取剪贴板，请按 Ctrl + V 粘贴，或点「选择照片」上传。");
      return;
    }
    try {
      const items = await navigator.clipboard.read();
      for (const item of items) {
        const type = item.types.find((t) => t.startsWith("image/"));
        if (type) {
          const blob = await item.getType(type);
          await handleImageFile(blob);
          return;
        }
      }
      showError("剪贴板里没有图片。请先复制一张照片，再点此按钮，或按 Ctrl + V 粘贴。");
    } catch (err) {
      showError("无法读取剪贴板（可能是权限限制）。请按 Ctrl + V 粘贴，或在独立浏览器打开后点「选择照片」。");
    }
  }

  function render(data, keepView) {
    const makeup = data.makeup;
    const style = makeup.style;
    renderStyles(data);

    $("summaryBanner").textContent = makeup.summary;
    $("styleName").textContent = style.name;
    $("styleTagline").textContent = style.tagline;
    $("styleOccasion").textContent = style.occasion;
    $("difficultyTag").textContent = "上手难度 · " + style.difficulty;
    $("styleKeywords").innerHTML = style.keywords.map((k) => '<span class="chip">' + esc(k) + "</span>").join("");
    $("paletteName").textContent = "（" + esc(style.palette_name) + "，点击色块可复制色值）";

    $("palette").innerHTML = makeup.palette.map((c) =>
      '<div class="swatch" data-hex="' + esc(c.hex) + '" title="点击复制 ' + esc(c.hex) + '">' +
        '<div class="swatch-color" style="background:' + esc(c.hex) + '"></div>' +
        '<div class="swatch-info">' +
          '<div class="swatch-name">' + esc(c.name) + "</div>" +
          '<div class="swatch-use">' + esc(c.use) + "</div>" +
          '<div class="swatch-hex">' + esc(c.hex) + "</div>" +
        "</div></div>"
    ).join("");

    // 客观五官画像与定制妆容逻辑：把「分析了什么、为什么这么化」直接展示给用户
    const pf = makeup.face_profile;
    if (pf && pf.traits && pf.traits.length) {
      $("profileTag").textContent = pf.archetype_name ? "原型库逐一比对命中" : "五官客观测量";
      $("profileNote").textContent = pf.note;
      $("profileTraits").innerHTML = pf.traits.map((t) =>
        '<div class="profile-trait">' +
          '<span class="pt-name">' + esc(t.name) + '</span>' +
          '<span class="pt-finding">' + esc(t.finding) + '</span>' +
          '<div class="pt-row"><span class="pt-label">影响</span>' + esc(t.impact) + '</div>' +
          '<div class="pt-row"><span class="pt-label">对策</span>' + esc(t.fix) + '</div>' +
        '</div>'
      ).join("");
      const dec = $("profileDecision");
      if (pf.archetype_name) {
        $("profileArch").textContent = pf.archetype_name;
        $("profileWhy").textContent = pf.why || "";
        $("profileFocus").textContent = (pf.focus || []).join("  ›  ");
        $("profileRanking").textContent = (pf.ranking || []).slice(0, 3).map((r, i) =>
          (i === 0 ? "✓ " : "· ") + r.name + "（匹配距 " + r.distance + "）").join("   ");
        dec.hidden = false;
      } else {
        dec.hidden = true;
      }
      $("profileCard").hidden = false;
    } else {
      $("profileCard").hidden = true;
    }

    const dims = [
      ["脸型", data.face_shape],
      ["眼型", data.features.eye],
      ["鼻型", data.features.nose],
      ["嘴型", data.features.mouth],
      ["眉形", data.features.brow],
    ];
    $("featureGrid").innerHTML = dims.map(([kind, f]) => {
      const pct = Math.round((f.confidence || 0) * 100);
      const tags = (f.tags || []).map((t) => '<span class="ftag">' + esc(t) + "</span>").join("");
      return '<div class="feature-card">' +
        '<div class="feature-kind">' + esc(kind) + "</div>" +
        '<div class="feature-name">' + esc(f.name) + "</div>" +
        '<div class="conf-row"><div class="conf-bar"><div class="conf-fill" style="width:' + pct + '%"></div></div>' +
          '<span class="conf-num">判定置信度 ' + pct + "%</span></div>" +
        '<p class="feature-evidence">' + esc(f.evidence) + "</p>" +
        (tags ? '<div class="feature-tags">' + tags + "</div>" : "") +
      "</div>";
    }).join("");

    const p = data.proportions;
    const thirds = p.three_courts_pct;
    $("threeBar").innerHTML = [0, 1, 2].map((i) =>
      '<div class="three-seg seg-' + (i + 1) + '" style="width:' + thirds[i] + '%">' +
        ["上庭", "中庭", "下庭"][i] + " " + thirds[i] + "%</div>"
    ).join("");
    $("threeEval").textContent = p.three_courts_eval;
    const stats = [
      ["五眼指数（约 5 为标准）", p.five_eye_units + " · " + p.five_eye_eval],
      ["内眼角间距 / 单眼宽", p.eye_distance_ratio],
      ["眉眼间距 / 眼裂高", p.brow_eye_gap_ratio],
      ["下唇 / 上唇厚度比", p.upper_to_lower_lip],
    ];
    $("propStats").innerHTML = stats.map(([k, v]) =>
      '<div class="stat-box"><div class="stat-label">' + esc(k) + '</div><div class="stat-value">' + esc(v) + "</div></div>"
    ).join("");
    $("proportionTips").innerHTML = makeup.proportion_tips.map((t) =>
      '<div class="prop-tip">' + esc(t) + "</div>"
    ).join("");

    $("steps").innerHTML = makeup.steps.map((s, i) => {
      const tips = (s.tips || []).length
        ? '<ul class="step-tips">' + s.tips.map((t) => "<li>" + esc(t) + "</li>").join("") + "</ul>"
        : "";
      return '<div class="step">' +
        '<div class="step-badge">' + (i + 1) + "<small>" + esc(s.part) + "</small></div>" +
        "<div>" +
          '<p class="step-title">' + esc(s.title) + "</p>" +
          '<p class="step-detail">' + esc(s.detail) + "</p>" + tips +
        "</div></div>";
    }).join("");

    $("avoidList").innerHTML = makeup.avoid.map((a) => "<li>" + esc(a) + "</li>").join("");

    const warnings = (data.quality && data.quality.warnings) || [];
    $("qualityCard").hidden = warnings.length === 0;
    $("warningList").innerHTML = warnings.map((w) => "<li>" + esc(w) + "</li>").join("");

    $("annotatedImg").src = data.annotated_image;
    $("downloadAnnotated").href = data.annotated_image;
    previewCard.hidden = false;

    if (data.makeup_preview) {
      $("beforeImg").src = lastDataUrl || data.annotated_image;
      $("afterImg").src = data.makeup_preview;
      $("downloadMakeup").href = data.makeup_preview;
      compareRange.value = "50";
      syncCompare();
      strengthRange.value = String(Math.round(currentStrength * 100));
      const sv = Number(strengthRange.value);
      $("strengthValue").textContent = sv === 0 ? "素颜" : (sv < 45 ? "淡妆" : (sv < 85 ? "自然妆" : (sv <= 110 ? "精致妆" : "浓妆")));
      const eb = makeup.eye_brow;
      if (eb && eb.items && eb.items.length) {
        let ebHtml = "<strong>眼妆细节与眉形建议</strong>";
        if (eb.note) ebHtml += "<div class=\"eb-summary\">" + esc(eb.note) + "</div>";
        ebHtml += "<ul class=\"eb-list\">";
        for (const it of eb.items) {
          ebHtml += "<li><span class=\"eb-part\">" + esc(it.part) + "</span>" +
            "<span class=\"eb-need\">" + esc(it.need) + "</span> · " + esc(it.reason) +
            "<br><span class=\"eb-how\">画法：" + esc(it.how) + "</span></li>";
        }
        ebHtml += "</ul>";
        $("eyeBrowNote").innerHTML = ebHtml;
        $("eyeBrowNote").hidden = false;
      } else {
        $("eyeBrowNote").hidden = true;
      }

      const moles = makeup.moles;
      if (moles && (moles.note || (moles.items && moles.items.length))) {
        let moleHtml = "<strong>氛围痣修饰 · 位置与依据</strong>";
        if (moles.note) moleHtml += "<div class=\"mole-summary\">" + esc(moles.note) + "</div>";
        if (moles.items && moles.items.length) {
          moleHtml += "<ul class=\"mole-list\">";
          for (const m of moles.items) {
            moleHtml += "<li><b>" + esc(m.name) + "</b>（" + esc(m.position) + "）：" + esc(m.reason || "") + "</li>";
          }
          moleHtml += "</ul>";
        }
        $("moleNote").innerHTML = moleHtml;
        $("moleNote").hidden = false;
      } else {
        $("moleNote").hidden = true;
      }
      tryonCard.hidden = false;
    } else {
      tryonCard.hidden = true;
    }
    report.hidden = false;
    if (!keepView) report.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function renderStyles(data) {
    const list = data.styles || [];
    const active = (data.makeup && data.makeup.style && data.makeup.style.key) || "";
    if (!list.length) { $("switchCard").hidden = true; return; }
    $("switchCount").textContent = list.length + " 套妆容原型 · 点击即重新上妆";
    const st = data.makeup.style;
    $("switchNote").textContent = st.switch_note
      ? st.switch_note
      : "当前是系统按你的五官数据最匹配的一套（匹配距 " + st.auto_distance + "）。下面按与你的脸的客观适配度排序，想看别的风格点一下即可换妆。";
    $("styleGrid").innerHTML = list.map((s) => {
      const cls = "style-chip" + (s.key === active ? " active" : "");
      const badge = s.is_best ? '<span class="sc-best">最匹配</span>' : "";
      const d = (s.distance == null ? "" : '<span class="sc-dist">距 ' + s.distance + "</span>");
      return '<button type="button" class="' + cls + '" data-key="' + esc(s.key) + '">' +
        '<span class="sc-top"><span class="sc-dot" style="background:' + esc(s.swatch) + '"></span>' +
          '<span class="sc-name">' + esc(s.name) + "</span>" + badge + "</span>" +
        '<span class="sc-tagline">' + esc(s.tagline) + "</span>" +
        '<span class="sc-meta">' + esc(s.palette) + " · " + esc(s.occasion) + d + "</span>" +
      "</button>";
    }).join("");
    $("switchCard").hidden = false;
  }

  async function switchStyle(key) {
    if (styleBusy || !currentData) return;
    styleBusy = true;
    $("switchCard").classList.add("busy");
    try {
      const resp = await fetch("/api/restyle", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ style: key, strength: currentStrength })
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) { showError(data.error || "切换风格失败。"); return; }
      currentData = data;
      render(data, true);
      $("tryonCard").scrollIntoView({ behavior: "smooth", block: "center" });
    } catch (err) {
      showError("切换风格时无法连接服务：" + err.message);
    } finally {
      styleBusy = false;
      $("switchCard").classList.remove("busy");
    }
  }

  strengthRange.addEventListener("input", () => {
    const v = Number(strengthRange.value);
    currentStrength = v / 100.0;
    $("strengthValue").textContent = v === 0 ? "素颜" : (v < 45 ? "淡妆" : (v < 85 ? "自然妆" : (v <= 110 ? "精致妆" : "浓妆")));
    clearTimeout(strengthTimer);
    strengthTimer = setTimeout(async () => {
      try {
        const resp = await fetch("/api/rerender", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ strength: v / 100.0 })
        });
        const d = await resp.json();
        if (d.ok && d.makeup_preview) {
          $("afterImg").src = d.makeup_preview;
          $("downloadMakeup").href = d.makeup_preview;
          if (currentData) currentData.makeup_preview = d.makeup_preview;
        }
      } catch (err) { /* 忽略调节过程中的网络抖动 */ }
    }, 120);
  });

  // 事件绑定
  dropzone.addEventListener("click", (e) => {
    if (e.target.closest("button") || e.target.closest("a")) return;
    fileInput.click();
  });
  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); }
  });
  $("btnPick").addEventListener("click", (e) => { e.stopPropagation(); fileInput.click(); });
  $("btnPaste").addEventListener("click", (e) => { e.stopPropagation(); pasteFromClipboard(); });
  $("btnCamera").addEventListener("click", (e) => { e.stopPropagation(); cameraInput.click(); });
  fileInput.addEventListener("change", () => { handleImageFile(fileInput.files[0]); fileInput.value = ""; });
  cameraInput.addEventListener("change", () => { handleImageFile(cameraInput.files[0]); cameraInput.value = ""; });

  ["dragenter", "dragover"].forEach((ev) => dropzone.addEventListener(ev, (e) => {
    e.preventDefault(); dropzone.classList.add("dragover");
  }));
  ["dragleave", "drop"].forEach((ev) => dropzone.addEventListener(ev, (e) => {
    e.preventDefault(); dropzone.classList.remove("dragover");
  }));
  dropzone.addEventListener("drop", (e) => {
    const f = e.dataTransfer && e.dataTransfer.files[0];
    if (f) handleImageFile(f);
  });
  document.addEventListener("paste", (e) => {
    const items = e.clipboardData && e.clipboardData.items;
    if (!items) return;
    for (const it of items) {
      if (it.type.startsWith("image/")) {
        handleImageFile(it.getAsFile());
        break;
      }
    }
  });
  $("styleGrid").addEventListener("click", (e) => {
    const chip = e.target.closest(".style-chip");
    if (chip && chip.dataset.key) switchStyle(chip.dataset.key);
  });
  $("palette").addEventListener("click", (e) => {
    const sw = e.target.closest(".swatch");
    if (!sw) return;
    const hex = sw.dataset.hex;
    if (navigator.clipboard) navigator.clipboard.writeText(hex).catch(() => {});
    const el = sw.querySelector(".swatch-hex");
    const old = el.textContent;
    el.textContent = "已复制 ✓";
    setTimeout(() => { el.textContent = old; }, 1200);
  });
  $("btnExport").addEventListener("click", () => {
    if (!currentData) return;
    const clean = Object.assign({}, currentData);
    delete clean.annotated_image;
    delete clean.makeup_preview;
    const blob = new Blob([JSON.stringify(clean, null, 2)], { type: "application/json;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "面部分析与妆容报告.json";
    a.click();
    URL.revokeObjectURL(a.href);
  });
  $("btnPrint").addEventListener("click", () => window.print());
  $("btnReset").addEventListener("click", () => {
    currentData = null; lastDataUrl = null; currentStrength = 1.1;
    report.hidden = true; previewCard.hidden = true; tryonCard.hidden = true;
    $("profileCard").hidden = true; $("switchCard").hidden = true; clearError();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  // ---- 进入画面 ----
  (function () {
    const splash = $("splash"), enter = $("splashEnter"), replay = $("splashReplay");
    if (!splash || !enter) return;
    const root = document.documentElement;
    let entered = false;

    function enterStudio() {
      if (entered) return;
      entered = true;
      try { sessionStorage.setItem("fs_entered", "1"); } catch (e) { /* 隐私模式下忽略 */ }
      root.classList.remove("splash-active");
      splash.classList.add("leaving");
      setTimeout(() => {
        splash.style.display = "none";
        root.classList.add("no-splash");
      }, 600);
    }
    function replaySplash(e) {
      if (e) e.preventDefault();
      try { sessionStorage.removeItem("fs_entered"); } catch (err) { /* noop */ }
      splash.style.display = "";
      splash.classList.remove("leaving");
      root.classList.remove("no-splash");
      root.classList.add("splash-active");
      entered = false;
      // 重新播放入场与描线动画
      try {
        splash.getAnimations({ subtree: true }).forEach((a) => { a.cancel(); a.play(); });
      } catch (err) { /* 老浏览器静态显示即可 */ }
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
    enter.addEventListener("click", enterStudio);
    if (replay) replay.addEventListener("click", replaySplash);
    document.addEventListener("keydown", (e) => {
      if (!root.classList.contains("splash-active")) return;
      if (e.key === "Enter" || e.key === " " || e.key === "Escape") {
        e.preventDefault();
        enterStudio();
      }
    });
  })();
})();
```

### 7. `static/style.css`

> 全部样式：主界面与进入画面动画

```css
:root {
  --bg: #f6f8fb;
  --card: #ffffff;
  --text: #273344;
  --muted: #78869a;
  --border: #e5eaf1;
  --primary: #d9637d;
  --primary-soft: #fdf0f3;
  --accent: #4a72a8;
  --accent-soft: #eef4fb;
  --shadow: 0 4px 18px rgba(34, 56, 90, 0.055);
  --radius: 16px;
}

* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", sans-serif;
  font-size: 14px;
  line-height: 1.6;
}

.topbar {
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 10;
}
.topbar-inner {
  max-width: 1280px;
  margin: 0 auto;
  padding: 14px 26px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.brand { display: flex; align-items: center; gap: 12px; }
.brand-mark {
  width: 42px; height: 42px; border-radius: 12px;
  background: linear-gradient(135deg, #e37c94, #c95370);
  color: #fff; font-size: 21px; font-weight: 700;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 5px 14px rgba(217, 99, 125, 0.28);
}
.brand h1 { margin: 0; font-size: 19px; font-weight: 700; letter-spacing: 0.3px; }
.brand h1 span { font-size: 12px; color: var(--muted); font-weight: 500; margin-left: 4px; }
.brand p { margin: 0; color: var(--muted); font-size: 12px; }
.privacy-pill {
  display: inline-flex; align-items: center; gap: 7px;
  background: #eef8f3; color: #2c805c;
  border: 1px solid #d5eee2; border-radius: 999px;
  padding: 6px 13px; font-size: 12px; font-weight: 500;
}
.privacy-pill .dot { width: 7px; height: 7px; border-radius: 50%; background: #37a876; }

.container {
  max-width: 1280px;
  margin: 24px auto 50px;
  padding: 0 26px;
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: 22px;
  align-items: start;
}
.left-col, .right-col { display: flex; flex-direction: column; gap: 18px; }

.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 20px 22px;
}
.card-head {
  display: flex; align-items: center; justify-content: space-between;
  gap: 10px; margin-bottom: 14px;
}
.card h2 { margin: 0; font-size: 16px; font-weight: 700; }
.card h3 { margin: 0 0 10px; font-size: 14px; font-weight: 700; }
.hint { color: var(--muted); font-size: 12px; }
.muted { color: var(--muted); font-size: 12px; }

.browser-tip {
  background: #fff9ec; border: 1px solid #f2e2bd; color: #8a6a2f;
  border-radius: 10px; padding: 9px 12px; font-size: 11.5px; margin-bottom: 12px;
}
.browser-tip a { color: #4a72a8; font-weight: 700; }

.hidden-input {
  position: absolute; width: 1px; height: 1px;
  opacity: 0; overflow: hidden; pointer-events: none;
}

.dropzone {
  border: 2px dashed #cfdae8;
  border-radius: 14px;
  background: #fafcff;
  padding: 26px 16px 22px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s ease;
  outline: none;
}
.dropzone:hover, .dropzone:focus-visible, .dropzone.dragover {
  border-color: var(--primary);
  background: var(--primary-soft);
}
.dz-icon { color: var(--primary); margin-bottom: 6px; }
.dz-title { margin: 0 0 4px; font-weight: 650; font-size: 14px; }
.dz-sub { margin: 0 0 16px; color: var(--muted); font-size: 12px; }
.dz-actions { display: flex; gap: 8px; justify-content: center; flex-wrap: wrap; }

.btn {
  border: 1px solid transparent; border-radius: 10px;
  padding: 9px 14px; font-size: 13px; font-weight: 600;
  cursor: pointer; transition: all 0.18s ease; font-family: inherit;
}
.btn-primary { background: var(--primary); color: #fff; }
.btn-primary:hover { background: #c95470; transform: translateY(-1px); }
.btn-outline { background: #fff; color: var(--text); border-color: #d8e0ea; }
.btn-outline:hover { border-color: var(--accent); color: var(--accent); }
.link-btn { color: var(--accent); font-size: 12px; text-decoration: none; font-weight: 600; }
.link-btn:hover { text-decoration: underline; }

.error-box {
  margin-top: 12px; padding: 11px 13px; border-radius: 10px;
  background: #fff2f2; border: 1px solid #f5cfcf; color: #b54545; font-size: 13px;
}
.loading {
  margin-top: 14px; padding: 14px; border-radius: 12px;
  background: var(--accent-soft); border: 1px solid #d9e6f5;
  display: flex; align-items: center; gap: 13px;
}
.loading strong { display: block; font-size: 13px; color: #2c5486; }
.loading p { margin: 2px 0 0; font-size: 12px; color: #5b7ba3; }
.spinner {
  width: 24px; height: 24px; flex: none;
  border: 3px solid #cddff3; border-top-color: var(--accent);
  border-radius: 50%; animation: spin 0.8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

.preview-card img { width: 100%; border-radius: 12px; display: block; border: 1px solid var(--border); }
.caption { margin: 9px 0 0; color: var(--muted); font-size: 11px; line-height: 1.5; }

.tryon-card { border-color: #f0d8e0; }
.tryon-card .card-head h2 { color: #a84360; }
.compare {
  position: relative; width: 100%; overflow: hidden;
  border-radius: 12px; border: 1px solid var(--border);
  background: #f3f5f8; user-select: none;
}
.compare-img { display: block; width: 100%; height: auto; }
.compare-overlay { position: absolute; inset: 0; clip-path: inset(0 0 0 50%); }
.compare-overlay .compare-img { width: 100%; height: 100%; object-fit: cover; }
.compare-line {
  position: absolute; top: 0; bottom: 0; left: 50%; width: 2px;
  background: #fff; box-shadow: 0 0 6px rgba(0, 0, 0, 0.35);
  transform: translateX(-50%); pointer-events: none; z-index: 3;
}
.compare-handle {
  position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%);
  width: 34px; height: 34px; border-radius: 50%; background: #fff;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.25);
}
.compare-handle::after {
  content: "‹ ›"; display: flex; align-items: center; justify-content: center;
  width: 100%; height: 100%; color: var(--primary); font-size: 15px; font-weight: 700; letter-spacing: 1px;
}
.compare-tag {
  position: absolute; top: 12px; z-index: 3; pointer-events: none;
  background: rgba(255, 255, 255, 0.88); color: #3a4758;
  border-radius: 999px; padding: 3px 11px; font-size: 11px; font-weight: 700;
  box-shadow: 0 1px 6px rgba(0, 0, 0, 0.12);
}
.tag-before { left: 12px; }
.tag-after { right: 12px; color: var(--primary); }
.compare-range {
  position: absolute; inset: 0; width: 100%; height: 100%;
  margin: 0; opacity: 0; cursor: ew-resize; z-index: 4;
}
.strength-row {
  display: flex; align-items: center; gap: 10px; margin-top: 10px;
  padding: 8px 12px; background: #f6f8fc; border-radius: 9px;
}
.strength-label { font-size: 12px; color: #4d5c70; font-weight: 600; white-space: nowrap; }
.strength-row input[type="range"] { flex: 1; accent-color: var(--primary); cursor: pointer; }
.strength-value { font-size: 11.5px; color: var(--primary); font-weight: 600; min-width: 52px; text-align: right; }

.eye-brow-note {
  margin-top: 10px; padding: 10px 12px; font-size: 12px; color: #4d5c70;
  background: #f5f8fd; border-left: 3px solid #5b86c4;
  border-radius: 0 8px 8px 0; line-height: 1.55;
}
.eye-brow-note strong { display: block; margin-bottom: 4px; color: #335d94; font-size: 12.5px; }
.eb-summary { color: #4d5c70; margin-bottom: 6px; }
.eb-list { list-style: none; margin: 0; padding: 0; }
.eb-list li { padding: 4px 0; border-top: 1px dashed #dbe3ee; }
.eb-list li:first-child { border-top: 0; }
.eb-list .eb-part { display: inline-block; min-width: 34px; font-weight: 700; color: #335d94; }
.eb-list .eb-need { color: #9c3d58; font-weight: 600; }
.eb-list .eb-how { color: #6d7d92; }

.mole-note {
  margin-top: 10px; padding: 9px 12px; font-size: 12px; color: #7a4454;
  background: #fdf5f7; border-left: 3px solid var(--primary);
  border-radius: 0 8px 8px 0; line-height: 1.5;
}
.mole-note strong { display: block; margin-bottom: 4px; color: #9c3d58; font-size: 12.5px; }
.mole-summary { color: #7a4454; }
.mole-list { margin: 6px 0 0; padding-left: 18px; }
.mole-list li { margin-bottom: 4px; color: #6b4752; }
.mole-list li:last-child { margin-bottom: 0; }
.mole-list b { color: #9c3d58; }

.profile-note {
  margin: 0 0 10px; padding: 10px 12px; font-size: 12.5px; line-height: 1.6;
  color: #7a4454; background: #fdf5f7; border-left: 3px solid var(--primary);
  border-radius: 0 8px 8px 0;
}
.profile-decision {
  margin: 0 0 10px; padding: 11px 13px; border: 1px solid #f0dfe6;
  border-radius: 10px; background: #fffafb; font-size: 12px; line-height: 1.6;
}
.pd-arch { display: flex; align-items: baseline; gap: 8px; }
.pd-arch strong { font-size: 14px; color: #a03a5c; }
.pd-label { display: inline-block; min-width: 92px; font-weight: 600; color: #9c3d58; font-size: 11.5px; }
.pd-why { margin: 5px 0 7px; color: #5c6a7d; }
.pd-focus, .pd-ranking { margin-top: 3px; color: #4d5c70; }
.pd-ranking { color: #6d7d92; font-size: 11.5px; }
.profile-traits { display: grid; gap: 8px; }
.profile-trait {
  padding: 9px 11px; border: 1px solid var(--border); border-radius: 10px;
  background: #fcfdff; font-size: 12px; line-height: 1.55;
}
.profile-trait .pt-name { font-weight: 700; color: #335d94; font-size: 12.5px; }
.profile-trait .pt-finding { color: #6d7d92; margin-left: 6px; }
.profile-trait .pt-row { margin-top: 3px; color: #4d5c70; }
.profile-trait .pt-label { display: inline-block; min-width: 44px; font-weight: 600; color: #9c3d58; }

.tips-card { background: #fbfcfe; }
.tips-card ul { margin: 0 0 12px; padding-left: 18px; color: #4d5c70; font-size: 12.5px; }
.tips-card li { margin-bottom: 4px; }
.disclaimer {
  margin: 0; padding: 10px 12px; border-radius: 9px;
  background: #f2f5f9; color: #6d7d92; font-size: 11.5px; line-height: 1.55;
}

.summary-banner {
  background: linear-gradient(120deg, #fdf1f4 0%, #f2f6fd 100%);
  border: 1px solid #f2dce4; border-radius: var(--radius);
  padding: 16px 20px; font-size: 14px; font-weight: 600; color: #5b3c48;
  box-shadow: var(--shadow);
}

.tag { border-radius: 999px; padding: 3px 11px; font-size: 11.5px; font-weight: 600; }
.tag-soft { background: var(--primary-soft); color: var(--primary); }
.style-hero h3 { margin: 0 0 4px; font-size: 22px; color: #2d3a4d; font-weight: 800; }
.style-hero p { margin: 0 0 10px; }
.chips { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 10px; }
.chip { background: #f1f5fa; color: #4d6482; border-radius: 7px; padding: 3px 9px; font-size: 11.5px; font-weight: 600; }
.occasion { margin: 0; font-size: 12.5px; color: #5d6c80; }
.subhead { margin: 18px 0 10px; font-size: 13px; font-weight: 700; color: #3d4b5e; }
.subhead span { font-weight: 500; margin-left: 6px; }
.palette { display: grid; grid-template-columns: repeat(auto-fill, minmax(115px, 1fr)); gap: 10px; }
.swatch { border: 1px solid var(--border); border-radius: 11px; overflow: hidden; cursor: pointer; background: #fff; transition: transform 0.15s ease; }
.swatch:hover { transform: translateY(-2px); }
.swatch-color { height: 46px; }
.swatch-info { padding: 7px 9px; }
.swatch-name { font-size: 12px; font-weight: 650; }
.swatch-use { font-size: 10.5px; color: var(--muted); }
.swatch-hex { font-size: 10px; color: #9aa8b8; font-family: ui-monospace, Consolas, monospace; }

.feature-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 12px; }
.feature-card { border: 1px solid var(--border); border-radius: 12px; padding: 14px 15px; background: #fcfdff; }
.feature-top { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.feature-kind { font-size: 11.5px; color: var(--muted); font-weight: 600; }
.feature-name { font-size: 16px; font-weight: 750; color: #2b3b50; margin: 3px 0 8px; }
.conf-row { display: flex; align-items: center; gap: 7px; margin-bottom: 7px; }
.conf-bar { flex: 1; height: 5px; border-radius: 99px; background: #e8edf4; overflow: hidden; }
.conf-fill { height: 100%; border-radius: 99px; background: linear-gradient(90deg, #e58ca2, #d9637d); }
.conf-num { font-size: 11px; color: var(--muted); font-variant-numeric: tabular-nums; }
.feature-evidence { font-size: 11.5px; color: #6c7b8e; margin: 0 0 6px; }
.feature-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.ftag { font-size: 10.5px; background: #eef4fb; color: #4a6f9e; border-radius: 5px; padding: 2px 6px; }

.three-bar { display: flex; height: 26px; border-radius: 8px; overflow: hidden; margin: 8px 0 8px; }
.three-seg { display: flex; align-items: center; justify-content: center; color: #fff; font-size: 11px; font-weight: 700; }
.seg-1 { background: #86a9d4; }
.seg-2 { background: #d9879c; }
.seg-3 { background: #7fb9a2; }
.prop-label { font-size: 12.5px; font-weight: 600; color: #4c5b70; }
.prop-eval { margin: 0 0 12px; font-size: 12px; color: var(--muted); }
.prop-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; margin-bottom: 12px; }
.stat-box { background: #f7f9fc; border: 1px solid var(--border); border-radius: 10px; padding: 9px 12px; }
.stat-label { font-size: 11px; color: var(--muted); }
.stat-value { font-size: 15px; font-weight: 750; color: #34465d; }
.proportion-tips { display: flex; flex-direction: column; gap: 7px; }
.prop-tip { background: #f3f7fc; border-left: 3px solid var(--accent); border-radius: 0 8px 8px 0; padding: 8px 12px; font-size: 12.5px; color: #43566e; }

.steps { display: flex; flex-direction: column; gap: 11px; }
.step {
  border: 1px solid var(--border); border-radius: 12px; padding: 13px 15px;
  display: grid; grid-template-columns: 62px minmax(0, 1fr); gap: 13px; align-items: start;
}
.step-badge {
  width: 56px; height: 56px; border-radius: 11px;
  background: var(--primary-soft); color: var(--primary);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  font-weight: 800; font-size: 15px; line-height: 1.2;
}
.step-badge small { font-size: 9px; font-weight: 600; opacity: 0.72; }
.step-title { font-size: 14px; font-weight: 700; color: #2d3c50; margin: 0 0 3px; }
.step-detail { font-size: 12px; color: #6d7b8d; margin: 0 0 7px; }
.step-tips { margin: 0; padding-left: 17px; font-size: 12.5px; color: #45566d; }
.step-tips li { margin-bottom: 4px; }

.avoid-card { background: #fffafb; border-color: #f3dfe4; }
.avoid-card h2 { color: #b84e66; }
#avoidList, #warningList { margin: 0; padding-left: 18px; font-size: 12.5px; color: #8a4557; }
#avoidList li, #warningList li { margin-bottom: 5px; }
.quality-card { background: #fffdf6; border-color: #f0e5c8; }
.quality-card h2 { color: #a0742c; }
#warningList { color: #8a6a36; }

/* 换一版风格：同一张脸的妆容原型切换 */
.switch-card { background: linear-gradient(180deg, #ffffff 0%, #fffafc 100%); }
.switch-note {
  margin: 0 0 12px; font-size: 12.5px; color: #6b5a68;
  background: var(--primary-soft); border-left: 3px solid var(--primary);
  border-radius: 0 8px 8px 0; padding: 8px 12px;
}
.style-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(212px, 1fr)); gap: 10px; }
.style-chip {
  text-align: left; font: inherit; cursor: pointer;
  background: #fff; border: 1px solid var(--border); border-radius: 12px;
  padding: 11px 12px; display: flex; flex-direction: column; gap: 5px;
  transition: border-color .18s, box-shadow .18s, transform .18s, background .18s;
}
.style-chip:hover { border-color: #e6a8b8; transform: translateY(-2px); box-shadow: var(--shadow); }
.style-chip.active { border-color: var(--primary); background: #fff5f8; box-shadow: 0 3px 12px rgba(217, 99, 125, .16); }
.sc-top { display: flex; align-items: center; gap: 7px; min-width: 0; }
.sc-dot { width: 12px; height: 12px; border-radius: 50%; flex: none; box-shadow: inset 0 0 0 1px rgba(0,0,0,.08); }
.sc-name { font-size: 13px; font-weight: 700; color: #2d3c50; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sc-best { flex: none; font-size: 10px; font-weight: 700; color: #b84e66; background: #fde8ee; border-radius: 5px; padding: 1px 5px; }
.sc-tagline { font-size: 11.5px; color: #6a788b; line-height: 1.5; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; min-height: 34px; }
.sc-meta { font-size: 10.5px; color: #9aa7b8; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.sc-dist { font-variant-numeric: tabular-nums; color: #b08a94; }
.switch-card.busy .style-grid { opacity: .55; pointer-events: none; }

.report-actions { display: flex; gap: 10px; flex-wrap: wrap; justify-content: flex-end; padding: 4px 0 0; }
.footer { text-align: center; color: #9aa7b8; font-size: 11.5px; padding: 10px 0 30px; }
.footer a { color: #b3748c; text-decoration: none; border-bottom: 1px dashed #d9a9ba; }
.footer a:hover { color: #c95370; }

@media (max-width: 960px) {
  .container { grid-template-columns: 1fr; padding: 0 16px; margin-top: 16px; }
  .topbar-inner { padding: 12px 16px; }
}
/* ===================== 进入画面 ===================== */
html.splash-active body { overflow: hidden; }
html.no-splash .splash { display: none !important; }
.splash {
  position: fixed; inset: 0; z-index: 100; overflow: auto;
  display: flex; align-items: center; justify-content: center;
  background:
    radial-gradient(1000px 680px at 78% 22%, #fde7ee 0%, rgba(253,231,238,0) 62%),
    radial-gradient(900px 700px at 12% 88%, #e9f1fc 0%, rgba(233,241,252,0) 64%),
    linear-gradient(135deg, #fffaf7 0%, #f9f6fb 52%, #f3f8fc 100%);
  transition: opacity .58s ease, transform .58s ease, visibility .58s;
}
.splash.leaving { opacity: 0; transform: scale(1.05); pointer-events: none; }
.sp-glow { position: absolute; border-radius: 50%; filter: blur(58px); pointer-events: none; }
.sp-glow-a { width: 340px; height: 340px; background: rgba(240,160,185,.30); top: -90px; right: 12%; animation: spFloat 9s ease-in-out infinite; }
.sp-glow-b { width: 300px; height: 300px; background: rgba(160,195,235,.28); bottom: -80px; left: 8%; animation: spFloat 11s ease-in-out infinite reverse; }
.sp-glow-c { width: 190px; height: 190px; background: rgba(250,205,175,.30); top: 42%; left: 46%; animation: spFloat 13s ease-in-out infinite; }
.sp-inner {
  position: relative; width: 100%; max-width: 1200px; min-height: 100%;
  padding: 26px 42px 20px; display: flex; flex-direction: column;
}
.sp-top { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; animation: spUp .7s ease both; }
.sp-brand { display: flex; align-items: center; gap: 11px; }
.sp-mark {
  width: 44px; height: 44px; border-radius: 13px;
  background: linear-gradient(135deg, #e37c94, #c95370); color: #fff;
  font-size: 22px; font-weight: 700; display: flex; align-items: center; justify-content: center;
  box-shadow: 0 8px 20px rgba(217,99,125,.28);
}
.sp-brand-text { font-size: 18px; font-weight: 700; color: #2d3b50; letter-spacing: .3px; }
.sp-brand-text b { font-size: 12px; color: #a0aab9; font-weight: 500; margin-left: 3px; }
.sp-badge {
  display: inline-flex; align-items: center; gap: 7px; font-size: 12px; color: #3b8a66;
  background: rgba(255,255,255,.72); border: 1px solid rgba(213,238,226,.9);
  padding: 7px 14px; border-radius: 999px; backdrop-filter: blur(8px);
}
.sp-badge-dot { width: 7px; height: 7px; border-radius: 50%; background: #37a876; box-shadow: 0 0 0 3px rgba(55,168,118,.16); }
.sp-main { flex: 1; display: grid; grid-template-columns: 1.04fr .96fr; gap: 44px; align-items: center; }
.sp-copy { max-width: 560px; }
.sp-eyebrow { display: inline-flex; align-items: center; gap: 9px; font-size: 12px; font-weight: 700; letter-spacing: 2px; color: #c2657f; animation: spUp .7s .08s ease both; }
.sp-eyebrow span { width: 24px; height: 2px; border-radius: 2px; background: linear-gradient(90deg,#e37c94,#e6b0c0); }
.sp-title {
  font-size: clamp(36px, 4.4vw, 58px); line-height: 1.18; letter-spacing: -1.2px;
  margin: 16px 0 18px; font-weight: 800; color: #2b394d; animation: spUp .7s .16s ease both;
}
.sp-title em {
  font-style: normal; background: linear-gradient(100deg, #df6e8b, #c95370 55%, #b06a9c);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.sp-desc { font-size: 15px; line-height: 1.85; color: #6b7a8e; margin: 0 0 26px; animation: spUp .7s .24s ease both; }
.sp-feats { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 32px; animation: spUp .7s .32s ease both; }
.sp-feat {
  display: flex; align-items: center; gap: 9px; padding: 10px 13px; border-radius: 12px;
  background: rgba(255,255,255,.72); border: 1px solid rgba(255,255,255,.95);
  box-shadow: 0 4px 16px rgba(60,80,120,.06); backdrop-filter: blur(8px);
}
.sp-feat-ico {
  width: 28px; height: 28px; border-radius: 9px; flex: none; font-size: 14px;
  display: flex; align-items: center; justify-content: center; color: #c95370;
  background: linear-gradient(135deg,#fdeef2,#f6e6ef);
}
.sp-feat strong { display: block; font-size: 12.5px; color: #33445b; line-height: 1.3; }
.sp-feat small { font-size: 10.5px; color: #97a3b3; }
.sp-enter {
  display: inline-flex; align-items: center; gap: 12px; border: 0; cursor: pointer;
  background: linear-gradient(135deg, #e37c94, #c95370); color: #fff;
  font: inherit; font-size: 16px; font-weight: 700; letter-spacing: .5px;
  padding: 15px 30px; border-radius: 999px;
  box-shadow: 0 12px 30px rgba(201,83,112,.32);
  transition: transform .2s ease, box-shadow .2s ease;
  animation: spUp .7s .4s ease both;
}
.sp-enter:hover { transform: translateY(-3px); box-shadow: 0 18px 36px rgba(201,83,112,.40); }
.sp-enter svg { transition: transform .2s ease; }
.sp-enter:hover svg { transform: translateX(4px); }
.sp-hint { font-size: 11.5px; color: #9aa7b8; margin-top: 14px; animation: spUp .7s .48s ease both; }
.sp-art { position: relative; height: 470px; display: flex; flex-direction: column; align-items: center; justify-content: center; animation: spUp .8s .3s ease both; }
.sp-face { width: 100%; max-width: 400px; filter: drop-shadow(0 12px 30px rgba(150,110,135,.14)); }
.sp-draw { stroke-dasharray: 1000; stroke-dashoffset: 1000; animation: spDraw 2.4s .35s ease forwards; }
.sp-lines .sp-draw:nth-child(2) { animation-delay: .7s; }
.sp-lines .sp-draw:nth-child(3) { animation-delay: .9s; }
.sp-lines .sp-draw:nth-child(4) { animation-delay: 1.05s; }
.sp-lines .sp-draw:nth-child(5) { animation-delay: 1.2s; }
.sp-lines .sp-draw:nth-child(6) { animation-delay: 1.35s; }
.sp-lines .sp-draw:nth-child(7) { animation-delay: 1.5s; }
.sp-points circle { animation: spPulse 3s ease-in-out infinite; transform-origin: center; }
.sp-points circle:nth-child(2n) { animation-delay: .6s; }
.sp-points circle:nth-child(3n) { animation-delay: 1.2s; }
.sp-swatch-row { display: flex; align-items: center; gap: 7px; margin-top: -6px; flex-wrap: wrap; justify-content: center; }
.sp-swatch-row > span:not(.sp-swatch-label) {
  width: 15px; height: 15px; border-radius: 50%; box-shadow: inset 0 0 0 1px rgba(0,0,0,.06), 0 3px 8px rgba(80,60,80,.10);
}
.sp-swatch-label { font-size: 11px; color: #9aa7b8; margin-left: 7px; }
.sp-float {
  position: absolute; display: flex; flex-direction: column; gap: 2px;
  background: rgba(255,255,255,.82); border: 1px solid rgba(255,255,255,.95);
  border-radius: 12px; padding: 10px 14px; backdrop-filter: blur(10px);
  box-shadow: 0 10px 30px rgba(70,80,120,.12);
  font-size: 12.5px; font-weight: 700; color: #3a4a60;
}
.sp-float small { font-size: 10.5px; font-weight: 500; color: #9aa7b8; }
.sp-float-a { top: 12%; left: -2%; animation: spFloat 7s ease-in-out infinite; }
.sp-float-b { bottom: 16%; right: -2%; animation: spFloat 8.5s ease-in-out infinite reverse; }
.sp-float-dot { position: absolute; left: 6px; top: 50%; width: 5px; height: 5px; border-radius: 50%; background: #d9637d; }
.sp-float-a { padding-left: 20px; }
.sp-foot { text-align: center; font-size: 11.5px; color: #9aa7b8; animation: spUp .7s .55s ease both; }
.sp-foot a { color: #b3748c; text-decoration: none; border-bottom: 1px dashed #d9a9ba; }
.sp-foot a:hover { color: #c95370; }
@keyframes spUp { from { opacity: 0; transform: translateY(18px); } to { opacity: 1; transform: none; } }
@keyframes spDraw { to { stroke-dashoffset: 0; } }
@keyframes spFloat { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-16px); } }
@keyframes spPulse { 0%,100% { opacity: .45; } 50% { opacity: 1; } }
@media (max-width: 960px) {
  .sp-inner { padding: 20px 22px; }
  .sp-main { grid-template-columns: 1fr; gap: 4px; padding: 18px 0 24px; }
  .sp-art { height: 250px; }
  .sp-face { max-width: 205px; }
  .sp-swatch-row { margin-top: 0; }
  .sp-float-a { left: 6%; top: 2%; } .sp-float-b { right: 6%; bottom: 2%; }
  .sp-title { font-size: 38px; margin: 10px 0 12px; }
  .sp-desc { font-size: 13.5px; margin-bottom: 16px; }
  .sp-feats { margin-bottom: 20px; }
}
@media (max-width: 640px) {
  .sp-art { display: none; }
  .sp-badge { font-size: 11px; }
  .sp-feat { padding: 8px 10px; }
}
@media print {
  .splash { display: none !important; }
  .topbar, .left-col, .report-actions, .footer { display: none !important; }
  .container { display: block; margin: 0; padding: 0; max-width: none; }
  .card { break-inside: avoid; box-shadow: none; margin-bottom: 12px; }
  body { background: #fff; }
}
```

### 8. `requirements.txt`

> Python 依赖清单

```text
flask>=3.0
opencv-python>=4.9
numpy>=1.26
pillow>=10.0
mediapipe>=0.10.30
```

### 9. `start.bat`

> Windows 一键启动脚本

```bat
@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 妆研 Face Studio

echo ============================================
echo   妆研 Face Studio - 素颜面部分析与妆容推荐
echo ============================================
echo.

python -c "import flask, cv2, numpy, PIL, mediapipe" 2>nul
if errorlevel 1 (
  echo [1/2] 首次运行，正在安装依赖，请保持网络畅通...
  python -m pip install -r requirements.txt
  if errorlevel 1 (
    echo 依赖安装失败，请手动执行: python -m pip install -r requirements.txt
    pause
    exit /b 1
  )
) else (
  echo [1/2] 依赖已就绪
)

echo [2/2] 正在启动服务...
echo 启动后请在浏览器打开: http://127.0.0.1:5000
echo 关闭本窗口或按 Ctrl+C 即可停止服务
echo.
python app.py
pause
```

### 10. `.gitignore`

> Git 忽略规则

```text
__pycache__/
*.py[cod]
*.egg-info/
.venv/
venv/
.env
.DS_Store
Thumbs.db
.workbuddy/
*.log
```

---

*文档结束 · 以上即本软件全部可读源码。*
