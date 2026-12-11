"""Run the onnxocr pipeline the way ok-script does (OpenVINO, NPU probe, then CPU)."""
import logging
import sys

import cv2
import numpy as np
import openvino as ov

logging.basicConfig(level=logging.INFO)
print("openvino", ov.get_version(), "cv2", cv2.__version__, cv2.__file__)
print("CPU", ov.Core().get_property("CPU", "FULL_DEVICE_NAME"))

from onnxocr.onnx_paddleocr import ONNXPaddleOcr

ocr = ONNXPaddleOcr(use_angle_cls=False, use_npu=True, use_openvino=True)
frame = np.full((1080, 1920, 3), 255, dtype=np.uint8)
cv2.putText(frame, "Wuthering 123", (100, 300), cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 0, 0), 6, cv2.LINE_AA)
result = ocr.ocr(frame)
print("result", result)
sys.exit(0 if "Wuthering" in repr(result) else 1)
