"""the colour palettes of the face designer, importable inside Blender too (no Pillow needed)"""
R0 = (0.74, 0.56, 0.46)
SKIN_TONES = [
    # id, zh-TW, colour of clean skin (display-encoded)
    ("sk_porcelain", "瓷白", (0.815, 0.685, 0.615)), ("sk_ivory", "象牙", (0.775, 0.620, 0.530)), ("sk_apricot", "暖杏", R0),
    ("sk_honey", "蜜色", (0.70, 0.52, 0.40)), ("sk_olive", "橄欖", (0.63, 0.48, 0.355)), ("sk_wheat", "小麥", (0.57, 0.40, 0.295)),
    ("sk_bronze", "古銅", (0.49, 0.325, 0.23)), ("sk_umber", "深褐", (0.39, 0.255, 0.18)), ("sk_sable", "棕黑", (0.295, 0.19, 0.14)),
    ("sk_ebony", "烏木", (0.215, 0.14, 0.11)), ("sk_ashen", "死灰", (0.640, 0.595, 0.570)), ("sk_ruddy", "赤紅", (0.72, 0.47, 0.40)),
]
HAIR_COLOURS = [
    ("hc_ink", "墨黑", (0.085, 0.075, 0.070)), ("hc_soot", "炭褐", (0.150, 0.110, 0.085)), ("hc_umber", "深棕", (0.230, 0.150, 0.095)),
    ("hc_chestnut", "栗棕", (0.330, 0.190, 0.110)), ("hc_auburn", "赭紅", (0.430, 0.190, 0.105)), ("hc_copper", "赤銅", (0.560, 0.270, 0.120)),
    ("hc_ash_gold", "燼金", (0.540, 0.420, 0.240)), ("hc_flax", "亞麻", (0.720, 0.600, 0.400)), ("hc_frost", "霜白", (0.800, 0.780, 0.740)),
    ("hc_iron", "鐵灰", (0.400, 0.390, 0.380)), ("hc_wine", "暗緋", (0.380, 0.090, 0.075)), ("hc_raven", "鴉青", (0.110, 0.140, 0.190)),
]
EYE_COLOURS = [
    ("ec_umber", "深褐", (0.270, 0.155, 0.090)), ("ec_amber", "琥珀", (0.540, 0.345, 0.130)), ("ec_hazel", "榛綠", (0.380, 0.340, 0.180)),
    ("ec_jade", "翠綠", (0.240, 0.410, 0.270)), ("ec_moss", "灰綠", (0.350, 0.400, 0.330)), ("ec_sea", "湛藍", (0.200, 0.340, 0.530)),
    ("ec_storm", "灰藍", (0.320, 0.400, 0.470)), ("ec_ice", "冰藍", (0.480, 0.600, 0.700)), ("ec_ash", "燼灰", (0.420, 0.415, 0.410)),
    ("ec_violet", "紫羅蘭", (0.390, 0.300, 0.550)), ("ec_ember", "燼紅", (0.540, 0.200, 0.110)), ("ec_pale", "蒼白", (0.620, 0.650, 0.670)),
]
# round 6: irises a little less saturated and darker (they glowed in the game)
EYE_COLOURS = [(i_, n_, tuple(round(0.90 * (0.76 * c_ + 0.24 * (0.299 * col_[0] + 0.587 * col_[1] + 0.114 * col_[2])), 3) for c_ in col_)) for i_, n_, col_ in EYE_COLOURS]
HAIR_MEAN = (0.62, 0.62, 0.62)       # mean of every hair / beard / brow texture (neutral grey; recoloured in the game)


def colour(cid):
    for t in (SKIN_TONES, HAIR_COLOURS, EYE_COLOURS):
        for row in t:
            if row[0] == cid:
                return tuple(row[2])
    raise KeyError(cid)


def hexc(c):
    return "#%02x%02x%02x" % tuple(int(round(max(0.0, min(1.0, float(v))) * 255)) for v in c)
