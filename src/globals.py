import os.path

import cv2

from ok import Config, Logger, get_path_relative_to_exe, og

logger = Logger.get_logger(__name__)


class Globals:

    def __init__(self, exit_event):
        self._yolo_model = None
        self.mini_map_arrow = None
        self.logged_in = False
        # Cloud compat must be applied before the browser capture device is
        # created: resolution is read once in BrowserCaptureMethod.__init__.
        try:
            self._apply_cloud_compat()
        except Exception as e:
            logger.warning(f'apply cloud compat failed: {e}')

    @staticmethod
    def _apply_cloud_compat():
        try:
            from src import cloud_compat
            cloud_compat.apply_resolution()
            # Pass the device manager so the 16:9 contract is relaxed only on
            # the browser/cloud device, never on a PC client.
            cloud_compat.relax_resolution(getattr(og, 'device_manager', None))
        except Exception as e:
            logger.warning(f'cloud compat setup failed: {e}')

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
