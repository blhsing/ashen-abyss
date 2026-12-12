"""presets -- the pretty default face of every class and sex, and the extra presets (data; no Blender needed).

A face is what the game stores (FaceData): morph {slider key: -1..1}, hair / beard / brows asset ids, hairColor /
eyeColor / skin palette ids, overlays {id: 0..1}. Overlay and brow ids carry the sex suffix / prefix of their files.
The slider values are small on purpose: the neutral head of each sex already is the attractive face; a preset only gives
it the character of its class.
"""

CLASS_ZH = {"emberblade": "燼刃衛", "astromancer": "星術師", "hunter": "影獵手", "soulbinder": "喚魂師", "wildsoul": "荒靈行者",
            "forgebody": "鍛身者", "lampknight": "誓燈騎士", "pactbinder": "縛淵術士"}


def F(sex, hair, hc, eye, skin, brows, beard=None, ov=None, **morph):
    d = dict(morph=dict(morph), hair=(None if hair is None else ("none" if hair == "none" else "%s_%s" % (sex, hair))), brows="%s_%s" % (sex, brows),
             hairColor=hc, eyeColor=eye, skin=skin, overlays={("%s_%s" % (k, sex)): v for k, v in (ov or {}).items()})
    d["beard"] = beard if beard else "none"
    return d


