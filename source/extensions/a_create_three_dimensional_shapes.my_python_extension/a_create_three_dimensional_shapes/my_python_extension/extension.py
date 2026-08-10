import omni.ext
import omni.ui as ui
import omni.usd
import random
import numpy as np
import trimesh
import math
from pxr import UsdGeom, Gf, Sdf, UsdShade

# 全図形に青色マテリアルをバインドする
def bind_blue_material(stage, prim_path):
    material_path = Sdf.Path("/World/Looks/PreviewMaterial")
    material = UsdShade.Material.Define(stage, material_path)
    shader_path = material_path.AppendPath("Shader")
    shader = UsdShade.Shader.Define(stage, shader_path)
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set((0.0, 0.0, 1.0))
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.5)
    shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.0)
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    prim = stage.GetPrimAtPath(prim_path)
    UsdShade.MaterialBindingAPI(prim).Bind(material)

def create_polygonal_prism(stage, path, num_sides, radius=50.0, height=200.0):
    vertices = []
    faces = []
    # 底面
    for i in range(num_sides):
        angle = 2 * math.pi * i / num_sides
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        z = -height / 2
        vertices.append(Gf.Vec3f(x, y, z))
    # 天面
    for i in range(num_sides):
        angle = 2 * math.pi * i / num_sides
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        z = height / 2
        vertices.append(Gf.Vec3f(x, y, z))
    # 面
    faces.append(list(range(num_sides)))
    faces.append(list(range(2 * num_sides - 1, num_sides - 1, -1)))
    for i in range(num_sides):
        next_i = (i + 1) % num_sides
        faces.append([i, next_i, next_i + num_sides, i + num_sides])
    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.CreatePointsAttr(vertices)
    mesh.CreateFaceVertexCountsAttr([len(face) for face in faces])
    mesh.CreateFaceVertexIndicesAttr(sum(faces, []))
    prim = mesh.GetPrim()
    prim.CreateAttribute("sides", Sdf.ValueTypeNames.Int).Set(num_sides)
    prim.CreateAttribute("radius", Sdf.ValueTypeNames.Float).Set(radius)
    prim.CreateAttribute("height", Sdf.ValueTypeNames.Float).Set(height)
    prim.CreateAttribute("shape_type", Sdf.ValueTypeNames.String).Set("PolygonalPrism")
    return mesh

def get_random_position(x_range=(-50, 50), y_range=(300, 400), z_range=(-50, 50)):
    return Gf.Vec3d(
        random.uniform(*x_range),
        random.uniform(*y_range),
        random.uniform(*z_range)
    )

def get_random_rotation():
    return Gf.Vec3f(
        random.uniform(0, 360),
        random.uniform(0, 360),
        random.uniform(0, 360)
    )

def get_prim_transform(prim):
    xform = UsdGeom.Xformable(prim)
    translate = Gf.Vec3d(0, 0, 0)
    scale = Gf.Vec3f(1, 1, 1)
    rot_xyz = Gf.Vec3f(0, 0, 0)
    for op in xform.GetOrderedXformOps():
        if op.GetOpType() == UsdGeom.XformOp.TypeTranslate:
            translate = op.Get()
        elif op.GetOpType() == UsdGeom.XformOp.TypeScale:
            scale = op.Get()
        elif op.GetOpType() == UsdGeom.XformOp.TypeRotateXYZ:
            rot_xyz = op.Get()
    rx, ry, rz = np.deg2rad([rot_xyz[0], rot_xyz[1], rot_xyz[2]])
    Rx = np.array([
        [1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]
    ])
    Ry = np.array([
        [np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]
    ])
    Rz = np.array([
        [np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]
    ])
    R = Rz @ Ry @ Rx
    return np.array(translate), np.array(scale), R

