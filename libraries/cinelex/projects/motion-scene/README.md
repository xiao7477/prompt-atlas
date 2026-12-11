# CineLex 运镜与封面三维工程

以下 Blender 场景可直接打开继续修改机位、光线或角色。

| 场景 | 文件 |
| --- | --- |
| 批量运镜基础场景 | [motion-scene-v2.blend](../../assets/creative-presets/motion-v1/batch-v1/motion-scene-v2.blend) |
| 街景样例场景 | [motion-scene-v2.blend](../../assets/creative-presets/motion-v1/review-samples-v2/motion-scene-v2.blend) |
| 调整后的样例场景 | [motion-scene-v2.blend](../../assets/creative-presets/motion-v1/review-samples-v3/motion-scene-v2.blend) |

[原场景迁移验证](../../docs/blender-migration-verification.json)记录三份场景的内嵌图片和外部链接库数量。工程目录含生成场景使用的贴图、HDRI、glTF 道具与依赖文件。[角色模型目录](../../assets/creative-presets/motion-v1/model-assets/ara3d/exports/)包含 Detective 和批量渲染使用的三种角色。

在 `libraries/cinelex` 目录运行以下命令，可从原始资产重新生成并渲染静帧。

```sh
MOTION_RENDER_OUTPUT="$PWD/outputs/motion-scene" \
MOTION_STILL_OUTPUT="$PWD/outputs/motion-scene/preview.png" \
blender --background --python projects/motion-scene/render_motion.py
```

基于已保存场景试渲染一项运镜。

```sh
blender --background assets/creative-presets/motion-v1/batch-v1/motion-scene-v2.blend \
  --python scripts/creative_preset_motion_render.py -- \
  --models assets/creative-presets/motion-v1/model-assets/ara3d/exports/persona-v2 \
  --plan assets/creative-presets/motion-v1/batch-v2/motion-batch-plan.json \
  --output outputs/motion-preview --only dolly-in --draft
```

## 素材来源

- 角色由 Ara 3D Gen 导出，使用 MakeHuman CC0 角色数据。动作数据来源见 Ara 说明。 [Ara 条款](https://ara3dgen.com/terms/)
- 环境使用 Poly Haven 的 Modern Evening Street、Cobblestone Floor 05、Worn Plaster Wall、Street Lamp 01 与 Potted Plant 01。 [Poly Haven CC0 许可](https://polyhaven.com/license)
