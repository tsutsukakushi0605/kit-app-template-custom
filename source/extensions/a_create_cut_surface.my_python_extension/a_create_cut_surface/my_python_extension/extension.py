import omni.usd
from pxr import UsdGeom, Gf, UsdShade, Sdf


# =========================================================
# 超透明マテリアル
# =========================================================
def apply_ultra_transparent_material(stage, prim_path):

    prim = stage.GetPrimAtPath(prim_path)

    material_path = Sdf.Path("/World/Looks/UltraTransparentBoxMat")
    material = UsdShade.Material.Define(stage, material_path)

    shader_path = material_path.AppendPath("Shader")
    shader = UsdShade.Shader.Define(stage, shader_path)

    shader.CreateIdAttr("UsdPreviewSurface")

    # 色
    shader.CreateInput(
        "diffuseColor",
        Sdf.ValueTypeNames.Color3f
    ).Set((0.8, 0.9, 1.0))

    # 完全に近い透明
    shader.CreateInput(
        "opacity",
        Sdf.ValueTypeNames.Float
    ).Set(0.001)

    # 反射除去
    shader.CreateInput(
        "metallic",
        Sdf.ValueTypeNames.Float
    ).Set(0.0)

    shader.CreateInput(
        "roughness",
        Sdf.ValueTypeNames.Float
    ).Set(1.0)

    shader.CreateInput(
        "specularColor",
        Sdf.ValueTypeNames.Color3f
    ).Set((0.0, 0.0, 0.0))

    # コーティング除去
    try:
        shader.CreateInput(
            "clearcoat",
            Sdf.ValueTypeNames.Float
        ).Set(0.0)

        shader.CreateInput(
            "clearcoatRoughness",
            Sdf.ValueTypeNames.Float
        ).Set(1.0)
    except:
        pass

    # 屈折除去
    try:
        shader.CreateInput(
            "ior",
            Sdf.ValueTypeNames.Float
        ).Set(1.0)
    except:
        pass

    material.CreateSurfaceOutput().ConnectToSource(
        shader.ConnectableAPI(),
        "surface"
    )

    UsdShade.MaterialBindingAPI(prim).Bind(material)


# =========================================================
# ThinBox生成
# =========================================================
def main():

    stage = omni.usd.get_context().get_stage()

    if not stage:
        print("USD Stage が開かれていません。")
        return

    shape_path = "/World/ThinBox"

    # 既存削除
    if stage.GetPrimAtPath(shape_path).IsValid():
        stage.RemovePrim(shape_path)

    # Cube生成
    cube = UsdGeom.Cube.Define(stage, shape_path)
    cube.CreateSizeAttr(1)

    # 薄い切断板
    scale = Gf.Vec3f(
        1000,
        500,
        1
    )

    xform = UsdGeom.XformCommonAPI(cube)

    xform.SetScale(scale)

    xform.SetTranslate(
        Gf.Vec3d(
            100,
            100,
            100
        )
    )

    # 超透明マテリアル
    apply_ultra_transparent_material(
        stage,
        shape_path
    )

    print("ThinBox生成完了")


# =========================================================
# 実行
# =========================================================
main()