def get_prim_mesh(prim):
    prim_type = prim.GetTypeName()
    translate, scale, R = get_prim_transform(prim)
    transform = np.eye(4)
    transform[:3,:3] = R @ np.diag(scale)
    transform[:3,3] = translate
    if prim_type == "Cube":
        size = UsdGeom.Cube(prim).GetSizeAttr().Get()
        mesh = trimesh.creation.box(extents=[size*scale[0], size*scale[1], size*scale[2]])
        mesh.apply_transform(transform)
        return mesh
    elif prim_type == "Cylinder":
        radius = UsdGeom.Cylinder(prim).GetRadiusAttr().Get()
        height = UsdGeom.Cylinder(prim).GetHeightAttr().Get()
        mesh = trimesh.creation.cylinder(radius=radius*scale[0], height=height*scale[2], sections=32)
        mesh.apply_transform(transform)
        return mesh
    elif prim_type == "Sphere":
        radius = UsdGeom.Sphere(prim).GetRadiusAttr().Get()
        avg_scale = (scale[0]+scale[1]+scale[2])/3.0
        mesh = trimesh.creation.icosphere(radius=radius*avg_scale, subdivisions=3)
        mesh.apply_transform(transform)
        return mesh
    elif prim_type == "Mesh":
        sides_attr = prim.GetAttribute("sides")
        radius_attr = prim.GetAttribute("radius")
        height_attr = prim.GetAttribute("height")
        if sides_attr.IsValid() and radius_attr.IsValid() and height_attr.IsValid():
            sides = sides_attr.Get()
            radius = radius_attr.Get()
            height = height_attr.Get()
            import shapely.geometry
            angles = np.linspace(0, 2*np.pi, sides, endpoint=False)
            points = [(np.cos(a)*radius, np.sin(a)*radius) for a in angles]
            polygon = shapely.geometry.Polygon(points)
            mesh = trimesh.creation.extrude_polygon(polygon, height=height*scale[2])
            adjust = np.eye(4)
            adjust[2,3] = -height*scale[2]/2
            mesh.apply_transform(adjust)
            mesh.apply_transform(transform)
            return mesh
        else:
            points_attr = prim.GetAttribute("points")
            face_vertex_counts_attr = prim.GetAttribute("faceVertexCounts")
            face_vertex_indices_attr = prim.GetAttribute("faceVertexIndices")
            if points_attr.IsValid() and face_vertex_counts_attr.IsValid() and face_vertex_indices_attr.IsValid():
                vertices = np.array(points_attr.Get())
                counts = list(face_vertex_counts_attr.Get())
                indices = list(face_vertex_indices_attr.Get())
                faces = []
                i = 0
                for c in counts:
                    idxs = indices[i:i+c]
                    if c == 3:
                        faces.append(idxs)
                    elif c > 3:
                        for j in range(1, c-1):
                            faces.append([idxs[0], idxs[j], idxs[j+1]])
                    i += c
                mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
                mesh.apply_transform(transform)
                if not mesh.is_watertight:
                    mesh.fill_holes()
                    mesh.remove_unreferenced_vertices()
                    mesh.fix_normals()
                return mesh
            else:
                raise NotImplementedError("Meshタイプだが多角柱属性がありません。他のMeshタイプは未対応です。")
    raise NotImplementedError(f"未対応のプリムタイプ: {prim_type}")

def create_centered_mesh_prim(vertices, faces, stage, path):
    center = np.mean(vertices, axis=0)
    centered_vertices = vertices - center
    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.CreatePointsAttr([Gf.Vec3f(float(x), float(y), float(z)) for x, y, z in centered_vertices])
    mesh.CreateFaceVertexCountsAttr([3]*len(faces))
    mesh.CreateFaceVertexIndicesAttr([int(i) for face in faces for i in face])
    UsdGeom.XformCommonAPI(mesh).SetTranslate(Gf.Vec3d(*center))
    return mesh

def random_boolean_op(a, b):
    operations = [
        "union",
        "intersection",
        "difference"
    ]
    op = random.choice(operations)
    print(f"ブーリアン演算: {op}")
    if op == "union":
        return trimesh.boolean.union([a, b])
    elif op == "intersection":
        return trimesh.boolean.intersection([a, b])
    elif op == "difference":
        return trimesh.boolean.difference([a, b])

def main():
    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("USD Stage が開かれていません。")
        return
    for i in range(1, 6):
        path = f"/World/Obj{i}"
        prim = stage.GetPrimAtPath(path)
        if prim.IsValid():
            stage.RemovePrim(path)
    prim = stage.GetPrimAtPath("/World/Result")
    if prim.IsValid():
        stage.RemovePrim("/World/Result")
    n_obj = 2
    types = [
        "Cube",
        "Cylinder",
        "Sphere",
        "PolygonalPrism"
    ]
    mesh_list = []
    selected_types = []
    for i in range(n_obj):
        t = random.choice(types)
        selected_types.append(t)
        path = f"/World/Obj{i+1}"
        if t == "Cube":
            obj = UsdGeom.Cube.Define(stage, path)
            size = random.uniform(50, 120)
            obj.CreateSizeAttr(size)
        elif t == "Cylinder":
            obj = UsdGeom.Cylinder.Define(stage, path)
            obj.CreateRadiusAttr(random.uniform(30, 60))
            obj.CreateHeightAttr(random.uniform(100, 200))
        elif t == "Sphere":
            obj = UsdGeom.Sphere.Define(stage, path)
            obj.CreateRadiusAttr(random.uniform(30, 80))
        elif t == "PolygonalPrism":
            obj = create_polygonal_prism(stage, path,
                num_sides=random.randint(5, 10),
                radius=random.uniform(30, 60),
                height=random.uniform(100, 200))
        pos = get_random_position()
        rot = get_random_rotation()
        UsdGeom.XformCommonAPI(obj).SetTranslate(pos)
        UsdGeom.XformCommonAPI(obj).SetRotate(rot)
        mesh = get_prim_mesh(stage.GetPrimAtPath(path))
        if not mesh.is_watertight:
            mesh.fill_holes()
            mesh.remove_unreferenced_vertices()
            mesh.fix_normals()
        mesh_list.append(mesh)
    if not mesh_list:
        print("メッシュ生成に失敗しました。")
        return
    print("今回選ばれた立体図形:")
    for idx, t in enumerate(selected_types, 1):
        print(f"  {idx}: {t}")
    from functools import reduce
    try:
        result_mesh = reduce(random_boolean_op, mesh_list)
        if not result_mesh.is_watertight:
            result_mesh.fill_holes()
            result_mesh.remove_unreferenced_vertices()
            result_mesh.fix_normals()
    except Exception as e:
        print(f"メッシュブーリアン演算に失敗:", e)
        return
    create_centered_mesh_prim(result_mesh.vertices, result_mesh.faces, stage, "/World/Result")
    print(f"{n_obj}個の立体図形をランダム演算で合成した結果を /World/Result に生成しました。")
    # <<<<< 青色マテリアル必ず付与 >>>>>
    bind_blue_material(stage, "/World/Result")

    result_prim = stage.GetPrimAtPath("/World/Result")
    pos[1] += 200
    UsdGeom.XformCommonAPI(result_prim).SetTranslate(pos)

