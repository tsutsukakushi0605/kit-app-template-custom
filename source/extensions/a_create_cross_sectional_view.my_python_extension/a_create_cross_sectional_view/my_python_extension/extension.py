# 必要なライブラリのインポート
import omni.usd                      # Omniverse USD操作用
from pxr import UsdGeom, Gf          # USDのジオメトリAPI・ベクトル型
import numpy as np                   # 数値計算ライブラリ
import trimesh                       # 三次元メッシュ操作・ブーリアン演算

# メイン処理：2つの3Dメッシュの交差を計算し、交差部分を新たなUSD Meshとして配置する
def main():
    # 現在アクティブなUSDステージを取得
    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("USD Stage が開かれていません。")
        return

    # 直方体（薄い箱: ThinBox）プリムの取得
    thinbox_path = "/World/ThinBox"
    thinbox_prim = stage.GetPrimAtPath(thinbox_path)
    if not thinbox_prim.IsValid():
        # ThinBoxがシーンに存在しなければ処理中断
        return

    # 合成された任意形状（Result）プリムの取得
    shape_path = "/World/Result"
    shape_prim = stage.GetPrimAtPath(shape_path)
    if not shape_prim.IsValid():
        # Resultがシーンに存在しなければ処理中断
        return

    # それぞれのプリム（USD）からtrimesh形式メッシュを作成
    meshA = get_prim_mesh(shape_prim)
    meshB = get_prim_mesh(thinbox_prim)

    try:
        # 2つのメッシュの交差部分を「trimesh」のブーリアン積で計算
        overlap = trimesh.boolean.intersection([meshA, meshB])
    except Exception as e:
        # 失敗時はメッセージ表示し終了
        print("交差計算に失敗:", e)
        return

    # 交差結果（overlap）が空なら古い交差多面体を消去
    overlap_path = "/World/OverlapPoly"
    if overlap.is_empty:
        #print("重なり部分はありません。")
        overlap_prim = stage.GetPrimAtPath(overlap_path)
        if overlap_prim and overlap_prim.IsValid():
            stage.RemovePrim(overlap_path)
            print("以前の重なり多面体を削除しました。")
        return

    # 交差多面体の重心（バウンディングボックスの中心）を取得
    center = overlap.vertices.mean(axis=0)

    # ThinBoxのプリムから回転成分の行列を取得＆逆行列を算出
    _, _, R_thinbox = get_prim_transform(thinbox_prim)
    inv_R = np.linalg.inv(R_thinbox)

    # 交差形状を原点中心＆軸揃えする（ThinBox回転の逆を掛ける）
    fixed_vertices = np.dot(overlap.vertices - center, inv_R.T)

    # 新しいOverlapPoly MeshとしてUSDステージに配置（Y: -1000, Z: 400に移動）
    create_mesh_prim(fixed_vertices, overlap.faces, overlap_path, translate=Gf.Vec3d(0, -1000, 400))

    #-----色を変える-----------------------------------------------------------------------------------------
    from pxr import UsdShade, Sdf

    #Materialの作成
    material_path = Sdf.Path("/World/Looks/PreviewMaterial")
    material = UsdShade.Material.Define(stage, material_path)

    #Shader（UsdPreviewSurface）の作成
    shader_path = material_path.AppendPath("Shader")
    shader = UsdShade.Shader.Define(stage, shader_path)
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set((0.0, 0.0, 1.0))  # 赤色(RGB)
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.5)
    shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.0)

    #MaterialとShaderを接続
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")

    #/World/Result MeshにMaterialをバインド
    from pxr import Usd
    result_prim = stage.GetPrimAtPath("/World/OverlapPoly")
    UsdShade.MaterialBindingAPI(result_prim).Bind(material)

    #-------------------------------------------------------------------------------------------------------


# ----------- ユーティリティ関数 -----------

# Box（直方体）のtrimeshを生成
def get_box_mesh(center, size, rotation_matrix):
    # 各軸方向の半サイズ計算
    hx, hy, hz = size[0]/2, size[1]/2, size[2]/2

    # 原点中心のローカル座標系で8頂点生成
    local_corners = np.array([
        [-hx, -hy, -hz],
        [-hx, -hy, +hz],
        [-hx, +hy, -hz],
        [-hx, +hy, +hz],
        [+hx, -hy, -hz],
        [+hx, -hy, +hz],
        [+hx, +hy, -hz],
        [+hx, +hy, +hz],
    ])

    # 回転→平行移動でワールド座標へ
    world_corners = np.dot(local_corners, rotation_matrix.T) + np.array(center)

    # 面データ: 6面を各2三角形で表現 (合計12面)
    faces = np.array([
        [0,1,3], [0,3,2],      # -X側面
        [4,6,7], [4,7,5],      # +X側面
        [0,4,5], [0,5,1],      # -Y側面
        [2,3,7], [2,7,6],      # +Y側面
        [0,2,6], [0,6,4],      # -Z側面
        [1,5,7], [1,7,3],      # +Z側面
    ])
    # trimeshオブジェクト化して返す
    return trimesh.Trimesh(vertices=world_corners, faces=faces)

