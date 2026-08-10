import omni
import omni.ext
import omni.usd
from pxr import UsdGeom, Gf

# XformableにTranslate（移動）オペレーションをセットまたは追加する関数
def set_or_add_translate_op(xformable, value):
    ops = xformable.GetOrderedXformOps()
    translate_op = None
    for op in ops:
        if op.GetOpType() == UsdGeom.XformOp.TypeTranslate:
            translate_op = op
            break
    if translate_op is None:
        translate_op = xformable.AddTranslateOp()
    translate_op.Set(value)

# XformableにRotateXYZ（回転）オペレーションをセットまたは追加する関数
def set_or_add_rotate_op(xformable, value):
    ops = xformable.GetOrderedXformOps()
    rotate_op = None
    for op in ops:
        if op.GetOpType() == UsdGeom.XformOp.TypeRotateXYZ:
            rotate_op = op
            break
    if rotate_op is None:
        rotate_op = xformable.AddRotateXYZOp()
    rotate_op.Set(value)

# Omniverse Extensionクラス
class OverlapPolyCameraExtension(omni.ext.IExt):
    def on_startup(self):
        print("[OverlapPolyCameraExtension] Startup")
        stage = omni.usd.get_context().get_stage()
        camera_path = "/World/OverlapPolyCamera"

        # カメラPrimを作成
        camera = UsdGeom.Camera.Define(stage, camera_path)
        xform = UsdGeom.Xformable(camera)
        cam_pos = Gf.Vec3d(0, -1000, 900)                 # カメラ位置
        set_or_add_translate_op(xform, cam_pos)           # カメラ位置をセット
        set_or_add_rotate_op(xform, Gf.Vec3f(0, 0, 0))  # カメラ回転（+Z方向）

        print("OverlapPolyカメラを(0, -1000, 900)に+Z方向に作成しました。")
