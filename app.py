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
