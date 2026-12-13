"""Soulbinder roster. Scale is applied by MinionArt and the review camera only."""
SPECS = {}


def summon(role, color, poses, note, *, scale=1., thick=1.24, jaw=9, props=None,
           parts=(), weapons=(), looks=None, dress=None, drop=(), skull=True):
    bone = dict(color=(.54, .462, .327), stain=(.165, .105, .054),
                dirt=(.075, .049, .029), dirt_hi=.46, crack=18., crack_amt=.57, blotch=8.)
    materials = dict(bone=bone, socket=['flat', 'bone', dict(color=(.016, .009, .006), rough=.86)], eye=dict(strength=2.2), glow=dict(strength=2.6))
    for name, value in (looks or {}).items():
        if name == 'bone':
            bone.update(value)
        else:
            materials[name] = value
    SPECS['mon_sb_' + role] = dict(
        family='soulbinder', scale=scale, poses=poses, script='sb_colossi' if role.startswith('golem_') else 'sb_retinue',
        body=dict(type='skeleton', thick=thick, jaw=jaw, drop=drop, skull=skull),
        props=props or {}, parts=parts, weapons=weapons, emis=color, looks=materials, dress=dress or {},
        notes=note)


summon('raider', (.34, .89, .69), ['Sword_Idle:0.3', 'Sword_Attack:0.44', 'Sprint_Loop:0.3'],
       'Grave robber. Paired ring knives, split shoulder hide, waist hitch and a single bound shin.',
       thick=1.13, jaw=16, props=dict(hunch=10, head_roll=-6),
       parts=[dict(p='bracer', look='wraps_h', side='l', r=.041, t0=.18, t1=.84),
              dict(p='bracer', look='wraps', bone='calf', side='r', r=.031, t0=.41),
              dict(p='pauldron', look='hide', side='r', spike=False, scale=.82, lames=1)],
       weapons=[dict(w='dagger', length=.459, bend=-72, look='blade', name='fang_r'),
                dict(w='dagger', hand='l', length=.395, bend=102, look='steel', name='fang_l')])

summon('guard', (.31, .74, .92), 'shield',
       'Pall guard. Iron-bound oak lid, grave brass, kettle hat, sword and faded madder.',
       thick=1.34, jaw=4, props=dict(chest=1.06, head_pitch=-4),
       parts=[dict(p='kettle_cap', look='iron', z=1.744, tilt=(3, -4)),
              dict(p='pauldron', look='iron', side='r', spike=False, lames=2),
              dict(p='bracer', side='both', r=.043, look='strap')],
       weapons=[dict(w='sword', length=.56, width=1.18, notched=False, hilt='brass'),
                dict(w='shield', name='lid', shape='coffin', wd=.54, ht=.99, th=.036,
                     offset=(-.093, .015), rim='iron', boss=False, cross=True)],
       looks=dict(wood=dict(color=(.135, .069, .032))))

summon('reaper', (.61, .43, 1.), 'heavy',
       'The gleaner. Ash veil, curved harvest iron with a fluted spine, iron gorget.',
       scale=1.2, thick=1.42, jaw=19, props=dict(hunch=13, chest=1.09, head_up=1.35),
       parts=[dict(p='capelet', look='rag', z_top=1.558, z_bot=1.4, r_top=(.069, .071), r_bot=(.297, .167)),
              dict(p='cape', width=.41, length=.94, rag=.38, holes=.18, seed=13),
              dict(p='collar', look='iron', w=.042, r=.055, cy=.006),
              dict(p='bracer', side='both', r=.045, look='iron')],
       looks=dict(bone=dict(color=(.395, .336, .257), stain=(.094, .069, .045)),
                  rag=dict(color=(.049, .039, .055)), blade=dict(amount=.32, rough=.31)))

summon('mage_shadow', (.56, .155, 1.), 'caster',
       'Eclipse reader. Split violet pall and a veiled black sun on the casting hand.',
       thick=1.14, jaw=7, props=dict(head_pitch=-5, head_turn=4),
       parts=[dict(p='hood', style='rag', void=False, n=24, tail=.21, rag=.023, seed=5),
              dict(p='capelet', look='hood', z_bot=1.31, r_bot=(.329, .192), rag=.095, seed=7),
              dict(p='cape', look='rag', width=.4, length=1.19, tatter=.34, holes=.22, rag=.26)],
       looks=dict(hood=dict(color=(.068, .027, .106), dirt=(.018, .011, .021)),
                  rag=dict(color=(.047, .022, .074), dirt=(.021, .015, .019)),
                  eclipse=['glass', 'rock', dict(color=(.009, .003, .016), band=(.055, .013, .09), rough=.16)]))