DEFAULTS = {
    # Round 9: modest lid and aperture changes accompany the smaller iris.
    # Keep base lips skin-tinted. Reserve stronger lip overlays for deliberate makeup.
    # ---- 燼刃衛: the ember warden. Square, warm, a little soot.
    "default_emberblade_m": F("m", "crop", "hc_soot", "ec_amber", "sk_wheat", "straight", beard="short", ov=dict(grime=0.20, scar_brow=0.55),
                              jaw_width=0.32, chin_width=0.20, brow_ridge=0.12, nose_bridge=0.17, face_width=0.10, eye_depth=0.05,
                              eye_size=-0.16, eye_lid=0.09, brow_angle=-0.08, cheek_height=0.18, chin_proj=0.12),
    "default_emberblade_f": F("f", "braid", "hc_auburn", "ec_amber", "sk_honey", "soft", ov=dict(grime=0.10, freckles=0.25),
                              jaw_width=0.12, cheek_height=0.32, eye_tilt=0.16, lip_upper=0.14, chin_proj=0.10, face_long=-0.05,
                              eye_size=-0.20, eye_spacing=-0.09, eye_lid=0.14, lip_lower=0.12, mouth_width=0.09),
    # ---- 星術師: silver hair, pale, clear eyes; a fine oval face.
    "default_astromancer_f": F("f", "wavy", "hc_frost", "ec_ice", "sk_porcelain", "thin", ov=dict(kohl=0.12, tattoo_star=0.50, lips_rose=0.0),
                               face_width=-0.10, chin_point=0.14, nose_width=-0.09, cheek_height=0.31, lip_lower=0.15, eye_size=-0.18, brow_height=0.10,
                               eye_spacing=-0.15, eye_lid=0.16, eye_tilt=0.10, lip_upper=0.13, mouth_corner=0.08, cheek_width=0.08),
    "default_astromancer_m": F("m", "shoulder", "hc_frost", "ec_storm", "sk_ivory", "soft", ov=dict(tattoo_star=0.45),
                               face_long=0.16, cheek_height=0.28, jaw_width=0.04, nose_bridge=0.20, chin_point=0.08, cheek=-0.10,
                               eye_size=-0.13, eye_spacing=-0.10, eye_lid=0.12, brow_angle=-0.11, chin_proj=0.14),
    # ---- 影獵手: lean, sharp, dark hair, green eyes.
    "default_hunter_f": F("f", "ponytail", "hc_ink", "ec_jade", "sk_olive", "soft", ov=dict(paint_band=0.45, freckles=0.20),
                          eye_tilt=0.27, cheek_height=0.37, jaw_width=-0.09, chin_point=0.14, nose_tip=0.09, cheek=-0.08, eye_lid=0.20,
                          eye_size=-0.21, eye_spacing=-0.12, lip_upper=0.09, lip_lower=0.12, cheek_width=0.13),
    "default_hunter_m": F("m", "swept", "hc_ink", "ec_jade", "sk_olive", "sword", ov=dict(stubble=0.55, paint_band=0.35),
                          cheek=-0.22, cheek_height=0.32, eye_tilt=0.18, face_long=0.10, jaw_width=0.12, nose_bridge=0.16,
                          eye_size=-0.19, eye_spacing=-0.08, eye_lid=0.15, brow_angle=-0.10, chin_width=0.09),
    # ---- 喚魂師: ashen pallor, dark hair, pale eyes; gaunt.
    "default_soulbinder_m": F("m", "slick", "hc_ink", "ec_pale", "sk_ashen", "straight", ov=dict(kohl=0.40),
                              cheek=-0.31, cheek_height=0.36, face_long=0.20, eye_depth=0.17, chin_point=0.12, jaw_width=0.02,
                              eye_size=-0.14, eye_lid=0.16, eye_spacing=-0.12, nose_bridge=0.12, chin_proj=0.12),
    "default_soulbinder_f": F("f", "long", "hc_raven", "ec_violet", "sk_ashen", "thin", ov=dict(kohl=0.32, lips_dark=0.30),
                              cheek=-0.14, cheek_height=0.35, chin_point=0.18, eye_tilt=0.12, nose_width=-0.09, lip_lower=0.13, face_long=0.08,
                              eye_size=-0.17, eye_lid=0.21, eye_spacing=-0.11, lip_upper=0.12, nose_bridge=0.09),
    # ---- 荒靈行者: sun-browned, wild hair, war paint; broad.
    "default_wildsoul_m": F("m", "long", "hc_umber", "ec_hazel", "sk_wheat", "thick", beard="full", ov=dict(paint_claw=0.60, grime=0.22),
                            jaw_width=0.28, cheek_width=0.25, brow_ridge=0.20, nose_width=0.14, chin_width=0.20, face_width=0.15,
                            eye_size=-0.15, eye_lid=0.12, cheek_height=0.20, nose_bridge=0.10, mouth_width=0.13),
    "default_wildsoul_f": F("f", "shoulder", "hc_copper", "ec_jade", "sk_wheat", "soft", ov=dict(paint_claw=0.50, freckles=0.55),
                            cheek_width=0.18, cheek=0.10, lip_upper=0.18, lip_lower=0.19, nose_tip=0.10, mouth_width=0.15, eye_size=-0.15,
                            eye_lid=0.12, eye_spacing=-0.06, cheek_height=0.26, mouth_corner=0.09),
    # ---- 鍛身者: honey skin, black top knot, ember eyes; heavy jaw, thick neck.
    "default_forgebody_m": F("m", "topknot", "hc_ink", "ec_ember", "sk_honey", "sword", ov=dict(burn=0.50),
                             jaw_width=0.36, chin_width=0.24, cheek_height=0.24, eye_tilt=0.12, neck_width=0.40, brow_ridge=0.13, face_width=0.12,
                             eye_size=-0.20, eye_lid=0.10, brow_angle=-0.12, nose_width=0.09, nose_bridge=0.12),
    "default_forgebody_f": F("f", "bun", "hc_ink", "ec_ember", "sk_honey", "soft", ov=dict(burn=0.35),
                             cheek_height=0.33, eye_tilt=0.22, jaw_width=0.14, lip_lower=0.15, neck_width=0.18, chin_proj=0.10,
                             eye_size=-0.22, eye_spacing=-0.08, eye_lid=0.14, lip_upper=0.12, mouth_width=0.13, cheek_width=0.12),
    # ---- 誓燈騎士: fair, chestnut hair, blue eyes; gentle and noble.
    "default_lampknight_f": F("f", "halfup", "hc_chestnut", "ec_sea", "sk_ivory", "soft", ov=dict(freckles=0.18, lips_rose=0.055),
                              cheek=0.13, eye_size=-0.12, lip_upper=0.15, lip_lower=0.16, nose_tip=0.11, mouth_corner=0.15, chin_point=0.08,
                              eye_spacing=-0.09, eye_lid=0.10, cheek_height=0.21, brow_height=0.09),
    "default_lampknight_m": F("m", "swept", "hc_chestnut", "ec_sea", "sk_ivory", "soft", ov=dict(stubble=0.25),
                              jaw_width=0.20, chin_proj=0.15, nose_bridge=0.21, cheek_height=0.20, mouth_corner=0.10, face_long=0.08,
                              eye_size=-0.12, eye_spacing=-0.08, eye_lid=0.08, brow_angle=-0.12, chin_width=0.12),
    # ---- 縛淵術士: pale, raven hair, violet eyes, pact marks; sharp.
    "default_pactbinder_m": F("m", "shoulder", "hc_raven", "ec_violet", "sk_ivory", "sword", beard="goatee", ov=dict(tattoo_runes=0.55, kohl=0.25, stubble=0.30),
                              face_long=0.18, cheek=-0.18, cheek_height=0.32, eye_tilt=0.17, chin_point=0.14, nose_bridge=0.18, brow_angle=0.02,
                              eye_size=-0.17, eye_lid=0.18, eye_spacing=-0.10, jaw_width=0.08, chin_proj=0.10),
    "default_pactbinder_f": F("f", "bob", "hc_raven", "ec_violet", "sk_porcelain", "thin", ov=dict(tattoo_runes=0.50, kohl=0.28, lips_dark=0.23),
                              eye_tilt=0.25, chin_point=0.16, cheek_height=0.32, nose_width=-0.08, lip_lower=0.15, jaw_width=-0.08, eye_size=-0.20,
                              eye_spacing=-0.14, eye_lid=0.18, lip_upper=0.13, nose_bridge=0.11),
}