# 任意のUSD Primから平行移動・回転・スケール成分を抽出
def get_prim_transform(prim):
    xform = UsdGeom.Xformable(prim)
    translate = Gf.Vec3d(0,0,0)         # 平行移動
    scale = Gf.Vec3f(1,1,1)             # スケール
    rot_xyz = Gf.Vec3f(0,0,0)           # 回転（オイラー角度）
    # すべての変換情報（XformOp）から値を取得
    for op in xform.GetOrderedXformOps():
        if op.GetOpType() == UsdGeom.XformOp.TypeTranslate:
            translate = op.Get()
        elif op.GetOpType() == UsdGeom.XformOp.TypeScale:
            scale = op.Get()
        elif op.GetOpType() == UsdGeom.XformOp.TypeRotateXYZ:
            rot_xyz = op.Get()
    # XYZ順オイラー角から回転行列生成
    rx, ry, rz = np.deg2rad([rot_xyz[0], rot_xyz[1], rot_xyz[2]])
    Rx = np.array([[1,0,0],[0,np.cos(rx),-np.sin(rx)],[0,np.sin(rx),np.cos(rx)]])
    Ry = np.array([[np.cos(ry),0,np.sin(ry)],[0,1,0],[-np.sin(ry),0,np.cos(ry)]])
    Rz = np.array([[np.cos(rz),-np.sin(rz),0],[np.sin(rz),np.cos(rz),0],[0,0,1]])
    R = Rz @ Ry @ Rx  # 乗算順序に注意
    return np.array(translate), np.array(scale), R

# 平行移動・回転・スケールから4x4変換行列生成
def make_transform_matrix(translate, rotation_matrix, scale):
    T = np.eye(4)
    T[:3, :3] = rotation_matrix @ np.diag(scale)
    T[:3, 3] = translate
    return T

# 立方体プリムから一辺の長さを取得
def get_cube_size(prim):
    geom = UsdGeom.Cube(prim)
    size_attr = geom.GetSizeAttr()
    size = size_attr.Get()   # 1辺の長さ
    return size

# USD Prim（Cube または Mesh）をtrimeshに変換
def get_prim_mesh(prim):

    prim_type = prim.GetTypeName()

    center, scale, R = get_prim_transform(prim)

    transform = make_transform_matrix(center, R, scale)

    # Cube
    if prim_type == "Cube":

        size = UsdGeom.Cube(prim).GetSizeAttr().Get()

        mesh = trimesh.creation.box(
            extents=[
                size * scale[0],
                size * scale[1],
                size * scale[2]
            ]
        )

        mesh.apply_transform(transform)

        return mesh

    # Cylinder
    elif prim_type == "Cylinder":

        radius = UsdGeom.Cylinder(prim).GetRadiusAttr().Get()

        height = UsdGeom.Cylinder(prim).GetHeightAttr().Get()

        mesh = trimesh.creation.cylinder(
            radius=radius,
            height=height,
            sections=32
        )

        mesh.apply_transform(transform)

        return mesh

    # Sphere
    elif prim_type == "Sphere":

        radius = UsdGeom.Sphere(prim).GetRadiusAttr().Get()

        mesh = trimesh.creation.icosphere(
            radius=radius,
            subdivisions=3
        )

        mesh.apply_transform(transform)

        return mesh

    # PolygonalPrismやResult Mesh
    elif prim_type == "Mesh":

        points_attr = prim.GetAttribute("points")
        face_vertex_counts_attr = prim.GetAttribute("faceVertexCounts")
        face_vertex_indices_attr = prim.GetAttribute("faceVertexIndices")

        if (
            points_attr.IsValid()
            and face_vertex_counts_attr.IsValid()
            and face_vertex_indices_attr.IsValid()
        ):

            vertices = np.array(points_attr.Get())

            counts = face_vertex_counts_attr.Get()

            indices = face_vertex_indices_attr.Get()

            faces = []

            i = 0

            for c in counts:

                idxs = indices[i:i+c]

                if c == 3:

                    faces.append(idxs)

                elif c > 3:

                    for j in range(1, c-1):

                        faces.append([
                            idxs[0],
                            idxs[j],
                            idxs[j+1]
                        ])

                i += c

            mesh = trimesh.Trimesh(
                vertices=vertices,
                faces=faces,
                process=True
            )

            mesh.apply_transform(transform)

            if not mesh.is_watertight:

                mesh.fill_holes()
                mesh.remove_unreferenced_vertices()
                mesh.fix_normals()

            return mesh

    raise NotImplementedError(
        f"Unsupported prim type: {prim_type}"
    )

# 指定した頂点・面からUSD Mesh Primを生成、任意座標へ配置
def create_mesh_prim(vertices, faces, path, translate=Gf.Vec3d(0,100,200)):
    stage = omni.usd.get_context().get_stage()
    # 既に同じパスにプリムがあれば削除して再生成
    if stage.GetPrimAtPath(path):
        stage.RemovePrim(path)
    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.CreatePointsAttr([Gf.Vec3f(float(v[0]), float(v[1]), float(v[2])) for v in vertices])
    face_vertex_counts = [len(face) for face in faces]
    face_vertex_indices = [int(i) for face in faces for i in face]
    mesh.CreateFaceVertexCountsAttr(face_vertex_counts)
    mesh.CreateFaceVertexIndicesAttr(face_vertex_indices)
    # 指定座標へプリムを配置
    UsdGeom.XformCommonAPI(mesh).SetTranslate(translate)


# ----------- Omniverse Extension サンプルクラス -----------

import omni.kit.app

class MyExtension(omni.ext.IExt):
    # 起動時に1度だけ呼ばれる
    def on_startup(self):
        print("[MyExtension] Startup")
        self._timer = 0.0
        # フレーム更新ごとのコールバックを登録
        self._update_sub = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(self.on_update)

    # フレーム毎に呼ばれる
    def on_update(self, event):
        # 前回からの経過時間(dt)を加算し、ある閾値を超えたらmain()実行
        delta_time = event.payload["dt"] if "dt" in event.payload else 0.0
        self._timer += delta_time
        if self._timer >= 0.000001:
            main()
            self._timer = 0.0

    # シャットダウン時処理
    def on_shutdown(self):
        print("[MyExtension] Shutdown")
        # サブスクリプション解除（メモリリーク防止）
        if hasattr(self, "_update_sub"):
            self._update_sub.unsubscribe()