summon('mage_frost', (.095, .61, 1.), 'caster',
       'Rime cantor. Spalled ice diadem, glacier splinters on the collar and a split prism.',
       jaw=12, dress=dict(frost=.79), props=dict(head_roll=5),
       looks=dict(bone=dict(color=(.45, .495, .495), stain=(.129, .146, .164), rime=.77),
                  rag=dict(color=(.034, .079, .115), frost_amt=.38),
                  silver=dict(_nodress=True)),
       parts=[dict(p='crystals', bone='clavicle_l', at=(.157, .012, 1.455), axis=(.72, .16, 1),
                   h=(.074, .196), seed=41, count=7),
              dict(p='crystals', bone='clavicle_r', at=(-.135, -.018, 1.45), axis=(-.72, .24, 1),
                   h=(.058, .116), seed=28, count=5, look='ice2'),
              dict(p='icicles', bone='spine_03', a=(-.094, -.094, 1.30), b=(.083, -.103, 1.30),
                   count=7, length=.097, seed=12)])

summon('mage_bone', (.99, .695, .28), ['Idle_Loop:0.3', 'OverhandThrow:0.37', 'Walk_Loop:0.3'],
       'Marrow augur. Overlapping scapular tiles over a linen stole and a barbed bone spindle.',
       thick=1.21, jaw=14, props=dict(hunch=6),
       parts=[dict(p='capelet', look='rag', r_top=(.074, .077), r_bot=(.237, .136), z_bot=1.337),
              dict(p='bracer', side='r', look='wraps_h', r=.04)],
       looks=dict(rag=dict(color=(.102, .052, .031)), bone=dict(color=(.62, .545, .401))))

# Stagger the footprint in the sculpt. Keep joints and animation tracks at UAL rest.
STANCE = {'thigh_l': dict(move=(.041, -.022, 0)), 'thigh_r': dict(move=(-.041, .022, 0))}
HEAVY = ['Idle_Loop:0.3', 'Sword_Heavy_Combo:0.46', 'Walk_Loop:0.3']
summon('golem_bone', (.32, .78, .55), HEAVY,
       'Ossuary. Interlocked thoraces, skull-capped joints, bound long bones and a dentate scapula.',
       scale=1.49, thick=1.65, jaw=22,
       drop=['pelvis', 'spine_01', 'spine_02', 'spine_03', 'hands', 'feet', 'thighs', 'calves', 'upperarms', 'forearms'],
       props=dict(hunch=9, head=1.12, head_up=1.4, shoulders=1.23, pose=STANCE),
       looks=dict(bone=dict(color=(.514, .428, .305), stain=(.137, .096, .061), grime_amt=.82),
                  horn=dict(color=(.302, .266, .223), stain=(.097, .067, .045), dirt_hi=.6, dirt_lo=.03),
                  tooth=dict(color=(.697, .597, .424), stain=(.233, .143, .071), crack_amt=.53),
                  rope=dict(color=(.17, .091, .044), dirt=(.043, .025, .019), stain_amt=.86),
                  binding=['leather', 'leather', dict(color=(.079, .034, .017), scuff=.69)],
                  glow=dict(strength=1.76, mottle=.8)))

summon('golem_blood', (.94, .112, .017), HEAVY,
       'Blood revenant. Ruptured thorax, slumped clot mantle, marrow spurs and trailing sinews.',
       scale=1.52, thick=1.5, jaw=18, drop=['torso', 'hands', 'feet', 'upperarms', 'forearms', 'thighs', 'calves'],
       props=dict(hunch=21, head_up=1.56, shoulders=1.19, pose=STANCE),
       looks=dict(bone=dict(color=(.43, .301, .204), stain=(.14, .034, .018), grime=(.061, .01, .004)),
                  clot=['sb_coagulum', 'skin', dict(grime_amt=.09)],
                  tear=['sb_coagulum', 'skin', dict(fresh=True, grime_amt=.04)],
                  tendon=['sb_coagulum', 'skin', dict(fresh=True, tendon=True, grime_amt=.08)],
                  claw=dict(color=(.07, .016, .012), stain=(.018, .006, .004), crack_amt=.63)))

summon('golem_iron', (1., .197, .016), 'brute',
       'Cinderbound. Chain-hung bloom iron, broken furnace mask and leaking slag beneath torn plates.',
       scale=1.54, skull=False, drop=['torso', 'neck', 'head', 'upperarms', 'forearms', 'hands', 'thighs', 'calves', 'feet'],
       props=dict(pose=STANCE),
       dress=dict(soot=.48),
       looks=dict(iron=dict(color=(.146, .138, .12), amount=.62, rust=(.181, .06, .022),
                            rust2=(.052, .022, .015), edge=.82, rough=.5, hammer=18.),
                  rust=dict(color=(.112, .103, .084), amount=.83, rough=.66, hammer=12.,
                            rust=(.224, .077, .024), rust2=(.061, .022, .01)),
                  cinder=['sb_cinder', 'rock', dict(color=(.029, .024, .02), ash=(.103, .088, .061),
                                             heat=(.56, .072, .006), heat_amt=.54, scale=10., crack_w=.042, bump=.68)],
                  weld=['emis', 'emis', dict(emit=(1., .133, .009), strength=3.2, crust=.9, scale=23., mottle=.8)],
                  fire=['emis', 'emis', dict(emit=(1., .306, .027), strength=3.2, crust=.39, scale=17., mottle=.63)]))