# -----------------------------
# 学習データ
# -----------------------------
SECTION_DATA = {
    "Cube": {
        "三角形": [
            "三角形",
            "二等辺三角形",
            "正三角形"
        ],
        "四角形": [
            "台形",
            "等脚台形",
            "平行四辺形",
            "菱形",
            "長方形",
            "正方形"
        ],
        "五角形": [
            "五角形"
        ],
        "六角形": [
            "六角形",
            "正六角形"
        ]
    },

    "Cylinder": {
        "断面図": [
            "円",
            "楕円",
            "長方形"
        ]
    },

    "Sphere": {
        "断面図": [
            "円"
        ]
    },

    "PolygonalPrism": {
        "断面図": [
            "縦断面",
            "横断面",
            "斜め断面"
        ]
    }
}

SHAPE_LABELS = {
    "Cube": "立方体",
    "Cylinder": "円柱",
    "Sphere": "球",
    "PolygonalPrism": "多角柱"
}

class ObjectCreatorExtension(omni.ext.IExt):
    def on_startup(self, ext_id):

        print("[3D Figure Extension] Startup")

        self.main_window = None
        self.section_window = None
        self.judge_window = None
        self.judge_target_label = None
        self.result_label = None
        self.shape_buttons = {}
        self.overall_label = None
        self.completed_complex = False
        self.completed = {
            "Cube": set(),
            "Cylinder": set(),
            "Sphere": set(),
            "PolygonalPrism": set()
        }

        self.show_main_menu()


    def on_shutdown(self):

        self.main_window = None
        self.section_window = None


    def show_main_menu(self):

        if self.section_window:
            self.section_window.visible = False

        if self.main_window:
            self.main_window.visible = True
            self.update_shape_buttons()
            return

        self.main_window = ui.Window(
            "立体図形選択",
            width=300,
            height=450
        )

        with self.main_window.frame:
            with ui.VStack(spacing=10):

                with ui.HStack():
                    ui.Label("学習したい立体図形を選択してください")
                    self.overall_label = ui.Label("")

                self.shape_buttons["Cube"] = ui.Button(
                    "",
                    clicked_fn=lambda:
                    self.open_section_menu("Cube")
                )

                self.shape_buttons["Cylinder"] = ui.Button(
                    "",
                    clicked_fn=lambda:
                    self.open_section_menu("Cylinder")
                )

                self.shape_buttons["Sphere"] = ui.Button(
                    "",
                    clicked_fn=lambda:
                    self.open_section_menu("Sphere")
                )

                self.shape_buttons["PolygonalPrism"] = ui.Button(
                    "",
                    clicked_fn=lambda:
                    self.open_section_menu("PolygonalPrism")
                )

                ui.Separator()

                ui.Button(
                    "複雑な立体図形生成",
                    clicked_fn=self.create_complex
                )

                ui.Button(
                    "削除",
                    clicked_fn=self.delete
                )

                ui.Button(
                    "正誤判定",
                    clicked_fn=self.show_judge_window
                )

                ui.Separator()

                ui.Button(
                    "断面課題を全クリア(確認用)",
                    clicked_fn=self.debug_complete_all_sections
                )

        self.update_shape_buttons()

    def debug_complete_all_sections(self):

        # ---------------------------------------------
        # 確認用: 「複雑な立体図形生成」以外の
        # 断面図課題(19個)をすべてクリア済みにする
        # ---------------------------------------------

        for shape_type, categories in SECTION_DATA.items():
            for section_list in categories.values():
                self.completed[shape_type].update(section_list)

        print("[3D Figure Extension] 確認用: 断面課題をすべてクリアにしました")

        self.update_shape_buttons()

    def update_shape_buttons(self):

        for shape_type, button in self.shape_buttons.items():

            total = sum(
                len(v)
                for v in SECTION_DATA[shape_type].values()
            )

            clear_count = len(self.completed[shape_type])

            rate = clear_count / total * 100 if total else 0

            button.text = (
                f"{SHAPE_LABELS[shape_type]} "
                f"({clear_count}/{total} {rate:.1f}%)"
            )

        # 各立体図形の断面図 + 複雑な立体図形生成(1)
        overall_total = sum(
            len(v)
            for shape_type in SECTION_DATA
            for v in SECTION_DATA[shape_type].values()
        ) + 1

        overall_clear = sum(
            len(v) for v in self.completed.values()
        ) + (1 if self.completed_complex else 0)

        if self.overall_label:

            overall_rate = (
                overall_clear / overall_total * 100
                if overall_total else 0
            )

            self.overall_label.text = (
                f"  達成率 {overall_clear}/{overall_total} "
                f"({overall_rate:.1f}%)"
            )

        self.save_progress_to_stage(overall_clear, overall_total)

    def save_progress_to_stage(self, overall_clear, overall_total):

        # ---------------------------------------------
        # 他拡張機能(a_create_test_questions等)が
        # 学習進捗を参照できるようUSD Stageへ保存する
        # ---------------------------------------------

        stage = omni.usd.get_context().get_stage()

        if not stage:
            return

        world = stage.GetPrimAtPath("/World")

        if not world.IsValid():
            world = stage.DefinePrim("/World", "Xform")

        attr = world.GetAttribute("learning_completed_count")
        if not attr.IsValid():
            attr = world.CreateAttribute(
                "learning_completed_count",
                Sdf.ValueTypeNames.Int
            )
        attr.Set(overall_clear)

        attr = world.GetAttribute("learning_total_count")
        if not attr.IsValid():
            attr = world.CreateAttribute(
                "learning_total_count",
                Sdf.ValueTypeNames.Int
            )
        attr.Set(overall_total)

        attr = world.GetAttribute("learning_all_cleared")
        if not attr.IsValid():
            attr = world.CreateAttribute(
                "learning_all_cleared",
                Sdf.ValueTypeNames.Bool
            )
        attr.Set(overall_clear >= overall_total)

    def show_judge_window(self):

        if self.judge_window:
            self.judge_window.visible = True
            return

        section_name = getattr(self, "target_section", "OverlapPoly")

        self.judge_window = ui.Window(
            "正誤判定",
            width=300,
            height=200
        )

        with self.judge_window.frame:

            with ui.VStack():

                self.judge_target_label = ui.Label(f"{section_name}を判定します")

                ui.Button(
                    "判定",
                    clicked_fn=self.judge_answer
                )

                self.result_label = ui.Label("未判定")


    def open_section_menu(self, shape_type):

        if self.main_window:
            self.main_window.visible = False

        self.current_shape = shape_type

        total = sum(
            len(v)
            for v in SECTION_DATA[shape_type].values()
        )

        clear_count = len(
            self.completed[shape_type]
        )

        rate = clear_count / total * 100

        if self.section_window:
            self.section_window.visible = False

        self.section_window = ui.Window(
            f"{shape_type} の断面図",
            width=300,
            height=700
        )

        with self.section_window.frame:

            with ui.ScrollingFrame():

                with ui.VStack(spacing=5):

                    ui.Label(
                        f"達成率 {clear_count}/{total} ({rate:.1f}%)"
                    )

                    ui.Separator()

                    for category in SECTION_DATA[shape_type]:

                        ui.Label(f"【{category}】")

                        for section_name in SECTION_DATA[shape_type][category]:

                            mark = ""

                            if section_name in self.completed[shape_type]:
                                mark = "  済"

                            ui.Button(
                                section_name + mark,
                                height=35,
                                clicked_fn=lambda s=section_name:
                                self.start_problem(
                                    shape_type,
                                    s
                                )
                            )

                    ui.Separator()

                    ui.Button(
                        "戻る",
                        clicked_fn=self.show_main_menu
                    )

    def start_problem(self, shape_type, section_name):

        print(
            f"{shape_type} の "
            f"{section_name} を開始"
        )

        # 現在の問題を保存
        self.current_shape = shape_type
        self.target_section = section_name

        if self.judge_target_label:
            self.judge_target_label.text = f"{section_name}を判定します"

        # ---------------------------------
        # 正誤判定用にUSDへ保存
        # ---------------------------------
        stage = omni.usd.get_context().get_stage()

        world = stage.GetPrimAtPath("/World")

        if not world.IsValid():
            world = stage.DefinePrim(
                "/World",
                "Xform"
            )

        # 出題中の立体図形
        attr = world.GetAttribute("target_shape")
        if not attr.IsValid():
            attr = world.CreateAttribute(
                "target_shape",
                Sdf.ValueTypeNames.String
            )

        attr.Set(shape_type)

        # 出題中の断面図
        attr = world.GetAttribute("target_section")
        if not attr.IsValid():
            attr = world.CreateAttribute(
                "target_section",
                Sdf.ValueTypeNames.String
            )

        attr.Set(section_name)

        # 判定結果を初期化
        attr = world.GetAttribute("answer_result")
        if not attr.IsValid():
            attr = world.CreateAttribute(
                "answer_result",
                Sdf.ValueTypeNames.Bool
            )

        attr.Set(False)

        print(
            f"問題保存完了 : "
            f"{shape_type} / {section_name}"
        )

        # ---------------------------------
        # 立体図形生成
        # ---------------------------------

        if shape_type == "Cube":
            self.create_cube()

        elif shape_type == "Cylinder":
            self.create_cylinder()

        elif shape_type == "Sphere":
            self.create_sphere()

        elif shape_type == "PolygonalPrism":
            self.create_polygonal_prism()


    def complete_section(self):

        if not hasattr(self, "target_section"):
            return

        self.completed[
            self.current_shape
        ].add(
            self.target_section
        )

        print(
            f"クリア: {self.target_section}"
        )

        self.open_section_menu(
            self.current_shape
        )

    def cross(self, o, a, b):

        return (
            (a[0]-o[0])*(b[1]-o[1])
            -
            (a[1]-o[1])*(b[0]-o[0])
        )

    def convex_hull(self, points):

        points = sorted(points)

        if len(points) <= 1:
            return points

        lower = []

        for p in points:

            while (
                len(lower) >= 2 and
                self.cross(
                    lower[-2],
                    lower[-1],
                    p
                ) <= 0
            ):
                lower.pop()

            lower.append(p)

        upper = []

        for p in reversed(points):

            while (
                len(upper) >= 2 and
                self.cross(
                    upper[-2],
                    upper[-1],
                    p
                ) <= 0
            ):
                upper.pop()

            upper.append(p)

        return lower[:-1] + upper[:-1]


    def get_polygon_vertices(self):

        stage = omni.usd.get_context().get_stage()

        prim = stage.GetPrimAtPath(
            "/World/OverlapPoly"
        )

        if not prim.IsValid():

            print("OverlapPolyなし")
            return None

        points = prim.GetAttribute(
            "points"
        ).Get()

        if points is None:
            return None

        ################################################
        # XY座標抽出
        ################################################

        xy = []

        for p in points:

            xy.append(
                (
                    round(float(p[0]), 1),
                    round(float(p[1]), 1)
                )
            )

        ################################################
        # 重複除去
        ################################################

        xy = list(set(xy))

        print("重複除去後 =", len(xy))

        ################################################
        # 近接頂点統合
        ################################################

        xy = self.merge_close_vertices(
            xy,
            threshold=20
        )

        print("統合後 =", len(xy))

        ################################################
        # Convex Hull
        ################################################

        hull = self.convex_hull(xy)

        print("Hull後 =", len(hull))

        ################################################
        # 直線上の余計な点を削除
        ################################################

        hull = self.remove_collinear(
            np.array(hull)
        )

        print("Collinear削除後 =", len(hull))

        ################################################
        # Polygon簡略化
        ################################################

        hull = self.simplify_polygon(
            hull,
            angle_tol=15
        )

        print("簡略化後 =", len(hull))

        ################################################
        # デバッグ表示
        ################################################

        print("輪郭頂点")

        for v in hull:
            print(v)

        return np.array(hull)

    def side_lengths(self, vertices):

        n = len(vertices)

        lengths = []

        for i in range(n):

            p1 = vertices[i]
            p2 = vertices[(i+1)%n]

            lengths.append(
                np.linalg.norm(
                    p2 - p1
                )
            )

        return lengths

    def angles(self, vertices):

        n = len(vertices)

        result = []

        for i in range(n):

            a = vertices[i-1]
            b = vertices[i]
            c = vertices[(i+1)%n]

            v1 = a - b
            v2 = c - b

            v1 = v1 / np.linalg.norm(v1)
            v2 = v2 / np.linalg.norm(v2)

            dot = np.clip(
                np.dot(v1,v2),
                -1,
                1
            )

            angle = math.degrees(
                math.acos(dot)
            )

            result.append(angle)

        return result

    ###################################################
    # 平行判定
    ###################################################

    def is_parallel(
        self,
        p1,
        p2,
        p3,
        p4
    ):

        v1 = p2 - p1
        v2 = p4 - p3

        len1 = np.linalg.norm(v1)
        len2 = np.linalg.norm(v2)

        if len1 < 1e-6:
            return False

        if len2 < 1e-6:
            return False

        v1 = v1 / len1
        v2 = v2 / len2

        dot = abs(
            np.dot(v1, v2)
        )

        angle = math.degrees(
            math.acos(
                np.clip(
                    dot,
                    -1,
                    1
                )
            )
        )

        print(
            "parallel angle =",
            angle
        )

        return angle < 5


    def is_regular_polygon(self, vertices):

        lengths = self.side_lengths(vertices)
        angles = self.angles(vertices)

        length_ratio = max(lengths) / min(lengths)
        angle_diff = max(angles) - min(angles)

        print("regular length ratio =", length_ratio)
        print("regular angle diff =", angle_diff)

        if (
            length_ratio < 1.08
            and
            angle_diff < 8
        ):
            return True

        return False



    ###################################################
    # 長さ比較（割合）
    ###################################################

    def almost_equal(
        self,
        a,
        b,
        tol=0.03      # 3%
    ):

        return abs(a - b) / max(a, b) < tol


    def detect_shape(self):

        stage = omni.usd.get_context().get_stage()

        world = stage.GetPrimAtPath("/World")

        shape = world.GetAttribute(
            "target_shape"
        ).Get()

        if shape == "PolygonalPrism":
            return self.detect_polygonal_prism_section()

        vertices = self.get_polygon_vertices()

        if vertices is None:
            return None

        n = len(vertices)

        print("輪郭頂点数 =", n)

        ################################################
        # 円・楕円
        ################################################

        if n >= 6:  # 8でも10でも円候補

            pts = np.array(vertices)

            # 中心
            center = np.mean(pts, axis=0)

            # 各点の距離
            dists = np.linalg.norm(pts - center, axis=1)

            mean_dist = np.mean(dists)
            std_dist = np.std(dists)

            # ばらつき（円らしさ）
            circularity = std_dist / mean_dist

            # X/Yの広がり（楕円判定）
            x_range = pts[:,0].max() - pts[:,0].min()
            y_range = pts[:,1].max() - pts[:,1].min()

            ratio = max(x_range, y_range) / min(x_range, y_range)

            print("circularity =", circularity)
            print("ellipse ratio =", ratio)

            # -----------------------
            # 円判定（かなり厳密）
            # -----------------------
            if circularity < 0.08:
                return "円"

            # -----------------------
            # 楕円判定
            # -----------------------
            if ratio < 1.2:
                return "円"

            return "楕円"

        ################################################
        # 三角形
        ################################################

        if n == 3:

            lengths = self.side_lengths(vertices)

            a,b,c = lengths

            ratio12 = min(a,b) / max(a,b)
            ratio23 = min(b,c) / max(b,c)
            ratio31 = min(c,a) / max(c,a)

            # 正三角形
            if (
                ratio12 > 0.98 and
                ratio23 > 0.98 and
                ratio31 > 0.98
            ):
                return "正三角形"

            # 二等辺三角形
            if (
                ratio12 > 0.97 or
                ratio23 > 0.97 or
                ratio31 > 0.97
            ):
                return "二等辺三角形"

            return "三角形"

        ################################################
        # 四角形
        ################################################

        if n == 4:

            lengths = self.side_lengths(vertices)

            angles = self.angles(vertices)

            p = vertices

            parallel1 = self.is_parallel(
                p[0], p[1],
                p[2], p[3]
            )

            parallel2 = self.is_parallel(
                p[1], p[2],
                p[3], p[0]
            )

            all90 = all(
                abs(a - 90) < 8
                for a in angles
            )

            l0, l1, l2, l3 = lengths

            # 向かい合う辺が等しい
            opp_equal = (
                self.almost_equal(l0, l2)
                and
                self.almost_equal(l1, l3)
            )

            # 4辺すべて等しい
            all_equal = (
                self.almost_equal(l0, l1)
                and
                self.almost_equal(l1, l2)
                and
                self.almost_equal(l2, l3)
            )

            print("辺長 =", lengths)
            print("角度 =", angles)
            print("parallel1 =", parallel1)
            print("parallel2 =", parallel2)
            print("opp_equal =", opp_equal)
            print("all_equal =", all_equal)

            ###################################
            # 平行四辺形系
            ###################################

            if parallel1 and parallel2:

                ratio = min(lengths) / max(lengths)

                all_equal = ratio > 0.985

                opp_equal = (
                    min(lengths[0], lengths[2]) /
                    max(lengths[0], lengths[2]) > 0.985
                ) and (
                    min(lengths[1], lengths[3]) /
                    max(lengths[1], lengths[3]) > 0.985
                )

                angle_error = max(abs(a-90) for a in angles)

                all90 = angle_error < 0.8

                print("ratio =", ratio)
                print("angle_error =", angle_error)

                if all_equal and all90:
                    return "正方形"

                if opp_equal and all90:
                    return "長方形"

                if all_equal:
                    return "菱形"

                return "平行四辺形"

            ###################################
            # 台形系
            ###################################

            if parallel1 or parallel2:

                if parallel1:

                    # 平行：辺0・辺2
                    base1 = lengths[0]
                    base2 = lengths[2]

                    # 脚：辺1・辺3
                    leg1 = lengths[1]
                    leg2 = lengths[3]

                    # 底角
                    angle1 = angles[0]
                    angle2 = angles[1]

                else:

                    # 平行：辺1・辺3
                    base1 = lengths[1]
                    base2 = lengths[3]

                    # 脚：辺0・辺2
                    leg1 = lengths[0]
                    leg2 = lengths[2]

                    # 底角
                    angle1 = angles[0]
                    angle2 = angles[3]

                # -----------------------
                # 割合で比較
                # -----------------------

                leg_ratio = min(
                    leg1,
                    leg2
                ) / max(
                    leg1,
                    leg2
                )

                base_ratio = min(
                    base1,
                    base2
                ) / max(
                    base1,
                    base2
                )

                angle_diff = abs(
                    angle1 - angle2
                )

                print("leg ratio =", leg_ratio)
                print("base ratio =", base_ratio)
                print("angle diff =", angle_diff)

                ###################################
                # 等脚台形
                ###################################

                if (
                    leg_ratio > 0.98      # 脚の長さ2%以内
                    and
                    angle_diff < 3        # 底角差3°以内
                ):
                    return "等脚台形"

                return "台形"

        ################################################
        # 五角形
        ################################################

        if n == 5:
            return "五角形"

        ################################################
        # 六角形
        ################################################

        if n == 6:

            lengths = self.side_lengths(vertices)

            if (
                max(lengths)
                -
                min(lengths)
                < 5
            ):
                return "正六角形"

            return "六角形"

        return "不明"


    def detect_polygonal_prism_section(self):

        stage = omni.usd.get_context().get_stage()

        world = stage.GetPrimAtPath("/World")

        target_shape = world.GetAttribute(
            "target_shape"
        ).Get()

        if target_shape != "PolygonalPrism":
            return None

        result = stage.GetPrimAtPath("/World/Result")

        sides_attr = result.GetAttribute("sides")

        if not sides_attr.IsValid():
            print("sides属性がありません")
            return "不明"

        sides = sides_attr.Get()

        print("多角柱 =", sides, "角柱")

        vertices = self.get_polygon_vertices()

        if vertices is None:
            return "不明"

        n = len(vertices)

        print("断面頂点数 =", n)

        ################################################
        # 縦断面
        ################################################

        if n == 4:

            lengths = self.side_lengths(vertices)
            angles = self.angles(vertices)

            parallel1 = self.is_parallel(
                vertices[0],
                vertices[1],
                vertices[2],
                vertices[3]
            )

            parallel2 = self.is_parallel(
                vertices[1],
                vertices[2],
                vertices[3],
                vertices[0]
            )

            all90 = all(
                abs(a-90) < 10
                for a in angles
            )

            opp_equal = (
                abs(lengths[0]-lengths[2])/max(lengths[0],lengths[2]) < 0.08
                and
                abs(lengths[1]-lengths[3])/max(lengths[1],lengths[3]) < 0.08
            )

            if parallel1 and parallel2 and all90 and opp_equal:
                return "縦断面"

        ################################################
        # 横断面・斜め断面
        ################################################

        if n == sides:

            if self.is_regular_polygon(vertices):
                return "横断面"

            return "斜め断面"

        ################################################

        return "不明"



    def remove_collinear(
        self,
        vertices
    ):

        result = []

        n = len(vertices)

        for i in range(n):

            a = vertices[i - 1]
            b = vertices[i]
            c = vertices[(i + 1) % n]

            ab = b - a
            bc = c - b

            cross = abs(
                ab[0] * bc[1]
                -
                ab[1] * bc[0]
            )

            if cross > 50:
                result.append(b)

        return np.array(result)



    def judge_answer(self):

        stage = omni.usd.get_context().get_stage()

        world = stage.GetPrimAtPath(
            "/World"
        )

        target = world.GetAttribute(
            "target_section"
        ).Get()

        detected = self.detect_shape()

        print(
            "正解:",
            target
        )

        print(
            "判定:",
            detected
        )

        if detected == target:

            self.result_label.text = (
                "正解"
            )

            world.GetAttribute(
                "answer_result"
            ).Set(True)

            self.complete_section()

        else:

            self.result_label.text = (
                f"不正解 ({detected})"
            )

    def merge_close_vertices(
        self,
        points,
        threshold=10.0
    ):

        merged = []

        used = [False]*len(points)

        for i,p in enumerate(points):

            if used[i]:
                continue

            cluster = [p]

            used[i] = True

            for j,q in enumerate(points):

                if used[j]:
                    continue

                dist = np.linalg.norm(
                    np.array(p)
                    -
                    np.array(q)
                )

                if dist < threshold:

                    cluster.append(q)
                    used[j] = True

            center = np.mean(
                cluster,
                axis=0
            )

            merged.append(tuple(center))

        return merged

    def simplify_polygon(
        self,
        vertices,
        angle_tol=8
    ):

        changed = True

        vertices = list(vertices)

        while changed:

            changed = False

            n = len(vertices)

            if n <= 3:
                break

            result = []

            for i in range(n):

                a = np.array(
                    vertices[i-1]
                )

                b = np.array(
                    vertices[i]
                )

                c = np.array(
                    vertices[(i+1)%n]
                )

                v1 = a-b
                v2 = c-b

                v1 /= np.linalg.norm(v1)
                v2 /= np.linalg.norm(v2)

                dot = np.clip(
                    np.dot(v1,v2),
                    -1,
                    1
                )

                angle = math.degrees(
                    math.acos(dot)
                )

                if abs(angle-180) < angle_tol:

                    changed = True
                    continue

                result.append(
                    vertices[i]
                )

            vertices = result

        return vertices





    def create_cube(self):

        stage = omni.usd.get_context().get_stage()

        path = "/World/Result"

        if stage.GetPrimAtPath(path).IsValid():
            stage.RemovePrim(path)

        obj = UsdGeom.Cube.Define(stage, path)

        size = random.uniform(50, 120)
        obj.CreateSizeAttr(size)

        pos = get_random_position()
        rot = get_random_rotation()

        UsdGeom.XformCommonAPI(obj).SetTranslate(pos)
        UsdGeom.XformCommonAPI(obj).SetRotate(rot)

        obj.GetPrim().CreateAttribute(
            "shape_type",
            Sdf.ValueTypeNames.String
        ).Set("Cube")

        bind_blue_material(stage, path)

        print("立方体を作成しました。")


    def create_cylinder(self):

        stage = omni.usd.get_context().get_stage()

        path = "/World/Result"

        if stage.GetPrimAtPath(path).IsValid():
            stage.RemovePrim(path)

        obj = UsdGeom.Cylinder.Define(stage, path)

        obj.CreateRadiusAttr(random.uniform(30, 60))
        obj.CreateHeightAttr(random.uniform(100, 200))

        pos = get_random_position()
        rot = get_random_rotation()

        UsdGeom.XformCommonAPI(obj).SetTranslate(pos)
        UsdGeom.XformCommonAPI(obj).SetRotate(rot)

        obj.GetPrim().CreateAttribute(
            "shape_type",
            Sdf.ValueTypeNames.String
        ).Set("Cylinder")

        bind_blue_material(stage, path)

        print("円柱を作成しました。")


    def create_sphere(self):

        stage = omni.usd.get_context().get_stage()

        path = "/World/Result"

        if stage.GetPrimAtPath(path).IsValid():
            stage.RemovePrim(path)

        obj = UsdGeom.Sphere.Define(stage, path)

        obj.CreateRadiusAttr(random.uniform(30, 80))

        pos = get_random_position()
        rot = get_random_rotation()

        UsdGeom.XformCommonAPI(obj).SetTranslate(pos)
        UsdGeom.XformCommonAPI(obj).SetRotate(rot)

        obj.GetPrim().CreateAttribute(
            "shape_type",
            Sdf.ValueTypeNames.String
        ).Set("Sphere")

        bind_blue_material(stage, path)

        print("球を作成しました。")


    def create_polygonal_prism(self):

        stage = omni.usd.get_context().get_stage()
        path = "/World/Result"

        if stage.GetPrimAtPath(path).IsValid():
            stage.RemovePrim(path)

        # ----------------------------
        # 何角柱か保存
        # ----------------------------
        sides = random.randint(3, 8)

        mesh_list = []

        obj = create_polygonal_prism(
            stage,
            path,
            num_sides=sides,
            radius=random.uniform(30, 60),
            height=random.uniform(100, 200)
        )

        pos = get_random_position()
        UsdGeom.XformCommonAPI(obj).SetTranslate(pos)

        mesh = get_prim_mesh(stage.GetPrimAtPath(path))

        if not mesh.is_watertight:
            mesh.fill_holes()
            mesh.remove_unreferenced_vertices()
            mesh.fix_normals()

        mesh_list.append(mesh)

        if not mesh_list:
            print("メッシュ生成に失敗しました。")
            return

        from functools import reduce

        try:

            result_mesh = reduce(random_boolean_op, mesh_list)

            if not result_mesh.is_watertight:
                result_mesh.fill_holes()
                result_mesh.remove_unreferenced_vertices()
                result_mesh.fix_normals()

        except Exception as e:

            print(f"メッシュブーリアン演算に失敗:", e)
            return

        create_centered_mesh_prim(
            result_mesh.vertices,
            result_mesh.faces,
            stage,
            "/World/Result"
        )

        result_prim = stage.GetPrimAtPath("/World/Result")

        # ----------------------------
        # 図形タイプ
        # ----------------------------
        result_prim.CreateAttribute(
            "shape_type",
            Sdf.ValueTypeNames.String
        ).Set("PolygonalPrism")

        # ----------------------------
        # ★追加
        # 何角柱か保存
        # ----------------------------
        result_prim.CreateAttribute(
            "polygon_sides",
            Sdf.ValueTypeNames.Int
        ).Set(sides)

        bind_blue_material(
            stage,
            "/World/Result"
        )

        print(f"{sides}角柱を作成しました。")

    def create_complex(self):
        main()
        print("複雑な立体図形を作成しました。")

        self.completed_complex = True
        self.update_shape_buttons()

    #    stage = omni.usd.get_context().get_stage()
     #   path3 =  "/World/Obj1"
      #  if stage.GetPrimAtPath(path3).IsValid():
       #     stage.RemovePrim(path3)

    #    path4 =  "/World/Obj2"
     #   if stage.GetPrimAtPath(path4).IsValid():
      #      stage.RemovePrim(path4)


    def delete(self):
        stage = omni.usd.get_context().get_stage()
        path = "/World/Result"
        if stage.GetPrimAtPath(path).IsValid():
            stage.RemovePrim(path)

        path2 =  "/World/OverlapPoly"
        if stage.GetPrimAtPath(path2).IsValid():
            stage.RemovePrim(path2)

        path3 =  "/World/Obj1"
        if stage.GetPrimAtPath(path3).IsValid():
            stage.RemovePrim(path3)

        path4 =  "/World/Obj2"
        if stage.GetPrimAtPath(path4).IsValid():
            stage.RemovePrim(path4)
