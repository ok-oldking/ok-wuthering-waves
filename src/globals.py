import os.path

import cv2

from ok import Config, Logger, get_path_relative_to_exe, og

logger = Logger.get_logger(__name__)


class Globals:

    def __init__(self, exit_event):
        self._yolo_model = None
        self.mini_map_arrow = None
        self.logged_in = False
        # DeviceManager shares this browser config and reads it when creating capture.
        if og.config.get('browser'):
            from src.cloud_compat import apply_browser_settings
            apply_browser_settings(og.config['browser'])
        # Cloud game input helpers: hide the real Windows cursor and enable
        # in-place middle click only when a browser cloud device is selected.
        try:
            device_manager = getattr(og, 'device_manager', None)
            preferred = device_manager.get_preferred_device() if device_manager is not None else None
            if isinstance(preferred, dict) and preferred.get('device') == 'browser':
                from src import cloud_input
                state = cloud_input.apply_cloud_input()
                logger.info(f'cloud input applied: {state}')
        except Exception as e:
            logger.warning(f'apply cloud input failed: {e}')

    @property
    def yolo_model(self):
        if self._yolo_model is None:
            weights = get_path_relative_to_exe(os.path.join("assets", "echo_model", "echo.onnx"))
            if not og.config.get("ocr").get("params").get("use_openvino"):
                try:
                    from src.OnnxYolo8Detect import OnnxYolo8Detect
                except ImportError as e:
                    # onnxruntime is not in requirements.txt; fall back to OpenVINO.
                    logger.warning(f"yolo_model onnxruntime unavailable ({e}), using OpenVINO")
                else:
                    logger.info("yolo_model Using OnnxYolo8Detect")
                    self._yolo_model = OnnxYolo8Detect(weights=weights)
            if self._yolo_model is None:
                logger.info("yolo_model Using OpenVinoYolo8Detect")
                from src.OpenVinoYolo8Detect import OpenVinoYolo8Detect
                self._yolo_model = OpenVinoYolo8Detect(weights=weights)
        return self._yolo_model

    def yolo_detect(self, image, threshold=0.6, label=-1):
        return self.yolo_model.detect(image, threshold=threshold, label=label)


if __name__ == "__main__":
    glbs = Globals(exit_event=None)
