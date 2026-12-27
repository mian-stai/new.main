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