EXTRA = {
    # id: (zh-TW name, sex, face)
    "m_noble": ("貴胄", "m", F("m", "swept", "hc_umber", "ec_storm", "sk_ivory", "soft", jaw_width=0.20, chin_len=0.12, nose_bridge=0.28, cheek_height=0.25, brow_angle=0.12)),
    "m_ranger": ("遊俠", "m", F("m", "halfup", "hc_chestnut", "ec_hazel", "sk_honey", "straight", beard="short", ov=dict(stubble=0.2),
                              face_long=0.15, eye_tilt=0.18, nose_len=0.12, cheek_width=-0.12, mouth_corner=0.15)),
    "m_veteran": ("老兵", "m", F("m", "buzz", "hc_iron", "ec_ash", "sk_wheat", "thick", beard="full", ov=dict(scar_cheek=0.7, wrinkles=0.5),
                               jaw_width=0.35, brow_height=-0.18, eye_depth=0.30, age=0.50, nose_width=0.18)),
    "m_youth": ("少年", "m", F("m", "crop", "hc_flax", "ec_sea", "sk_porcelain", "soft", ov=dict(freckles=0.35),
                             face_long=-0.18, eye_size=0.12, chin_len=-0.12, jaw_width=-0.22, lip_lower=0.14, age=-0.4)),
    "m_nomad": ("荒原人", "m", F("m", "ponytail", "hc_ink", "ec_umber", "sk_bronze", "thick", beard="goatee", ov=dict(paint_ash=0.5),
                               cheek_width=0.28, nose_bridge=0.22, eye_spacing=0.12, chin_width=0.18)),
    "m_monk": ("苦行者", "m", F("m", "none", "hc_ink", "ec_umber", "sk_umber", "straight", ov=dict(paint_ash=0.4),
                              face_long=0.22, cheek_height=0.32, eye_lid=0.18, lip_upper=-0.10, cheek=-0.15)),
    "m_ashen": ("灰燼之子", "m", F("m", "long", "hc_frost", "ec_ember", "sk_ebony", "sword", ov=dict(tattoo_runes=0.4),
                                 eye_size=0.12, eye_tilt=0.28, chin_point=0.22, ear_point=0.55, brow_angle=0.28)),
    "m_corsair": ("海寇", "m", F("m", "undercut", "hc_wine", "ec_jade", "sk_olive", "sword", beard="moustache", ov=dict(scar_brow=0.6, kohl=0.3),
                               jaw_width=0.15, eye_tilt=0.20, mouth_corner=0.18, nose_tip=-0.10)),
    "f_noble": ("貴女", "f", F("f", "bun", "hc_umber", "ec_storm", "sk_porcelain", "thin", ov=dict(lips_rose=0.5, blush=0.4),
                             eye_size=0.14, chin_point=0.22, jaw_width=-0.25, lip_upper=0.18, lip_lower=0.25, nose_width=-0.18)),
    "f_huntress": ("女獵手", "f", F("f", "braid", "hc_copper", "ec_hazel", "sk_honey", "soft", ov=dict(freckles=0.6, paint_claw=0.35),
                                 eye_tilt=0.28, cheek_height=0.28, face_long=0.08, nose_tip=0.18)),
    "f_warden": ("守望者", "f", F("f", "crop", "hc_ink", "ec_umber", "sk_wheat", "straight", ov=dict(scar_cheek=0.45),
                               jaw_width=0.12, brow_height=-0.10, eye_depth=0.18, mouth_width=0.10)),
    "f_seer": ("先知", "f", F("f", "long", "hc_frost", "ec_pale", "sk_ivory", "faint", ov=dict(tattoo_star=0.7, kohl=0.2),
                            eye_size=0.18, eye_spacing=0.12, face_long=0.18, ear_point=0.45, lip_lower=0.18)),
    "f_sunborn": ("日裔", "f", F("f", "wavy", "hc_ink", "ec_amber", "sk_umber", "soft", ov=dict(lips_rose=0.3),
                               cheek_width=0.18, lip_upper=0.30, lip_lower=0.30, nose_width=0.10, eye_size=0.10)),
    "f_valkyr": ("戰姬", "f", F("f", "halfup", "hc_ash_gold", "ec_sea", "sk_apricot", "soft", ov=dict(paint_band=0.45),
                              cheek_height=0.35, chin_len=0.12, nose_bridge=0.25, brow_angle=0.22)),
    "f_shade": ("影姝", "f", F("f", "undercut", "hc_raven", "ec_violet", "sk_ebony", "thin", ov=dict(kohl=0.5, lips_dark=0.5),
                             eye_tilt=0.35, eye_lid=0.20, chin_point=0.28, face_width=-0.18, mouth_corner=0.18)),
    "f_ember": ("燼紅", "f", F("f", "shoulder", "hc_wine", "ec_ember", "sk_ruddy", "soft", ov=dict(freckles=0.4, burn=0.3),
                             eye_size=0.15, lip_upper=0.20, lip_lower=0.20, cheek=0.10, nose_tip=0.15)),
}


def get(pid):
    if pid in DEFAULTS:
        return DEFAULTS[pid]
    if pid in EXTRA:
        return EXTRA[pid][2]
    raise KeyError(pid)


def all_presets():
    """[(id, zh name, sex, face)]"""
    out = []
    for pid, f in DEFAULTS.items():
        _, cls, sex = pid.split("_")
        out.append((pid, "%s（預設）" % CLASS_ZH[cls], sex, f))
    for pid, (zh, sex, f) in EXTRA.items():
        out.append((pid, zh, sex, f))
    return out
