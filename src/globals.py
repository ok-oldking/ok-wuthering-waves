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
            if og.config['browser']:
                from src.cloud_window import monitor_cloud_window
                monitor_cloud_window(exit_event)
        # Cloud game input helpers: hide the browser page cursor and enable
        # in-place middle click only when a browser cloud device is selected.
        # Switching back to a local device stops the watch and reverts the page
        # cursor.
        try:
            from src import cloud_input
            device_manager = getattr(og, 'device_manager', None)
            self._bind_cloud_input_switch(device_manager, cloud_input)
            preferred = device_manager.get_preferred_device() if device_manager is not None else None
            state = cloud_input.sync_for_device(preferred)
            logger.info(f'cloud input applied: {state}')
        except Exception as e:
            logger.warning(f'apply cloud input failed: {e}')

    @staticmethod
    def _bind_cloud_input_switch(device_manager, cloud_input):
        """Re-sync the cloud input state along the real device-switch path.

        ``set_preferred_device`` is the entry the UI calls when the user picks a
        device; wrapping it here means a later browser -> local switch restores
        the cursor without rebuilding this Globals instance. The wrapper is
        installed once and never replaces the original a second time.
        """
        if device_manager is None or getattr(device_manager, '_cloud_input_switch_bound', False):
            return
        original_set_preferred = device_manager.set_preferred_device

        def _switch_then_sync(*args, **kwargs):
            result = original_set_preferred(*args, **kwargs)
            try:
                cloud_input.sync_for_device(device_manager.get_preferred_device())
            except Exception as e:
                logger.warning(f'cloud input sync on switch failed: {e}')
            return result

        device_manager.set_preferred_device = _switch_then_sync
        device_manager._cloud_input_switch_bound = True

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
