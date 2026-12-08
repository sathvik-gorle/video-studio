# Blender (background) converter for Microsoft Rocketbox avatars and animations (MIT) -> GLB for the ps2real runtime.
# Run by engine/ps2assets/build.py, never by the video pipeline:
#   blender -b --factory-startup --python blender_rocketbox.py -- avatar <in.fbx> <texdir> <out.glb>
#   blender -b --factory-startup --python blender_rocketbox.py -- anims <out.glb> <name=in.fbx> ...
# avatar: keeps the 80-bone Bip01 skeleton, one skinned mesh, three materials (body, head, opacity = hair/lashes with alpha),
#         ~30 of the facial shape keys (15 Oculus visemes + blink/brow/smile/jaw), base-colour textures only (pre-shrunk JPG/PNG in texdir).
# anims:  one armature carrying every clip as an NLA track (clip name = track name), no mesh.
import sys
import os
import bpy

KEEP_KEYS = {'AA_VI_00_Sil', 'AA_VI_01_PP', 'AA_VI_02_FF', 'AA_VI_03_TH', 'AA_VI_04_DD', 'AA_VI_05_KK', 'AA_VI_06_CH', 'AA_VI_07_SS',
             'AA_VI_08_nn', 'AA_VI_09_RR', 'AA_VI_10_aa', 'AA_VI_11_E', 'AA_VI_12_I', 'AA_VI_13_O', 'AA_VI_14_U',
             'AK_01_BrowDownLeft', 'AK_02_BrowDownRight', 'AK_03_BrowInnerUp', 'AK_04_BrowOuterUpLeft', 'AK_05_BrowOuterUpRight',
             'AK_09_EyeBlinkLeft', 'AK_10_EyeBlinkRight', 'AK_19_EyeSquintLeft', 'AK_20_EyeSquintRight', 'AK_21_EyeWideLeft', 'AK_22_EyeWideRight',
             'AK_25_JawOpen', 'AK_30_MouthFrownLeft', 'AK_31_MouthFrownRight', 'AK_44_MouthSmileLeft', 'AK_45_MouthSmileRight', 'AK_38_MouthPucker'}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path, use_anim=True, ignore_leaf_bones=False, automatic_bone_orientation=False)
    return [o for o in bpy.data.objects if o not in before]


def avatar(src, texdir, out):
    reset()
    objs = imp(src)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    for o in objs:
        if o.type == 'ARMATURE':
            o.animation_data_clear()
    mesh = [o for o in objs if o.type == 'MESH']
    assert len(mesh) == 1, f'expected one mesh, got {len(mesh)}'
    me = mesh[0].data
    if me.shape_keys:
        for kb in list(me.shape_keys.key_blocks)[1:]:
            if kb.name not in KEEP_KEYS:
                mesh[0].shape_key_remove(kb)
    for m in me.materials:
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        for n in list(nt.nodes):
            if n.type in ('NORMAL_MAP', 'TEX_IMAGE', 'BUMP'):
                nt.nodes.remove(n)
        nm = m.name.lower()
        part = 'glasses' if 'glasses' in nm else nm.split('_')[-1].split('.')[0]   # body | head | opacity | glasses
        cut = part in ('opacity', 'glasses')
        f = os.path.join(texdir, f'{part}.{"png" if cut else "jpg"}')
        if not os.path.exists(f):
            f = os.path.join(texdir, 'opacity.png' if cut else 'body.jpg')
        img = bpy.data.images.load(f)
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = img
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        if cut:
            nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
            try:
                m.surface_render_method = 'DITHERED'
            except Exception:
                pass
            m.blend_method = 'CLIP' if hasattr(m, 'blend_method') else None
        bsdf.inputs['Roughness'].default_value = .8
        bsdf.inputs['Metallic'].default_value = 0
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = .2
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_image_format='AUTO', export_animations=False,
                              export_morph=True, export_morph_normal=False, export_skins=True, export_yup=True,
                              export_apply=False, export_texcoords=True, export_normals=True, export_materials='EXPORT',
                              export_cameras=False, export_lights=False)


def anims(out, pairs):
    reset()
    base = None
    for pair in pairs:
        name, src = pair.split('=', 1)
        objs = imp(src)
        arm = next(o for o in objs if o.type == 'ARMATURE')
        act = arm.animation_data.action if arm.animation_data else None
        assert act is not None, f'no action in {src}'
        act.name = name
        act.use_fake_user = True
        # rotations for every bone; translation only for the pelvis (the root); no scale keys (smaller, and safe on other skeletons)
        fcs = act.fcurves if hasattr(act, 'fcurves') and act.fcurves is not None else None
        if fcs is None:   # Blender 4.4+ slotted actions: layers -> strips -> channelbags
            fcs = [fc for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]
            owners = {fc: cb for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves}
        else:
            owners = {fc: act for fc in fcs}
        for fc in list(fcs):
            dp = fc.data_path
            if dp.endswith('.scale') or (dp.endswith('.location') and 'Pelvis' not in dp):
                owners[fc].fcurves.remove(fc)
        if base is None:
            base = arm
            base.name = 'Bip01'
        else:
            arm.animation_data.action = None
        for o in objs:
            if o is not base:
                bpy.data.objects.remove(o, do_unlink=True)
        if base.animation_data is None:
            base.animation_data_create()
        base.animation_data.action = None
        tr = base.animation_data.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, int(act.frame_range[0]), act)
        st.name = name
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_animations=True, export_animation_mode='NLA_TRACKS',
                              export_force_sampling=True, export_frame_step=2, export_skins=True, export_yup=True, export_morph=False,
                              export_materials='NONE', export_cameras=False, export_lights=False, export_optimize_animation_size=True)


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]
    if a[0] == 'avatar':
        avatar(a[1], a[2], a[3])
    elif a[0] == 'anims':
        anims(a[1], [x for x in a[2:] if not x.startswith('--')])
    else:
        raise SystemExit('usage: avatar <fbx> <texdir> <out.glb> | anims <out.glb> name=fbx ...')
