"""Render motion demonstrations in Blender using a reviewed scene and CC0 models.

Blender --background SCENE --python scripts/creative_preset_motion_render.py --
    --output OUTPUT --models MODEL_DIRECTORY --plan PLAN [--draft]
All filesystem locations are resolved by the calling application via data_root.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


def smooth(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def look_at(camera, target, roll=0.0):
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.rotation_euler.rotate_axis('Z', roll)


def box(name, location, size, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    bevel = obj.modifiers.new('Soft edges', 'BEVEL')
    bevel.width = 0.025
    bevel.segments = 2
    return obj


def load_character(path):
    old_root = bpy.data.objects.get('Character staging root')
    if old_root:
        for obj in list(old_root.children_recursive) + [old_root]:
            bpy.data.objects.remove(obj, do_unlink=True)
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    parts = set(bpy.context.scene.objects) - before
    root = bpy.data.objects.new('Character staging root', None)
    bpy.context.collection.objects.link(root)
    for obj in parts:
        if obj.parent not in parts:
            obj.parent = root
            obj.matrix_parent_inverse = Matrix.Identity(4)
    root.location = (0, 0.55, 0)
    armature = next(obj for obj in parts if obj.type == 'ARMATURE')
    # The exports contain Idle only. Locomotion is posed explicitly below.
    idle = armature.animation_data.action if armature.animation_data else None
    return root, armature, idle


def pose_walk(armature, t, running=False):
    phase = t * 4 * (2.1 if running else 1.45) * math.tau
    amplitude = 0.72 if running else 0.42
    for side, offset in [('Left', 0), ('Right', math.pi)]:
        swing = math.sin(phase + offset)
        rotations = {
            side + 'UpLeg': amplitude * swing,
            side + 'Leg': -max(0, -swing) * (1.15 if running else 0.68),
            side + 'Foot': -0.15 * swing,
            side + 'Arm': -0.65 * swing,
            side + 'ForeArm': -0.85 if running else -0.20,
        }
        for name, rotation in rotations.items():
            bone = armature.pose.bones.get(name)
            if bone:
                bone.rotation_mode = 'XYZ'
                bone.rotation_euler.x = rotation
        upper_arm = armature.pose.bones.get(side + 'Arm')
        if upper_arm:
            upper_arm.rotation_euler.z = -0.55 if side == 'Left' else 0.55
    hips = armature.pose.bones.get('Hips')
    if hips:
        hips.location.y = 0.018 * abs(math.sin(phase))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--models', type=Path, required=True)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--draft', action='store_true')
    parser.add_argument('--only', default='')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    plan = json.loads(args.plan.read_text())
    scene = bpy.context.scene
    camera = scene.camera
    scene.render.resolution_x = 640
    scene.render.resolution_y = 360
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.fps = 20
    scene.eevee.taa_render_samples = 24
    camera.data.clip_start = 0.05
    # Dedicated, clearly visible foreground props for reveal, pass-by and rack focus.
    brass = bpy.data.materials.get('Muted brass trim')
    wood = bpy.data.materials.get('Dark stained oak')
    wall = bpy.data.materials.get('CC0 worn plaster, sandstone tint') or wood
    box('Motion back facade', (0, -12.0, 4), (6.6, 0.35, 8), wall)
    for side in (-1, 1):
        box('Motion extended side facade', (side * 3.24, -7.0, 4.0), (0.52, 10.5, 8.0), wall)
    foreground = [
        box('Motion foreground brass column', (-0.68, -1.0, 1.1), (0.16, 0.16, 2.2), brass),
        box('Motion foreground pedestal', (-0.68, -1.0, 0.70), (0.60, 0.60, 0.12), wood),
    ]
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.19, location=(-0.68, -1.0, 1.4))
    ornament = bpy.context.object
    ornament.name = 'Motion focus foreground ornament'
    ornament.data.materials.append(brass)
    foreground.append(ornament)
    # Freestanding portal has a real opening, with a continuous sightline beyond it.
    portal = [
        box('Motion portal left', (-1.15, -0.7, 1.4), (0.18, 0.35, 2.8), brass),
        box('Motion portal right', (1.15, -0.7, 1.4), (0.18, 0.35, 2.8), brass),
        box('Motion portal top', (0, -0.7, 2.8), (2.48, 0.35, 0.18), wood),
    ]
    current_group = None
    selected_ids = set(args.only.split(',')) if args.only else None
    for entry in plan['entries']:
        movement = entry['movement']
        if selected_ids and movement not in selected_ids:
            continue
        if current_group != entry['modelGroup']:
            current_group = entry['modelGroup']
            root, armature, idle = load_character(args.models / plan['models'][current_group])
        walking = movement in ('follow-behind', 'front-tracking', 'side-tracking', 'chase', 'steadicam', 'body-mounted')
        if walking:
            armature.animation_data_clear()
        elif idle:
            armature.animation_data_create()
            armature.animation_data.action = idle
        folder = args.output / 'frames' / movement
        folder.mkdir(parents=True, exist_ok=True)
        camera.animation_data_clear()
        camera.data.animation_data_clear()
        root.animation_data_clear()
        frame_indices = [0, 20, 40, 60, 79] if args.draft else range(80)
        for obj in foreground:
            obj.hide_render = movement not in ('slider-reveal', 'pass-by', 'rack-focus-near-far', 'rack-focus-far-near')
        for obj in portal:
            obj.hide_render = movement not in ('fly-through', 'fpv-flight', 'pov-walk')
        trajectory = []
        for i in frame_indices:
            scene.frame_set(i + 1)
            t = i / 79
            eased = smooth(t)
            root.location = (0, 0.55, 0)
            root.rotation_euler = (0, 0, 0)
            if walking:
                for bone in armature.pose.bones:
                    bone.matrix_basis = Matrix.Identity(4)
            camera.location = (0, -2.45, 1.42)
            camera.data.lens = 50
            camera.data.dof.use_dof = False
            target = Vector((0, 0.55, 1.28))
            roll = 0.0
            if movement in ('pan-left', 'pan-right', 'whip-pan-left', 'whip-pan-right'):
                direction = -1 if movement.endswith('left') else 1
                whip = movement.startswith('whip')
                if whip:
                    progress = smooth((t - 0.38) / 0.10)
                    angle = direction * math.radians(120) * progress
                else:
                    angle = direction * math.radians(70) * (eased - 0.5)
                target = camera.location + Vector((3 * math.sin(angle), 3 * math.cos(angle), -0.2))
            elif movement in ('tilt-up', 'tilt-down'):
                direction = 1 if movement == 'tilt-up' else -1
                angle = direction * math.radians(50) * (eased - 0.5)
                target = camera.location + Vector((0, 3 * math.cos(angle), 3 * math.sin(angle)))
            elif movement.startswith('roll-'):
                roll = (1 if movement == 'roll-clockwise' else -1) * math.tau * eased
            elif movement in ('dolly-in', 'dolly-out', 'fast-dolly-in', 'fast-dolly-out'):
                progress = smooth((t - 0.12) / 0.17) if movement.startswith('fast') else eased
                if movement.endswith('out'):
                    progress = 1 - progress
                distance = 5.4 - 3.2 * progress
                camera.location.y = 0.55 - distance
                target.z = 1.00 + 0.40 * progress
            elif movement in ('truck-left', 'truck-right'):
                camera.location.x = (-1 if movement.endswith('left') else 1) * (eased - 0.5) * 3.0
                target = camera.location + Vector((0, 3, -0.20))
            elif movement in ('pedestal-up', 'pedestal-down', 'crane-up', 'crane-down', 'drone-rise-reveal'):
                progress = 1 - eased if movement.endswith('down') else eased
                rise = 4.8 if movement.startswith('drone') else 2.5 if movement.startswith('crane') else 1.0
                camera.location.z = 0.8 + rise * progress
            elif movement in ('slider-reveal', 'pass-by'):
                if movement == 'slider-reveal':
                    camera.location.x = -1.44 + 1.59 * eased
                else:
                    camera.location = (-1.6 + 3.2 * eased, -2.45, 1.42)
                    target = camera.location + Vector((0, 3.0, -0.2))
            elif movement.startswith(('arc-', 'orbit-')) or movement == 'spiral-up':
                if movement.startswith('arc-'):
                    angle = (-1 if movement.endswith('left') else 1) * math.radians(100) * (eased - 0.5)
                else:
                    total = math.pi if '180' in movement else math.tau
                    direction = -1 if movement.endswith('ccw') else 1
                    angle = direction * total * eased
                radius = 2.05
                camera.location = (math.sin(angle) * radius, 0.55 - math.cos(angle) * radius,
                                   1.38 + (3.4 * eased if movement == 'spiral-up' else 0))
                camera.data.lens = 38
                if movement == 'spiral-up':
                    camera.data.lens = 38 + 13 * eased
            elif movement in ('zoom-in', 'zoom-out', 'crash-zoom-in', 'crash-zoom-out'):
                progress = smooth((t - 0.35) / 0.10) if movement.startswith('crash') else eased
                if movement.endswith('out'):
                    progress = 1 - progress
                camera.data.lens = 26 + 32 * progress
                target.z = 1.36
            elif movement.startswith('rack-focus-'):
                camera.location = (-0.35, -3.35, 1.38)
                target = Vector((-0.15, 0.55, 1.32))
                camera.data.lens = 65
                camera.data.dof.use_dof = True
                camera.data.dof.aperture_fstop = 0.65
                near = (Vector((-0.68, -1.0, 1.3)) - camera.location).length
                far = (Vector((0, 0.55, 1.4)) - camera.location).length
                progress = smooth((t - 0.18) / 0.55)
                if movement.endswith('far-near'):
                    progress = 1 - progress
                camera.data.dof.focus_distance = near + (far - near) * progress
            elif movement.startswith('dolly-zoom-'):
                progress = eased if movement.endswith('in') else 1 - eased
                distance = 5.6 - 3.85 * progress
                camera.location = (0, 0.55 - distance, 1.30)
                target.z = 1.30
                camera.data.lens = distance * 16
            elif movement in ('follow-behind', 'front-tracking', 'side-tracking', 'chase', 'steadicam', 'body-mounted'):
                running = movement == 'chase'
                root.location.y = -1.5 + (7.6 if running else 4.8) * t
                root.rotation_euler.z = math.pi
                pose_walk(armature, t, running)
                target = root.location + Vector((0, 0, 1.28))
                if movement == 'side-tracking':
                    camera.location = root.location + Vector((2.1, -0.55, 1.42))
                    camera.data.lens = 38
                elif movement in ('front-tracking', 'body-mounted'):
                    distance = 1.2 if movement == 'body-mounted' else 3.0
                    camera.location = root.location + Vector((0, distance, 1.35))
                    if movement == 'body-mounted':
                        camera.data.lens = 28
                else:
                    camera.location = root.location + Vector((0.3 * math.sin(t * 14) if running else 0, -3, 1.35))
            elif movement == 'handheld':
                camera.location.x += 0.10 * math.sin(t * math.tau * 4.5)
                camera.location.z += 0.065 * math.sin(t * math.tau * 6)
                roll = 0.025 * math.sin(t * 37)
            elif movement in ('drone-forward', 'drone-backward'):
                progress = eased if movement.endswith('forward') else 1 - eased
                camera.location = (0.4, -6.8 + 6.0 * progress, 4.8 - 1.4 * progress)
                camera.data.lens = 28
            elif movement in ('fpv-flight', 'fly-through', 'pov-walk'):
                root.location = (1.65, 3.0, 0)
                if movement == 'fpv-flight':
                    # Banked S-curve, descend through the portal, then climb past the subject.
                    camera.location = (0.80 * math.sin(t * math.tau), -5.0 + 12.0 * t,
                                       1.35 + 1.4 * (1 - smooth(t / 0.4)) + 1.2 * smooth((t - 0.65) / 0.35))
                    roll = -0.48 * math.cos(t * math.tau)
                    target = camera.location + Vector((0.8 * math.cos(t * math.tau), 2.6, -0.15))
                elif movement == 'fly-through':
                    camera.location = (0.20, -4.5 + 9.0 * eased, 1.45)
                    target = camera.location + Vector((0, 4, 0))
                else:
                    camera.location = (0.06 * math.sin(t * 30), -3.6 + 5.6 * t, 1.62 + 0.045 * math.sin(t * 38))
                    target = camera.location + Vector((0, 4, -0.12))
                    roll = 0.012 * math.sin(t * 38 + math.pi)
                camera.data.lens = 23 if movement == 'fpv-flight' else 28
            look_at(camera, target, roll)
            trajectory.append({'frame': i, 'camera': list(camera.location), 'target': list(target),
                               'lens': camera.data.lens, 'subject': list(root.location),
                               'focusDistance': camera.data.dof.focus_distance,
                               'roll': roll})
            scene.render.filepath = str(folder / f'frame_{i:03d}.png')
            bpy.ops.render.render(write_still=True)
            print(f'MOTION_FRAME {movement} {i + 1}/80', flush=True)
        (folder / 'trajectory.json').write_text(json.dumps(trajectory, indent=2))
        print(f'MOTION_DONE {movement}', flush=True)


if __name__ == '__main__':
    main()
