import omni.ext
import omni.kit.app
import omni.kit.viewport.utility as vu
import omni.usd
import omni.timeline

import time
import csv
import os

from pxr import Gf, UsdGeom


class CameraLoggerExtension(omni.ext.IExt):

    def on_startup(self, ext_id):

        print("[CameraLogger] Startup")

        self.interval = 1
        self.last_log_time = 0

        self.logging = False
        self.start_time = 0

        # =========================
        # Play / Stop 監視
        # =========================
        self.timeline = omni.timeline.get_timeline_interface()

        self.timeline_sub = self.timeline.get_timeline_event_stream().create_subscription_to_pop(
            self.on_timeline_event
        )

        # =========================
        # CSVファイル名（重複防止）
        # =========================
        t = time.strftime("%Y%m%d_%H%M%S")
        project_root = os.path.abspath(
            os.path.join(
                os.path.dirname(__file__),
                "../../../../../.."
            )
        )

        log_dir = os.path.join(project_root, "logs")
        os.makedirs(log_dir, exist_ok=True)

        self.csv_path = os.path.join(
            log_dir,
            f"camera_log_{t}.csv"
        )

        self.init_csv()

        self.update_subscription = (
            omni.kit.app.get_app()
            .get_update_event_stream()
            .create_subscription_to_pop(self.on_update)
        )

    # =========================
    # Play / Stop
    # =========================
    def on_timeline_event(self, event):

        # Play
        if self.timeline.is_playing():
            if not self.logging:
                print("[CameraLogger] START LOG")
                self.logging = True
                self.start_time = time.time()
                self.last_log_time = 0

        # Stop
        else:
            if self.logging:
                print("[CameraLogger] STOP LOG")
                self.logging = False

    # =========================
    # CSV初期化
    # =========================
    def init_csv(self):

        with open(
            self.csv_path,
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as f:

            writer = csv.writer(f)

            writer.writerow([

                "Time",

                "CameraX",
                "CameraY",
                "CameraZ",

                "ForwardX",
                "ForwardY",
                "ForwardZ",

                "Zoom",

                "CutBoxX",
                "CutBoxY",
                "CutBoxZ",

                "CutRotX",
                "CutRotY",
                "CutRotZ",

                "ObjectType",

                "ObjectPosX",
                "ObjectPosY",
                "ObjectPosZ",

                "ObjectRotX",
                "ObjectRotY",
                "ObjectRotZ",

                "TargetShape",
                "TargetSection",

                "AnswerResult"

            ])

        print("CSV保存先:", self.csv_path)

    # =========================
    # Transform取得
    # =========================
    def get_transform_info(self, prim):

        if not prim or not prim.IsValid():
            return None, None

        xform = UsdGeom.Xformable(prim)

        pos = None
        rot = None

        for op in xform.GetOrderedXformOps():

            if op.GetOpType() == UsdGeom.XformOp.TypeTranslate:
                pos = op.Get()

            elif op.GetOpType() == UsdGeom.XformOp.TypeRotateXYZ:
                rot = op.Get()

        return pos, rot

    # =========================
    # Object判定
    # =========================
    def detect_object_type(self, prim):

        if not prim or not prim.IsValid():
            return "Unknown"

        return prim.GetTypeName()

    # =========================
    # メインログ
    # =========================
    def on_update(self, e):

        if not self.logging:
            return

        current_time = time.time()

        if current_time - self.last_log_time < self.interval:
            return

        self.last_log_time = current_time

        try:

            viewport = vu.get_active_viewport()

            if viewport is None:
                return

            transform = viewport.transform

            # =====================
            # Camera
            # =====================

            translation = transform.ExtractTranslation()

            rotation = transform.ExtractRotationQuat()

            forward = transform.TransformDir(
                Gf.Vec3d(0, 0, -1)
            )

            zoom_distance = (
                translation[0] ** 2 +
                translation[1] ** 2 +
                translation[2] ** 2
            ) ** 0.5

            # =====================
            # Stage
            # =====================

            stage = omni.usd.get_context().get_stage()

            # =====================
            # Cut Box
            # =====================

            cutbox_prim = stage.GetPrimAtPath(
                "/World/ThinBox"
            )

            cut_pos, cut_rot = self.get_transform_info(
                cutbox_prim
            )

            # =====================
            # Object
            # =====================

            object_prim = stage.GetPrimAtPath(
                "/World/Result"
            )

            object_type = self.detect_object_type(
                object_prim
            )

            object_pos, object_rot = self.get_transform_info(
                object_prim
            )

            # =====================
            # 問題情報
            # =====================

            world = stage.GetPrimAtPath("/World")

            shape_attr = world.GetAttribute(
                "target_shape"
            )

            section_attr = world.GetAttribute(
                "target_section"
            )

            answer_attr = world.GetAttribute(
                "answer_result"
            )

            target_shape = (
                shape_attr.Get()
                if shape_attr.IsValid()
                else ""
            )

            target_section = (
                section_attr.Get()
                if section_attr.IsValid()
                else ""
            )

            answer_result = (
                answer_attr.Get()
                if answer_attr.IsValid()
                else False
            )

            # =====================
            # 経過時間
            # =====================

            elapsed_time = (
                current_time
                - self.start_time
            )

            # =====================
            # CSV保存
            # =====================

            with open(
                self.csv_path,
                "a",
                newline="",
                encoding="utf-8-sig"
            ) as f:

                writer = csv.writer(f)

                writer.writerow([

                    elapsed_time,

                    translation[0],
                    translation[1],
                    translation[2],

                    forward[0],
                    forward[1],
                    forward[2],

                    zoom_distance,

                    cut_pos[0] if cut_pos else "",
                    cut_pos[1] if cut_pos else "",
                    cut_pos[2] if cut_pos else "",

                    cut_rot[0] if cut_rot else "",
                    cut_rot[1] if cut_rot else "",
                    cut_rot[2] if cut_rot else "",

                    object_type,

                    object_pos[0] if object_pos else "",
                    object_pos[1] if object_pos else "",
                    object_pos[2] if object_pos else "",

                    object_rot[0] if object_rot else "",
                    object_rot[1] if object_rot else "",
                    object_rot[2] if object_rot else "",

                    target_shape,

                    target_section,

                    answer_result

                ])

        except Exception as ex:

            print("[CameraLogger ERROR]")
            print(ex)

    # =========================
    def on_shutdown(self):

        print("[CameraLogger] Shutdown")

        self.logging = False

        if hasattr(self, "timeline_sub"):
            self.timeline_sub = None

        if hasattr(self, "update_subscription"):
            self.update_subscription = None